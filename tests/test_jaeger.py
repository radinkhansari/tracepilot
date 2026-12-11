import unittest
from tracepilot.integrations.jaeger import trace_evidence
class JaegerTests(unittest.TestCase):
    def test_trace(self):
        span={"traceID":"t","spanID":"s","processID":"p","operationName":"checkout","duration":123,"startTime":1000000,"tags":[{"key":"error","value":True}]}
        result=trace_evidence({"data":[{"processes":{"p":{"serviceName":"api"}},"spans":[span,span]}]})
        self.assertEqual(len(result),1)
        self.assertIn("error=True",result[0].content)
        self.assertEqual(result[0].service,"api")
