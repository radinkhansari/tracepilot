import unittest
from pathlib import Path
from tracepilot.cli import run_case
class CLITests(unittest.TestCase):
    def test_example_replays(self):
        result=run_case(Path(__file__).parents[1]/"examples/incident.json")
        self.assertEqual(result["evaluation"]["recall"],1.0)
        self.assertEqual(result["status"],"review_required")
    def test_local_reasoning(self):
        result=run_case(Path(__file__).parents[1]/"examples/incident.json",lambda _: '{"hypotheses":[{"statement":"Possible pool timeout","supporting_ids":["log-1"]}]}')
        self.assertEqual(len(result["hypotheses"]),1)

    def test_missing_trace_export_keeps_fixture(self):
        fixture = Path(__file__).parents[1] / "examples/incident.json"
        result = run_case(fixture, jaeger_path=fixture / "missing")
        self.assertEqual(result["source_errors"], {"jaeger": "NotADirectoryError"})
        self.assertEqual(len(result["evidence"]), 3)
        self.assertNotIn("evaluation", result)

    def test_cli_routes_local_models_to_replay(self):
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from tracepilot.cli import main

        with patch("sys.argv", ["tracepilot", "case.json", "--embedding-model-dir",
                                "encoder", "--reranker-model-dir", "ranker"]), \
             patch("tracepilot.models.LocalModels") as models, \
             patch("tracepilot.cli.run_case", return_value={}) as replay, \
             redirect_stdout(io.StringIO()):
            main()
        models.assert_called_once_with(Path("encoder"), Path("ranker"))
        self.assertIs(replay.call_args.kwargs["embed"], models.return_value.embed)
        self.assertIs(replay.call_args.kwargs["rerank"], models.return_value.rerank)

    def test_replay_uses_supplied_embedding(self):
        from unittest.mock import Mock

        fixture = Path(__file__).parents[1] / "examples/incident.json"
        embed = Mock(side_effect=lambda texts: [[1.0, 0.0] for _ in texts])
        result = run_case(fixture, embed=embed)
        self.assertTrue(embed.called)
        self.assertEqual(len(result["evidence"]), 3)

    def test_replay_includes_read_only_github_source(self):
        from datetime import datetime, timedelta
        import json
        from unittest.mock import Mock
        from tracepilot.domain import Evidence, Source

        fixture = Path(__file__).parents[1] / "examples/incident.json"
        incident = json.loads(fixture.read_text())["incident"]
        start = datetime.fromisoformat(incident["started_at"])
        github = Mock()
        github.commits.return_value = (
            Evidence("github-extra", Source.GITHUB, incident["service"], start,
                     incident["symptoms"], "https://github.com/owner/repo/commit/example"),
        )
        report = run_case(fixture, github=github, github_repo=("owner", "repo"))
        github.commits.assert_called_once_with(
            "owner", "repo", incident["service"], start - timedelta(hours=24), start,
        )
        self.assertIn("github-extra", [item["id"] for item in report["evidence"]])
        self.assertNotIn("evaluation", report)

        github.commits.side_effect = OSError("upstream failure")
        report = run_case(fixture, github=github, github_repo=("owner", "repo"))
        self.assertEqual(report["source_errors"], {"github": "OSError"})
        self.assertEqual(len(report["evidence"]), 3)

    def test_jsonl_log_source_replays_and_reports_failure(self):
        import json
        from tempfile import TemporaryDirectory

        fixture = Path(__file__).parents[1] / "examples/incident.json"
        incident = json.loads(fixture.read_bytes())["incident"]
        row = json.dumps({"timestamp": incident["started_at"], "service": incident["service"],
                          "message": "checkout database connection timeout log export marker"})
        with TemporaryDirectory() as directory:
            export = Path(directory) / "logs.jsonl"
            export.write_text(f"{row}\n\n{row}\n", encoding="utf-8")
            report = run_case(fixture, log_path=export)
            matched = [item for item in report["evidence"] if "log export marker" in item["content"]]
            self.assertEqual(len(matched), 1)
            self.assertNotIn("evaluation", report)

            export.write_text(f"{row}\nmalformed\n", encoding="utf-8")
            report = run_case(fixture, log_path=export)
            self.assertEqual(report["source_errors"], {"logs": "JSONDecodeError"})
            self.assertEqual(len(report["evidence"]), 3)
