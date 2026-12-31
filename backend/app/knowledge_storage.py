"""Store incoming files by opaque identifiers without trusting user paths."""
import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import AsyncIterable
from uuid import uuid4


class UploadTooLarge(Exception):
    pass


@dataclass(frozen=True)
class StoredFile:
    id: str
    size: int


async def _finish_io(fn, *args):
    """Wait for an in-flight file operation even if its caller is cancelled."""
    task = asyncio.create_task(asyncio.to_thread(fn, *args))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        try:
            await task
        finally:
            raise


async def store_stream(root: Path, chunks: AsyncIterable[bytes], max_bytes: int) -> StoredFile:
    """Write an upload under a generated ID; remove partial files on failure."""
    if max_bytes < 0:
        raise ValueError('max_bytes must be nonnegative')
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    file_id = str(uuid4())
    path = root / file_id
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o600)
    size = 0
    complete = False
    try:
        with os.fdopen(descriptor, 'wb', buffering=0) as output:
            async for chunk in chunks:
                if not isinstance(chunk, bytes):
                    raise TypeError('upload chunks must be bytes')
                size += len(chunk)
                if size > max_bytes:
                    raise UploadTooLarge()
                if chunk:
                    written = await _finish_io(output.write, chunk)
                    if written != len(chunk):
                        raise OSError('incomplete file write')
            await _finish_io(os.fsync, output.fileno())
        complete = True
        return StoredFile(id=file_id, size=size)
    finally:
        if not complete:
            path.unlink(missing_ok=True)
