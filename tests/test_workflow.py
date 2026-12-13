import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from tracepilot.cli import run_case
from tracepilot.workflow import build_workflow


@unittest.skipUnless(importlib.util.find_spec("langgraph"), "Install the graph extra")
class WorkflowTests(unittest.TestCase):
    examples = Path(__file__).parents[1] / "examples"

    def test_graph_ranks_and_validates_citations(self):
        generate = Mock(return_value=json.dumps({
            "hypotheses": [{"statement": "Possible timeout", "supporting_ids": ["log-1"]}],
        }))
        path = self.examples / "incident.json"
        workflow = build_workflow(generate)
        direct = run_case(path, generate)
        graph = run_case(path, workflow=workflow)
        direct.pop("elapsed_ms")
        graph.pop("elapsed_ms")
        self.assertEqual(graph, direct)
        self.assertEqual(len(graph["hypotheses"]), 1)
        self.assertEqual(generate.call_count, 2)
        generate.return_value = '{"hypotheses":[{"statement":"Invalid","supporting_ids":["missing"]}]}'
        report = run_case(path, workflow=workflow)
        self.assertEqual(report["hypotheses"], [])
        self.assertEqual(report["evidence"], graph["evidence"])

    def test_graph_skips_generation_when_evidence_is_insufficient(self):
        generate = Mock()
        report = run_case(self.examples / "ambiguous.json", workflow=build_workflow(generate))
        self.assertEqual(report["status"], "insufficient_evidence")
        self.assertEqual(report["hypotheses"], [])
        generate.assert_not_called()
