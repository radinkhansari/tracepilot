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
