"""Process persistent knowledge indexing jobs outside the API process."""
import asyncio
import logging
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from sqlalchemy import and_, func, or_, select, text

from app.db import AsyncSessionLocal, async_engine
from app.knowledge_text import DocumentError, KEYWORD_EXPRESSION, keyword_parameters, read_chunks
from app.knowledge_vectors import index_vectors
from app.models import KnowledgeEntry as Entry, KnowledgeIndexTask as Task, new_id

logger = logging.getLogger(__name__)
ROOT = Path("knowledge-data")
LEASE = timedelta(minutes=2)
STORE_CHUNK = text(f"""
    INSERT INTO knowledge_chunks (file_id, ordinal, heading, first_line, last_line, content, keywords)
    VALUES (:file_id, :ordinal, :heading, :first_line, :last_line, :content, {KEYWORD_EXPRESSION})
""")


async def claim_keywords():
    async with AsyncSessionLocal.begin() as db:
        row = (await db.execute(
            select(Task, Entry.storage_id, Entry.name, Entry.original_name)
            .join(Entry, Entry.id == Task.file_id)
            .where(or_(Task.status == "waiting_index",
                       and_(Task.status == "indexing", Task.lease_until <= func.now())))
            .order_by(Task.created_at, Task.file_id).limit(1).with_for_update(of=Task, skip_locked=True)
        )).first()
        if row is None:
            return None
        task, storage_id, name, original_name = row
        task.status = "indexing"
        task.lease_token = new_id()
        task.lease_until = func.now() + LEASE
        return task.file_id, task.lease_token, storage_id, name, original_name


def prepare_keywords(file_id, storage_id, name, original_name):
    rows = []
    for ordinal, chunk in enumerate(read_chunks(ROOT, storage_id, original_name)):
        rows.append({
            "file_id": file_id, "ordinal": ordinal, **asdict(chunk),
            **keyword_parameters(name, chunk.heading, chunk.content),
        })
    return rows


async def finish_keywords(file_id, token, rows, error):
    async with AsyncSessionLocal.begin() as db:
        task = await db.get(Task, file_id, with_for_update=True)
        if task is None or task.lease_token != token:
            return
        if rows:
            await db.execute(STORE_CHUNK, rows)
        task.status = "keyword_ready" if rows else "unsupported" if error == "unsupported_format" else "index_failed"
        task.error = error
        task.lease_token = None
        task.lease_until = None


async def index_keywords():
    job = await claim_keywords()
    if job is None:
        return False
    file_id, token, storage_id, name, original_name = job
    rows, error = [], None
    try:
        rows = await asyncio.to_thread(prepare_keywords, file_id, storage_id, name, original_name)
    except DocumentError as exc:
        error = str(exc)
    except (OSError, ValueError):
        error = "file_unavailable"
    await finish_keywords(file_id, token, rows, error)
    return True


async def run():
    try:
        while True:
            try:
                if await index_keywords() or await index_vectors():
                    continue
            except Exception:
                logger.exception("Knowledge indexing worker failed to process a job")
            await asyncio.sleep(1)
    finally:
        await async_engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
