import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import any_, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import current_session, database, require_write
from app.db import AsyncSessionLocal
from app.knowledge_storage import store_stream, UploadTooLarge
from app.models import KnowledgeBase, KnowledgeEntry as Entry, KnowledgeIndexTask as Task, ModelReference, new_id

router = APIRouter(prefix="/api/knowledge")
read = [Depends(current_session)]
write = [Depends(require_write)]
ROOT = Path("knowledge-data")
MAX_SIZE = 1024 ** 3
slots = asyncio.Semaphore(3)


def valid_name(name: str) -> str:
    if not name.strip() or name in {".", ".."} or any(c in "/\\" or ord(c) < 32 for c in name):
        raise ValueError("Invalid name")
    return name


Name = Annotated[str, Field(max_length=255), AfterValidator(valid_name)]


class Named(BaseModel):
    name: Name


class Item(Named):
    original_name: Name | None = None
    parent: int | None = Field(default=None, ge=0)
    size: int | None = Field(default=None, ge=0, le=MAX_SIZE)


class Manifest(BaseModel):
    parent_id: UUID | None = None
    items: list[Item] = Field(min_length=1, max_length=10000)


@router.get("/", dependencies=read)
async def bases():
    async with AsyncSessionLocal() as db:
        rows = await db.scalars(select(KnowledgeBase).order_by(KnowledgeBase.name))
        return [{"id": row.id, "name": row.name} for row in rows]


@router.post("/", dependencies=write)
async def create_base(data: Named):
    try:
        async with AsyncSessionLocal.begin() as db:
            base = KnowledgeBase(name=data.name)
            db.add(base)
        return {"id": base.id, "name": base.name}
    except IntegrityError:
        raise HTTPException(409)


async def check_target(db, base_id, parent_id, lock=False):
    if not await db.get(KnowledgeBase, base_id, with_for_update=lock):
        raise HTTPException(404)
    if parent_id:
        parent = await db.get(Entry, parent_id)
        if not parent or parent.base_id != base_id or parent.size is not None:
            raise HTTPException(404)


@router.get("/{base_id}", dependencies=read)
async def listing(base_id: UUID, parent_id: UUID | None = None):
    key, target = str(base_id), str(parent_id) if parent_id else None
    async with AsyncSessionLocal() as db:
        await check_target(db, key, target)
        rows = await db.execute(
            select(Entry.id, Entry.name, Entry.size, Task.status, Task.error, Task.vector_status, Task.vector_error)
            .outerjoin(Task, Task.file_id == Entry.id)
            .where(Entry.base_id == key, Entry.parent_id == target, Entry.expires_at.is_(None))
            .order_by(Entry.size.is_not(None), Entry.name)
        )
        return [dict(row) for row in rows.mappings()]


@router.post("/{base_id}/prepare", dependencies=write)
async def prepare(base_id: UUID, data: Manifest):
    key, target = str(base_id), str(data.parent_id) if data.parent_id else None
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal.begin() as db:
        # Serialize only manifest admission within this base, never file transfers.
        await check_target(db, key, target, lock=True)
        await db.execute(delete(Entry).where(Entry.base_id == key, Entry.expires_at <= now))
        names = await db.scalars(select(Entry.name).where(Entry.base_id == key, Entry.parent_id == target))
        seen = {(target, name) for name in names}
        conflicts, entries = [], []
        for index, item in enumerate(data.items):
            parent = target
            if item.parent is not None:
                if item.parent >= index or entries[item.parent].size is not None:
                    raise HTTPException(422)
                parent = entries[item.parent].id
            if (parent, item.name) in seen:
                conflicts.append(index)
            seen.add((parent, item.name))
            entries.append(Entry(
                id=new_id(), base_id=key, parent_id=parent, name=item.name,
                original_name=item.original_name or item.name, size=item.size,
                expires_at=now + timedelta(hours=24) if item.size is not None else None,
            ))
        if conflicts:
            return JSONResponse({"conflicts": conflicts}, status_code=409)
        db.add_all(entries)
    return {"ids": [entry.id for entry in entries]}


def reservation(file_id):
    return (Entry.id == str(file_id), Entry.expires_at.is_not(None))


@router.delete("/uploads/{file_id}", dependencies=write)
async def release(file_id: UUID):
    async with AsyncSessionLocal.begin() as db:
        await db.execute(delete(Entry).where(*reservation(file_id)))
    return {"ok": True}


def authorize_detached_write(_=Depends(require_write), auth_db: Session = Depends(database)):
    # Release the sync connection before streaming a file or calling an external provider.
    auth_db.close()


@router.put("/uploads/{file_id}", dependencies=[Depends(authorize_detached_write)])
async def upload(file_id: UUID, request: Request):
    async with slots:
        async with AsyncSessionLocal() as db:
            size = await db.scalar(select(Entry.size).where(
                *reservation(file_id), Entry.expires_at > datetime.now(timezone.utc)))
        if size is None:
            raise HTTPException(404)
        try:
            stored = await store_stream(ROOT, request.stream(), size)
        except UploadTooLarge:
            raise HTTPException(413)
        flushed = False
        try:
            if stored.size != size:
                raise HTTPException(422)
            async with AsyncSessionLocal.begin() as db:
                result = await db.execute(update(Entry).where(*reservation(file_id)).values(
                    storage_id=stored.id, expires_at=None))
                if not result.rowcount:
                    raise HTTPException(409)
                db.add(Task(file_id=str(file_id), status="waiting_index"))
                await db.flush()
                flushed = True
        except BaseException:
            # A disconnected COMMIT can still succeed. Never delete a possibly
            # committed file when the transaction outcome is unknown.
            if not flushed:
                (ROOT / stored.id).unlink(missing_ok=True)
            raise
    return {"id": str(file_id), "status": "waiting_index"}


def remove_files(storage_ids):
    failed = 0
    for storage_id in storage_ids:
        try:
            (ROOT / str(UUID(storage_id))).unlink(missing_ok=True)
        except (OSError, ValueError):
            logging.exception("Cannot remove knowledge file %s", storage_id)
            failed += 1
    return failed


async def remove_scope(key: str, entry_id: str | None):
    async with AsyncSessionLocal.begin() as db:
        await check_target(db, key, None, lock=True)
        scope = select(Entry.id).where(Entry.base_id == key)
        if entry_id:
            branch = scope.where(Entry.id == entry_id).cte(recursive=True)
            branch = branch.union_all(scope.join(branch, Entry.parent_id == branch.c.id))
            scope = select(branch.c.id)

        # Lock against transfer completion and use a single array parameter
        # even when a directory contains many batches.
        rows = (await db.execute(
            select(Entry.id, Entry.storage_id, Entry.expires_at)
            .where(Entry.id.in_(scope)).with_for_update()
        )).all()
        if entry_id and not rows:
            raise HTTPException(404)
        now = datetime.now(timezone.utc)
        if any(row.expires_at and row.expires_at > now for row in rows):
            raise HTTPException(409, detail="pending_upload")
        ids = [row.id for row in rows]
        if ids:
            await db.execute(delete(Task).where(Task.file_id == any_(ids)))
            await db.execute(delete(Entry).where(Entry.id == any_(ids)))
        if not entry_id:
            await db.execute(delete(ModelReference).where(
                ModelReference.owner_type == "knowledge_base", ModelReference.owner_id == key))
            await db.execute(delete(KnowledgeBase).where(KnowledgeBase.id == key))

    failed = await asyncio.to_thread(remove_files, [r.storage_id for r in rows if r.storage_id])
    return {"cleanup_failed": failed}


@router.delete("/{base_id}/entries/{entry_id}", dependencies=write)
async def delete_entry(base_id: UUID, entry_id: UUID):
    return await remove_scope(str(base_id), str(entry_id))


@router.delete("/{base_id}", dependencies=write)
async def delete_base(base_id: UUID):
    return await remove_scope(str(base_id), None)
