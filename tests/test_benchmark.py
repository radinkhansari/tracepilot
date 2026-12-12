import unittest
from pathlib import Path
from tracepilot.benchmark import benchmark
class BenchmarkTests(unittest.TestCase):
    def test_replay(self):
        result=benchmark(Path(__file__).parents[1]/"examples")
        self.assertEqual(result["macro"]["recall_at_k"],1)
        self.assertGreaterEqual(len(result["cases"]),1)

    def test_rejects_unknown_labels(self):
        import json
        from tempfile import TemporaryDirectory
        example = Path(__file__).parents[1] / "examples/incident.json"
        case = json.loads(example.read_text())
        case["relevant_ids"] = ["missing"]
        with TemporaryDirectory() as directory:
            (Path(directory) / "case.json").write_text(json.dumps(case))
            with self.assertRaisesRegex(ValueError, "case.json"):
                benchmark(directory)

    def test_rejects_unsupported_cutoff(self):
        with self.assertRaisesRegex(ValueError, "replay retrieves eight"):
            benchmark(".", k=9)

    def test_benchmark_uses_supplied_retrieval_backend(self):
        from unittest.mock import Mock

        embed = Mock(side_effect=lambda texts: [[1.0, 0.0] for _ in texts])
        rerank = Mock(side_effect=lambda pairs: [0.0 for _ in pairs])
        result = benchmark(Path(__file__).parents[1] / "examples", embed=embed, rerank=rerank)
        self.assertEqual(len(result["cases"]), 4)
        self.assertTrue(embed.called)
        self.assertTrue(rerank.called)
