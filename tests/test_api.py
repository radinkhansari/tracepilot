import json
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from tracepilot.api import app, get_store
from tracepilot.store import ReportStore
import tempfile
class APITests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app.dependency_overrides[get_store]=lambda: ReportStore(Path(tmp.name)/"test.db")
        self.addCleanup(app.dependency_overrides.clear)
        self.client=TestClient(app)
        self.body=json.loads((Path(__file__).parents[1]/"examples/incident.json").read_text())
    def test_health(self):
        self.assertEqual(self.client.get("/health").json(),{"status":"ok"})
    def test_investigation(self):
        r=self.client.post("/investigations",json=self.body)
        self.assertEqual(r.status_code,200)
        self.assertEqual(len(r.json()["evidence"]),3)
    def test_duplicate_rejected(self):
        self.body["evidence"].append(self.body["evidence"][0])
        self.assertEqual(self.client.post("/investigations",json=self.body).status_code,422)

    def test_report_round_trip(self):
        report=self.client.post("/investigations",json=self.body).json()
        self.assertEqual(self.client.get("/investigations/"+report["report_id"]).json(),report)
        self.assertEqual(self.client.get("/investigations/missing").status_code,404)
    def test_dashboard(self):
        response=self.client.get("/")
        self.assertEqual(response.status_code,200)
        self.assertIn("TracePilot",response.text)
        self.assertIn("text/html",response.headers["content-type"])

    def test_logs_summary_without_evidence_content(self):
        with self.assertLogs("tracepilot.api", level="INFO") as logs:
            response = self.client.post("/investigations", json=self.body)
        self.assertEqual(response.status_code, 200)
        self.assertIn("evidence_count=3", logs.output[0])
        self.assertNotIn(self.body["evidence"][0]["content"], logs.output[0])
