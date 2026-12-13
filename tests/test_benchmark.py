import unittest
from pathlib import Path
from tracepilot.benchmark import benchmark, compare_baseline
class BenchmarkTests(unittest.TestCase):
    def test_replay(self):
        result=benchmark(Path(__file__).parents[1]/"examples")
        self.assertEqual(result["macro"]["recall_at_k"],1)
        self.assertGreaterEqual(len(result["cases"]),1)
        self.assertEqual(result["backend"], "keyword")
        from hashlib import sha256

        cases = Path(__file__).parents[1] / "examples"
        for case in result["cases"]:
            self.assertEqual(case["fixture_sha256"], sha256((cases / case["case"]).read_bytes()).hexdigest())
            self.assertLessEqual(len(case["ranked_ids"]), result["k"])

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
        self.assertEqual(result["backend"], "hybrid_reranked")
        self.assertTrue(embed.called)
        self.assertTrue(rerank.called)

    def test_compare_baseline_requires_same_fixtures_and_cutoff(self):
        from copy import deepcopy

        baseline = benchmark(Path(__file__).parents[1] / "examples")
        candidate = deepcopy(baseline)
        candidate["backend"] = "hybrid"
        candidate["macro"]["recall_at_k"] = 0.75
        comparison = compare_baseline(baseline, candidate)
        self.assertEqual(comparison["baseline_backend"], "keyword")
        self.assertEqual(comparison["macro_delta"]["recall_at_k"], -0.25)
        candidate["cases"][0]["fixture_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "fixture snapshots"):
            compare_baseline(baseline, candidate)

        candidate = deepcopy(baseline)
        candidate["k"] = 4
        with self.assertRaisesRegex(ValueError, "cutoff"):
            compare_baseline(baseline, candidate)

    def test_reasoning_evaluation_separates_gated_and_empty_outputs(self):
        from unittest.mock import Mock

        generate = Mock(side_effect=[
            '{"hypotheses":[{"statement":"Pool timeout","supporting_ids":["log-1"]}]}',
            '{"hypotheses":[{"statement":"Bad reference","supporting_ids":["missing"]}]}',
        ])
        report = benchmark(Path(__file__).parents[1] / "examples", generate=generate)
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(report["reasoning"], {
            "eligible_cases": 2,
            "cases_with_validated_hypotheses": 1,
            "generation_coverage": 0.5,
            "macro_support_label_precision": 1.0,
        })
        cases = {case["case"]: case["reasoning"] for case in report["cases"]}
        self.assertFalse(cases["ambiguous.json"]["generation_allowed"])
        self.assertTrue(cases["network.json"]["generation_allowed"])
        self.assertIsNone(cases["network.json"]["support_label_precision"])
