import unittest
from datetime import datetime, UTC
from tracepilot.domain import Evidence, Hypothesis, Incident, Source

class DomainTests(unittest.TestCase):
    def setUp(self):
        self.evidence = Evidence("e1", Source.LOG, "checkout", datetime.now(UTC), "timeout", "log:1")

    def test_valid_hypothesis(self):
        Hypothesis("Connection timeout", ("e1",)).validate((self.evidence,))

    def test_unknown_reference(self):
        with self.assertRaises(ValueError):
            Hypothesis("Cause", ("missing",)).validate((self.evidence,))

    def test_no_support(self):
        with self.assertRaises(ValueError):
            Hypothesis("Cause", ()).validate((self.evidence,))

    def test_contradictory_reference(self):
        with self.assertRaises(ValueError):
            Hypothesis("Cause", ("e1",), ("e1",)).validate((self.evidence,))

    def test_naive_timestamp(self):
        with self.assertRaises(ValueError):
            Incident("i", "checkout", datetime.now(), "timeout")
