import asyncio
import threading
import unittest
from unittest.mock import patch

from app.embedding import async_embed
from app.provider_http import ProviderError


class AsyncEmbeddingTests(unittest.IsolatedAsyncioTestCase):
    async def test_runs_off_event_loop_and_returns_result(self):
        started = threading.Event()
        release = threading.Event()
        def slow_embed(model_id, inputs):
            started.set()
            if not release.wait(timeout=3):
                raise AssertionError('Event loop could not release worker')
            return [[0.1, 0.2]]

        with patch('app.embedding.embed', side_effect=slow_embed) as call:
            task = asyncio.create_task(async_embed('model-id', ['text']))
            try:
                for _ in range(100):
                    if started.is_set():
                        break
                    await asyncio.sleep(0.01)
                self.assertTrue(started.is_set())
                self.assertFalse(task.done())
                release.set()
                self.assertEqual(await asyncio.wait_for(task, 3), [[0.1, 0.2]])
                call.assert_called_once_with('model-id', ['text'])
            finally:
                release.set()

    async def test_propagates_original_error(self):
        with patch('app.embedding.embed', side_effect=ProviderError('dimension_mismatch')):
            with self.assertRaises(ProviderError) as caught:
                await async_embed('model-id', ['text'])
            self.assertEqual(caught.exception.code, 'dimension_mismatch')


if __name__ == '__main__':
    unittest.main()
