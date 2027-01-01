"""Search PostgreSQL chunks through keyword and vector retrieval."""
import asyncio
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from app.db import AsyncSessionLocal
from app.knowledge import authorize_detached_write
from app.knowledge_text import keyword_tokens
from app.knowledge_vectors import embed_passages, model_signature, vector_literal
from app.models import KnowledgeBase
from app.provider_http import ProviderError

router = APIRouter(prefix="/api/knowledge")

KEYWORD_SEARCH = text("""
    WITH query AS (SELECT to_tsquery('simple', :terms) AS keywords)
    SELECT chunk.id, ts_rank_cd(chunk.keywords, query.keywords, 32) AS score, chunk.edit_version
    FROM knowledge_chunks chunk
    JOIN knowledge_entries entry ON entry.id = chunk.file_id
    CROSS JOIN query
    WHERE entry.base_id = :base_id AND chunk.keywords @@ query.keywords
    ORDER BY (strpos(lower(entry.name), lower(:phrase)) > 0) DESC,
             (strpos(lower(chunk.heading), lower(:phrase)) > 0) DESC,
             (strpos(lower(chunk.content), lower(:phrase)) > 0) DESC,
             score DESC, chunk.id
    LIMIT :limit
""")

VECTOR_SEARCH = text("""
    SELECT chunk.id, 1 - (vec.embedding <=> CAST(:embedding AS vector)) AS score, chunk.edit_version
    FROM knowledge_vectors vec
    JOIN knowledge_chunks chunk ON chunk.id = vec.chunk_id
    JOIN knowledge_entries entry ON entry.id = chunk.file_id
    JOIN knowledge_bases base ON base.id = entry.base_id
    WHERE base.id = :base_id AND base.vector_revision = :revision AND vec.revision = :revision
    ORDER BY vec.embedding <=> CAST(:embedding AS vector), chunk.id
    LIMIT :limit
""")

SOURCES = text("""
    WITH RECURSIVE paths AS (
        SELECT chunk.id, entry.id AS file_id, entry.parent_id, ARRAY[CAST(entry.name AS text)] AS path
        FROM knowledge_chunks chunk
        JOIN knowledge_entries entry ON entry.id = chunk.file_id
        WHERE entry.base_id = :base_id AND chunk.id = ANY(CAST(:ids AS bigint[]))
        UNION ALL
        SELECT paths.id, paths.file_id, parent.parent_id, array_prepend(CAST(parent.name AS text), paths.path)
        FROM paths
        JOIN knowledge_entries parent ON parent.id = paths.parent_id AND parent.base_id = :base_id
    )
    SELECT chunk.id, paths.file_id, paths.path, chunk.ordinal, chunk.heading,
           chunk.first_line, chunk.last_line, chunk.content, chunk.edit_version
    FROM paths JOIN knowledge_chunks chunk ON chunk.id = paths.id
    WHERE paths.parent_id IS NULL
""")


class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    mode: Literal["keyword", "vector", "hybrid"] = "hybrid"
    limit: int = Field(default=10, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def clean_query(cls, value):
        value = value.strip()
        if not value or "\0" in value:
            raise ValueError("Invalid query")
        return value


async def keywords(base_id, phrase, limit):
    terms = list(dict.fromkeys(keyword_tokens(phrase, query=True)))[:96]
    if not terms:
        return []
    async with AsyncSessionLocal() as db:
        return (await db.execute(KEYWORD_SEARCH, {
            "base_id": base_id, "phrase": phrase, "terms": " | ".join(terms), "limit": limit,
        })).all()


async def vectors(base, signature, phrase, limit):
    if not base.embedding_model_id:
        return [], "model_unconfigured"
    if not signature:
        return [], "model_unavailable"
    if signature != base.embedding_signature:
        return [], "model_changed"

    async with AsyncSessionLocal() as db:
        ready = await db.scalar(text(
            "SELECT EXISTS (SELECT 1 FROM knowledge_vectors WHERE revision = :revision)"
        ), {"revision": base.vector_revision})
    if not ready:
        return [], "vectors_not_ready"
    try:
        response = await embed_passages(base.embedding_model_id, [("", phrase)], signature)
        embedding = vector_literal(response[0])
    except ProviderError as exc:
        return [], exc.code
    async with AsyncSessionLocal() as db:
        if await model_signature(db, base.embedding_model_id) != signature:
            return [], "model_changed"
        rows = (await db.execute(VECTOR_SEARCH, {
            "base_id": base.id, "revision": base.vector_revision, "embedding": embedding, "limit": limit,
        })).all()
    return rows, None if rows else "vectors_not_ready"


def fuse(keyword_rows, vector_rows, mode):
    matches = {}
    for channel, rows in (("keyword", keyword_rows), ("vector", vector_rows)):
        for rank, (chunk_id, score) in enumerate(rows, 1):
            hit = matches.setdefault(chunk_id, {"score": 0.0, "keyword": None, "vector": None})
            hit[channel] = {"rank": rank, "score": score}
            hit["score"] += 1 / (60 + rank) if mode == "hybrid" else score
    if mode == "hybrid":
        return sorted(matches.items(), key=lambda item: (-item[1]["score"], item[0]))
    return list(matches.items())


@router.post("/{base_id}/search", dependencies=[Depends(authorize_detached_write)])
async def search(base_id: UUID, data: SearchInput):
    async with AsyncSessionLocal() as db:
        base = await db.get(KnowledgeBase, str(base_id))
        if base is None:
            raise HTTPException(404)
        signature = (await model_signature(db, base.embedding_model_id)
                     if data.mode != "keyword" and base.embedding_model_id else None)

    keyword_rows, vector_rows, warning = [], [], None
    candidates = max(20, 4 * data.limit) if data.mode == "hybrid" else data.limit
    if data.mode == "hybrid":
        keyword_rows, (vector_rows, warning) = await asyncio.gather(
            keywords(base.id, data.query, candidates), vectors(base, signature, data.query, candidates))
    elif data.mode == "keyword":
        keyword_rows = await keywords(base.id, data.query, candidates)
    else:
        vector_rows, warning = await vectors(base, signature, data.query, candidates)

    results = []
    ids = list({row.id for row in [*keyword_rows, *vector_rows]})
    if ids:
        async with AsyncSessionLocal() as db:
            sources = (await db.execute(SOURCES, {"base_id": base.id, "ids": ids})).mappings()
            by_id = {item["id"]: item for item in sources}

        def current_matches(rows):
            return [(key, score) for key, score, version in rows
                    if key in by_id and by_id[key]["edit_version"] == version]

        ranked = fuse(current_matches(keyword_rows), current_matches(vector_rows), data.mode)[:data.limit]
        results = [{**by_id[key], **scores} for key, scores in ranked]
    return {"mode": data.mode, "warning": warning, "results": results}
