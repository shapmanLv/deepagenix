import unittest
from unittest.mock import AsyncMock, patch

from app.knowledge_vectors import embed_passages


class KnowledgeVectorWindowTests(unittest.IsolatedAsyncioTestCase):
    async def test_long_passages_keep_all_text_and_combine_windows(self):
        title = "菜谱"
        first = "甲" * 347
        tail = "乙" * 50
        provider = AsyncMock(return_value=[[3, 0], [0, 4], [1, 1]])
        with patch("app.knowledge_vectors.async_embed", provider):
            vectors = await embed_passages("model", [(title, first + tail), ("", "搜索")], "signature")
        provider.assert_awaited_once_with(
            "model", [title + "\n" + first, title + "\n" + tail, "搜索"], expected_signature="signature"
        )
        self.assertEqual(vectors[0], [347.0, 50.0])
        self.assertAlmostEqual(vectors[1][0], vectors[1][1])

    async def test_skips_whitespace_only_windows(self):
        provider = AsyncMock(return_value=[[1, 0], [0, 1]])
        with patch("app.knowledge_vectors.async_embed", provider):
            await embed_passages("model", [("", "甲" * 350 + " " * 350 + "乙")], "signature")
        provider.assert_awaited_once_with("model", ["甲" * 350, "乙"], expected_signature="signature")


if __name__ == "__main__":
    unittest.main()
