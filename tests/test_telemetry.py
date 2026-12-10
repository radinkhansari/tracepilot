import unittest
from tracepilot.telemetry import logs, metrics
class TelemetryTests(unittest.TestCase):
    def test_log_dedup(self):
        row = {"timestamp":"2026-12-10T00:00:00Z","service":"api","message":"timeout"}
        self.assertEqual(len(logs([row,row])),1)
    def test_metric_summary(self):
        payload={"status":"success","data":{"resultType":"matrix","result":[{"metric":{"job":"api"},"values":[[100,"1"],[101,"NaN"],[102,"9"]]}]}}
        self.assertIn("max=9",metrics(payload,"api","latency")[0].content)
    def test_metric_error(self):
        with self.assertRaises(ValueError):
            metrics({"status":"error"},"api","latency")
