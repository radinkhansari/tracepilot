import unittest
from pathlib import Path
from tracepilot.benchmark import benchmark
class BenchmarkTests(unittest.TestCase):
    def test_replay(self):
        result=benchmark(Path(__file__).parents[1]/"examples")
        self.assertEqual(result["macro"]["recall_at_k"],1)
        self.assertGreaterEqual(len(result["cases"]),1)
