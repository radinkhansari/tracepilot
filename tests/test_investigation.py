import unittest
from datetime import datetime, UTC, timedelta
from tracepilot.domain import Evidence, Incident, Source
from tracepilot.investigation import investigate
class InvestigationTests(unittest.TestCase):
    def test_correlates_sources_without_claiming_causation(self):
        now=datetime.now(UTC)
        i=Incident("i","api",now,"timeout")
        rows=(Evidence("1",Source.LOG,"api",now,"timeout","log:1"),
              Evidence("2",Source.GITHUB,"api",now,"timeout config","git:2"),
              Evidence("3",Source.LOG,"other",now,"timeout","log:3"),
              Evidence("4",Source.LOG,"api",now-timedelta(days=3),"timeout","log:4"))
        report=investigate(i,rows)
        self.assertEqual(report.status,"review_required")
        self.assertEqual({e.id for e in report.evidence},{"1","2"})
        self.assertEqual(investigate(i,rows[:1]).status,"insufficient_evidence")
