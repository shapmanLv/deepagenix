import asyncio
import tempfile
import threading
import unittest
from pathlib import Path
from uuid import UUID
from unittest.mock import patch

from app.knowledge_storage import UploadTooLarge, store_stream


class StorageTests(unittest.IsolatedAsyncioTestCase):
    async def test_stores_by_unique_id(self):
        async def chunks():
            yield b'hello'
            yield b' world'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = await store_stream(root, chunks(), 20)
            second = await store_stream(root, chunks(), 20)
            self.assertNotEqual(first.id, second.id)
            self.assertEqual(str(UUID(first.id)), first.id)
            self.assertEqual(first.size, 11)
            self.assertEqual((root / first.id).read_bytes(), b'hello world')

    async def test_limit_and_stream_failure_remove_partial_file(self):
        async def oversized():
            yield b'hello'
            yield b' world'
        async def failed():
            yield b'partial'
            raise RuntimeError('interrupted')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(UploadTooLarge):
                await store_stream(root, oversized(), 5)
            self.assertEqual(list(root.iterdir()), [])
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                await store_stream(root, failed(), 100)
            self.assertEqual(list(root.iterdir()), [])

    async def test_cancelled_upload_removes_partial_file(self):
        started = asyncio.Event()
        async def chunks():
            yield b'partial'
            started.set()
            await asyncio.Event().wait()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            task = asyncio.create_task(store_stream(root, chunks(), 100))
            await asyncio.wait_for(started.wait(), 5)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(list(root.iterdir()), [])

    async def test_cancel_during_disk_operation_waits_for_worker_before_cleanup(self):
        started = threading.Event()
        release = threading.Event()

        def slow_sync(_descriptor):
            started.set()
            if not release.wait(timeout=5):
                raise RuntimeError('worker not released')

        async def chunks():
            yield b'content'

        with tempfile.TemporaryDirectory() as directory, patch('app.knowledge_storage.os.fsync', side_effect=slow_sync):
            root = Path(directory)
            task = asyncio.create_task(store_stream(root, chunks(), 100))
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 5))
                task.cancel()
                await asyncio.sleep(0.05)
                self.assertFalse(task.done())
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertEqual(list(root.iterdir()), [])
            finally:
                release.set()


if __name__ == '__main__':
    unittest.main()
