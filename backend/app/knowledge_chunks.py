"""View and edit a single indexed passage."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from app.db import AsyncSessionLocal
from app.knowledge import authorize_detached_write, read
from app.knowledge_text import KEYWORD_EXPRESSION, keyword_parameters
from app.knowledge_vectors import STORE_VECTOR, embed_passages, model_signature, vector_literal
from app.models import KnowledgeBase, KnowledgeIndexTask
from app.provider_http import ProviderError

router = APIRouter(prefix="/api/knowledge")
ChunkId = Annotated[int, Path(ge=1, le=2**63 - 1)]
PAGE_SIZE = 12
CHUNK_QUERY = """
    SELECT c.id, c.file_id, c.ordinal, c.heading, c.first_line, c.last_line,
           c.content, c.edit_version, e.name AS file_name, b.embedding_model_id,
           b.embedding_signature, b.vector_revision, v.chunk_id IS NOT NULL AS vector_ready
    FROM knowledge_chunks c
    JOIN knowledge_entries e ON e.id = c.file_id
    JOIN knowledge_bases b ON b.id = e.base_id
    LEFT JOIN knowledge_vectors v ON v.chunk_id = c.id AND v.revision = b.vector_revision
    WHERE b.id = :base_id
"""
CHUNK_BY_ID = text(CHUNK_QUERY + " AND c.id = :chunk_id")
CHUNK_PAGE = text(CHUNK_QUERY + " AND c.file_id = :file_id ORDER BY c.ordinal LIMIT :limit OFFSET :offset")
UPDATE_CHUNK = text(f"""
    UPDATE knowledge_chunks SET content = :content, keywords = {KEYWORD_EXPRESSION},
           edit_version = edit_version + 1
    WHERE id = :chunk_id
""")


class ChunkEdit(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    version: int = Field(ge=0, le=2**63 - 1)

    @field_validator("content")
    @classmethod
    def valid_content(cls, value):
        value = value.replace("\r\n", "\n").strip()
        if not value or "\0" in value:
            raise ValueError("Invalid chunk content")
        return value


def public_chunk(chunk):
    return {key: chunk[key] for key in (
        "id", "file_id", "ordinal", "heading", "first_line", "last_line", "content",
        "edit_version", "file_name", "vector_ready",
    )}


async def get_chunk(db, base_id, chunk_id):
    chunk = (await db.execute(CHUNK_BY_ID, {"base_id": base_id, "chunk_id": chunk_id})).mappings().first()
    if chunk is None:
        raise HTTPException(404)
    return chunk


@router.get("/{base_id}/entries/{file_id}/chunks", dependencies=read)
async def file_chunks(base_id: UUID, file_id: UUID, page: Annotated[int, Query(ge=1, le=10000)] = 1):
    async with AsyncSessionLocal() as db:
        params = {"base_id": str(base_id), "file_id": str(file_id)}
        file_exists = await db.scalar(text("""
            SELECT EXISTS (SELECT 1 FROM knowledge_entries WHERE id = :file_id AND base_id = :base_id
                           AND storage_id IS NOT NULL)
        """), params)
        if not file_exists:
            raise HTTPException(404)
        rows = (await db.execute(CHUNK_PAGE, {
            **params, "limit": PAGE_SIZE + 1, "offset": (page - 1) * PAGE_SIZE,
        })).mappings().all()
    return {"chunks": [public_chunk(row) for row in rows[:PAGE_SIZE]], "has_more": len(rows) > PAGE_SIZE}


@router.get("/{base_id}/chunks/{chunk_id}", dependencies=read)
async def chunk_detail(base_id: UUID, chunk_id: ChunkId):
    async with AsyncSessionLocal() as db:
        return public_chunk(await get_chunk(db, str(base_id), chunk_id))


def edit_error(status, reason):
    return JSONResponse(status_code=status, content={"reason": reason})


@router.put("/{base_id}/chunks/{chunk_id}", dependencies=[Depends(authorize_detached_write)])
async def edit_chunk(base_id: UUID, chunk_id: ChunkId, data: ChunkEdit):
    key = str(base_id)
    async with AsyncSessionLocal() as db:
        snapshot = await get_chunk(db, key, chunk_id)
        if snapshot.edit_version != data.version:
            return edit_error(409, "chunk_changed")
        if snapshot.content == data.content:
            return public_chunk(snapshot)
        model_id, signature, revision = snapshot.embedding_model_id, snapshot.embedding_signature, snapshot.vector_revision
        if model_id and await model_signature(db, model_id) != signature:
            return edit_error(409, "chunk_model_changed")

    embedding = None
    if model_id:
        title = "\n".join(filter(None, (snapshot.file_name, snapshot.heading)))
        try:
            vectors = await embed_passages(model_id, [(title, data.content)], signature)
            embedding = vector_literal(vectors[0])
        except ProviderError as exc:
            if exc.code == "model_changed":
                return edit_error(409, "chunk_model_changed")
            return edit_error(502, "chunk_embedding_failed")

    async with AsyncSessionLocal.begin() as db:
        # Match the lock order used by model settings and deletion.
        base = await db.get(KnowledgeBase, key, with_for_update=True)
        if base is None or not await db.get(KnowledgeIndexTask, snapshot.file_id, with_for_update=True):
            raise HTTPException(404)
        current = await get_chunk(db, key, chunk_id)
        if current.edit_version != data.version:
            return edit_error(409, "chunk_changed")
        if base.vector_revision != revision or (model_id and await model_signature(db, model_id) != signature):
            return edit_error(409, "chunk_model_changed")
        await db.execute(UPDATE_CHUNK, {
            "chunk_id": chunk_id, "content": data.content,
            **keyword_parameters(current.file_name, current.heading, data.content),
        })
        await db.execute(text("DELETE FROM knowledge_vectors WHERE chunk_id = :chunk_id"), {"chunk_id": chunk_id})
        if embedding is not None:
            await db.execute(STORE_VECTOR, {"chunk_id": chunk_id, "embedding": embedding, "revision": revision,
                                           "edit_version": data.version + 1})
        return public_chunk(await get_chunk(db, key, chunk_id))
