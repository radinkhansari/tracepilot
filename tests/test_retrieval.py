import unittest
from datetime import datetime, UTC
from tracepilot.domain import Evidence, Source
from tracepilot.retrieval import bm25, fuse

class RetrievalTests(unittest.TestCase):
    def test_exact_error_and_empty(self):
        items = tuple(Evidence(str(i), Source.LOG, "api", datetime.now(UTC), content, str(i))
                      for i, content in enumerate(["pool timeout timeout", "successful request"]))
        self.assertEqual(bm25("timeout", items)[0][0], "0")
        self.assertEqual(bm25("missing", items), [])
        self.assertEqual(bm25("timeout", ()), [])
    def test_fusion_rewards_agreement(self):
        self.assertEqual(fuse(["a","b"], ["c","b"])[0], "b")
    def test_duplicate_not_double_counted(self):
        self.assertEqual(fuse(["b","b","a"], ["a"])[0], "a")
