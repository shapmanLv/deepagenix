"""Build and manage the vector index for each knowledge base."""
import math
from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import and_, delete, func, or_, select, text, update

from app.db import AsyncSessionLocal
from app.embedding import async_embed, embedding_signature
from app.knowledge import read, write
from app.models import CatalogModel, KnowledgeBase, KnowledgeEntry as Entry, KnowledgeIndexTask as Task
from app.models import ModelConnection, ModelReference, new_id
from app.provider_http import ProviderError

router = APIRouter(prefix="/api/knowledge")
LEASE = timedelta(minutes=2)
TRANSIENT_ERRORS = {"timeout", "provider_error", "unreachable"}
MODEL_OWNER = "knowledge_base"
EMBEDDING_WINDOW = 350
EMBEDDING_BATCH = 16
STORE_VECTOR = text("""
    INSERT INTO knowledge_vectors (chunk_id, revision, embedding)
    SELECT id, :revision, CAST(:embedding AS vector) FROM knowledge_chunks
    WHERE id = :chunk_id AND edit_version = :edit_version
    ON CONFLICT (chunk_id) DO NOTHING
""")


class IndexSettings(BaseModel):
    model_id: UUID | None
    rebuild: bool = False


async def model_signature(db, model_id):
    row = (await db.execute(
        select(CatalogModel, ModelConnection)
        .join(ModelConnection, ModelConnection.id == CatalogModel.connection_id)
        .where(CatalogModel.id == model_id)
    )).first()
    if row is None:
        return None
    model, connection = row
    if (not model.enabled or "embedding" not in model.capabilities or connection.protocol != "openai"
            or not model.embedding_dimension or model.embedding_dimension > 16000):
        return None
    return embedding_signature(model_id, model, connection)


def scaled_vector(vector):
    # Normalize in double precision before casting to pgvector's float32 storage.
    peak = max(map(abs, vector))
    if peak == 0:
        raise ProviderError("zero_vector")
    return [value / peak for value in vector]


def vector_literal(vector):
    return "[" + ",".join(map(str, scaled_vector(vector))) + "]"


async def embed_passages(model_id, passages, signature):
    """Embed bounded windows and combine their directions per passage."""
    inputs, owners, weights = [], [], []
    for owner, (title, content) in enumerate(passages):
        prefix = title[:120] + "\n" if title else ""
        capacity = EMBEDDING_WINDOW - len(prefix)
        for start in range(0, len(content), capacity):
            window = content[start:start + capacity].strip()
            if not window:
                continue
            inputs.append(prefix + window)
            owners.append(owner)
            weights.append(len(window))

    combined = [None] * len(passages)
    for start in range(0, len(inputs), EMBEDDING_BATCH):
        batch = inputs[start:start + EMBEDDING_BATCH]
        vectors = await async_embed(model_id, batch, expected_signature=signature)
        offset = start + len(batch)
        for owner, weight, vector in zip(owners[start:offset], weights[start:offset], vectors, strict=True):
            scaled = scaled_vector(vector)
            factor = weight / math.hypot(*scaled)
            if combined[owner] is None:
                combined[owner] = [0.0] * len(scaled)
            for dimension, value in enumerate(scaled):
                combined[owner][dimension] += value * factor
    return combined


@router.get("/{base_id}/index", dependencies=read)
async def index_status(base_id: UUID):
    async with AsyncSessionLocal() as db:
        base = await db.get(KnowledgeBase, str(base_id))
        if base is None:
            raise HTTPException(404)
        rows = (await db.execute(
            select(Task.status, Task.vector_status, func.count()).join(Entry, Entry.id == Task.file_id)
            .where(Entry.base_id == base.id).group_by(Task.status, Task.vector_status)
        )).all()
        keywords, vectors = {}, {}
        for status, vector_status, count in rows:
            keywords[status] = keywords.get(status, 0) + count
            if status == "keyword_ready":
                vectors[vector_status] = vectors.get(vector_status, 0) + count
        signature = await model_signature(db, base.embedding_model_id) if base.embedding_model_id else None
        return {
            "model_id": base.embedding_model_id, "keyword_counts": keywords, "vector_counts": vectors,
            "model_state": ("unconfigured" if not base.embedding_model_id else "unavailable" if not signature
                            else "changed" if signature != base.embedding_signature else "ready"),
        }


@router.put("/{base_id}/index", dependencies=write)
async def configure_index(base_id: UUID, settings: IndexSettings):
    model_id = str(settings.model_id) if settings.model_id else None
    async with AsyncSessionLocal.begin() as db:
        base = await db.get(KnowledgeBase, str(base_id), with_for_update=True)
        if base is None:
            raise HTTPException(404)
        signature = None
        if model_id:
            model = await db.get(CatalogModel, model_id, with_for_update=True)
            signature = await model_signature(db, model_id) if model else None
            if not signature:
                raise HTTPException(422)
        if not settings.rebuild and model_id == base.embedding_model_id and signature == base.embedding_signature:
            return {"ok": True}

        await db.execute(delete(ModelReference).where(
            ModelReference.owner_type == MODEL_OWNER, ModelReference.owner_id == base.id))
        if model_id:
            db.add(ModelReference(model_id=model_id, owner_type=MODEL_OWNER, owner_id=base.id))
        old_revision = base.vector_revision
        base.embedding_model_id = model_id
        base.embedding_signature = signature
        base.vector_revision = new_id() if model_id else None

        # Lock tasks before deleting vectors, in the same order as the worker.
        file_ids = select(Entry.id).where(Entry.base_id == base.id)
        await db.execute(update(Task).where(
            Task.file_id.in_(file_ids), Task.status == "keyword_ready"
        ).values(vector_status="waiting_vector", vector_error=None, vector_attempts=0,
                 vector_retry_at=None, lease_token=None, lease_until=None))
        if old_revision:
            await db.execute(text("DELETE FROM knowledge_vectors WHERE revision = :revision"), {"revision": old_revision})
    return {"ok": True}


async def claim_vectors():
    async with AsyncSessionLocal.begin() as db:
        row = (await db.execute(
            select(Task, Entry.name, KnowledgeBase.embedding_model_id,
                   KnowledgeBase.embedding_signature, KnowledgeBase.vector_revision)
            .join(Entry, Entry.id == Task.file_id)
            .join(KnowledgeBase, KnowledgeBase.id == Entry.base_id)
            .where(Task.status == "keyword_ready", KnowledgeBase.embedding_model_id.is_not(None),
                   or_(and_(Task.vector_status == "waiting_vector",
                            or_(Task.vector_retry_at.is_(None), Task.vector_retry_at <= func.now())),
                       and_(Task.vector_status == "vector_indexing", Task.lease_until <= func.now())))
            .order_by(Task.created_at, Task.file_id).limit(1).with_for_update(of=Task, skip_locked=True)
        )).first()
        if row is None:
            return None
        task, name, model_id, signature, revision = row
        task.vector_status = "vector_indexing"
        task.lease_token = new_id()
        task.lease_until = func.now() + LEASE
        return task.file_id, task.lease_token, name, model_id, signature, revision


async def build_vectors(file_id, token, name, model_id, signature, revision):
    async with AsyncSessionLocal() as db:
        chunks = (await db.execute(text("""
            SELECT id, heading, content, edit_version FROM knowledge_chunks WHERE file_id = :file_id ORDER BY ordinal
        """), {"file_id": file_id})).all()
    rows = []
    for start in range(0, len(chunks), EMBEDDING_BATCH):
        async with AsyncSessionLocal.begin() as db:
            renewed = await db.execute(update(Task).where(
                Task.file_id == file_id, Task.lease_token == token
            ).values(lease_until=func.now() + LEASE))
            if not renewed.rowcount:
                return []
        batch = chunks[start:start + EMBEDDING_BATCH]
        passages = [("\n".join(filter(None, (name, chunk.heading))), chunk.content) for chunk in batch]
        vectors = await embed_passages(model_id, passages, signature)
        rows.extend({"chunk_id": chunk.id, "embedding": vector_literal(vector), "revision": revision,
                     "edit_version": chunk.edit_version}
                    for chunk, vector in zip(batch, vectors, strict=True))
    return rows


async def finish_vectors(file_id, token, revision, rows, error):
    async with AsyncSessionLocal.begin() as db:
        task = await db.get(Task, file_id, with_for_update=True)
        if task is None or task.lease_token != token:
            return
        active_revision = await db.scalar(select(KnowledgeBase.vector_revision)
                                          .join(Entry, Entry.base_id == KnowledgeBase.id)
                                          .where(Entry.id == file_id))
        if active_revision != revision:
            task.vector_status = "waiting_vector"
            task.lease_token = None
            task.lease_until = None
            return
        if rows:
            await db.execute(STORE_VECTOR, rows)
        task.vector_attempts += 1
        retry = error in TRANSIENT_ERRORS and task.vector_attempts < 3
        task.vector_status = "vector_ready" if rows else "waiting_vector" if retry else "vector_failed"
        task.vector_error = error
        task.vector_retry_at = func.now() + timedelta(seconds=5 * task.vector_attempts) if retry else None
        task.lease_token = None
        task.lease_until = None


async def index_vectors():
    job = await claim_vectors()
    if job is None:
        return False
    file_id, token, _, _, _, revision = job
    rows, error = [], None
    try:
        rows = await build_vectors(*job)
    except ProviderError as exc:
        error = exc.code
    await finish_vectors(file_id, token, revision, rows, error)
    return True
