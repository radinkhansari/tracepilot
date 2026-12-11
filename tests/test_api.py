import json
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from tracepilot.api import app
class APITests(unittest.TestCase):
    def setUp(self):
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
