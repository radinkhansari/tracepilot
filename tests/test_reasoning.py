import unittest
from datetime import datetime,UTC
from tracepilot.domain import Incident,Evidence,Source
from tracepilot.reasoning import reason
class ReasoningTests(unittest.TestCase):
    def setUp(self):
        n=datetime.now(UTC)
        self.i=Incident("i","api",n,"timeout")
        self.e=(Evidence("a",Source.LOG,"api",n,"timeout","a"),Evidence("b",Source.GITHUB,"api",n,"timeout change","b"))
    def test_citations(self):
        _, h=reason(self.i,self.e,lambda _: '{"hypotheses":[{"statement":"possible timeout regression","supporting_ids":["a","b"]}]}')
        self.assertEqual(len(h),1)
    def test_fabrication_rejected(self):
        _,h=reason(self.i,self.e,lambda _: '{"hypotheses":[{"statement":"cause","supporting_ids":["fake"]}]}')
        self.assertEqual(h,())
    def test_abstention_without_model(self):
        def fail(_): raise AssertionError("model must not run")
        self.assertEqual(reason(self.i,self.e[:1],fail)[1],())

    def test_unavailable_local_model_preserves_report(self):
        def unavailable(_):
            raise ConnectionRefusedError("local service unavailable")
        report, hypotheses = reason(self.i, self.e, unavailable)
        self.assertEqual(report.status, "review_required")
        self.assertEqual(len(report.evidence), 2)
        self.assertEqual(hypotheses, ())
