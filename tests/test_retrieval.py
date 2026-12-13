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

    def test_equal_scores_order_by_id(self):
        now = datetime.now(UTC)
        evidence = tuple(Evidence(key, Source.LOG, "api", now, "pool timeout", key)
                         for key in ("z", "a"))
        self.assertEqual([key for key, _ in bm25("pool timeout", evidence)], ["a", "z"])

    def test_bm25_matches_reference_for_repeated_terms_and_uneven_documents(self):
        from math import log

        now = datetime.now(UTC)
        evidence = (
            Evidence("a", Source.LOG, "api", now, "pool pool timeout", "a"),
            Evidence("b", Source.LOG, "api", now, "pool", "b"),
        )
        scores = dict(bm25("pool timeout pool", evidence))
        pool_idf = log(1 + .5 / 2.5)
        timeout_idf = log(1 + 1.5 / 1.5)
        norm_a = 1.2 * (.25 + .75 * 4 / 3)
        norm_b = 1.2 * (.25 + .75 * 2 / 3)
        self.assertAlmostEqual(scores["a"], pool_idf * 4.4 / (2 + norm_a)
                               + timeout_idf * 2.2 / (1 + norm_a))
        self.assertAlmostEqual(scores["b"], pool_idf * 2.2 / (1 + norm_b))
