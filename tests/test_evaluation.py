import unittest
from tracepilot.evaluation import evaluate_ranking
class EvaluationTests(unittest.TestCase):
    def test_rank_metrics(self):
        result=evaluate_ranking(["wrong","a","a","b"],["a","b"],3)
        self.assertEqual(result["recall_at_k"],1)
        self.assertEqual(result["precision_at_k"],2/3)
        self.assertEqual(result["mrr"],.5)
        self.assertLess(result["ndcg"],1)
    def test_empty_gold(self):
        self.assertIsNone(evaluate_ranking([],[])["ndcg"])
