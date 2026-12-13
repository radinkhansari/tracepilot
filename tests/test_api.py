import importlib.util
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
        from unittest.mock import patch
        self.enterContext(patch.dict("os.environ", {
            "TRACEPILOT_EMBEDDING_MODEL_DIR": "", "TRACEPILOT_RERANKER_MODEL_DIR": "",
            "TRACEPILOT_OLLAMA_MODEL": "", "TRACEPILOT_LANGGRAPH": "",
        }))
        self.client=self.enterContext(TestClient(app))
        self.body=json.loads((Path(__file__).parents[1]/"examples/incident.json").read_text())
    def test_health(self):
        self.assertEqual(self.client.get("/health").json(),{"status":"ok"})
    def test_readiness_checks_sqlite_without_altering_liveness(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "reports.db"
            with patch.dict("os.environ", {"TRACEPILOT_DB": str(db_path)}):
                self.assertEqual(self.client.get("/ready").json(), {"status": "ready"})
                self.assertTrue(db_path.is_file())
            with patch.dict("os.environ", {"TRACEPILOT_DB": str(Path(directory) / "missing" / "reports.db")}):
                with self.assertLogs("tracepilot.api", level="WARNING") as logs:
                    response = self.client.get("/ready")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"detail": "Report storage unavailable"})
                self.assertNotIn(directory, logs.output[0])
                self.assertEqual(self.client.get("/health").status_code, 200)

    def test_investigation(self):
        r=self.client.post("/investigations",json=self.body)
        self.assertEqual(r.status_code,200)
        self.assertEqual(len(r.json()["evidence"]),3)
    def test_duplicate_rejected(self):
        self.body["evidence"].append(self.body["evidence"][0])
        self.assertEqual(self.client.post("/investigations",json=self.body).status_code,422)

    def test_invalid_evidence_returns_field_errors_without_echoing_input(self):
        secret = "sensitive content from an incident"
        self.body["evidence"][0]["source"] = secret
        response = self.client.post("/investigations", json=self.body)
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(secret, response.text)
        error = response.json()["detail"][0]
        self.assertEqual(error["loc"], ["body", "evidence", 0, "source"])
        self.assertEqual(set(error), {"loc", "msg", "type"})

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
        self.assertIn("handler_ms=", logs.output[0])
        timings = dict(part.split(";dur=") for part in response.headers["Server-Timing"].split(", "))
        self.assertEqual(set(timings), {"ranking", "storage", "handler"})
        self.assertGreaterEqual(float(timings["handler"]), float(timings["ranking"]))
        self.assertGreaterEqual(float(timings["handler"]), float(timings["storage"]))
        self.assertNotIn(self.body["evidence"][0]["content"], logs.output[0])


class APIModelTests(unittest.TestCase):
    def test_configured_model_loads_once_and_ranks_requests(self):
        from unittest.mock import patch

        body = json.loads((Path(__file__).parents[1] / "examples/incident.json").read_text())
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {
            "TRACEPILOT_DB": str(Path(directory) / "test.db"),
            "TRACEPILOT_EMBEDDING_MODEL_DIR": "encoder",
            "TRACEPILOT_RERANKER_MODEL_DIR": "ranker",
            "TRACEPILOT_OLLAMA_MODEL": "", "TRACEPILOT_LANGGRAPH": "",
        }), patch("tracepilot.models.LocalModels") as factory:
            factory.return_value.embed.side_effect = lambda texts: [[1.0, 0.0] for _ in texts]
            factory.return_value.rerank.side_effect = lambda pairs: [0.0 for _ in pairs]
            with TestClient(app) as client:
                for _ in range(2):
                    report = client.post("/investigations", json=body)
                    self.assertEqual(report.status_code, 200)
                    self.assertEqual(len(report.json()["evidence"]), 3)
                factory.return_value.embed.side_effect = ValueError("private model detail")
                response = client.post("/investigations", json=body)
                self.assertEqual(response.status_code, 500)
                self.assertEqual(response.json(), {"detail": "Investigation failed"})
            factory.assert_called_once_with("encoder", "ranker")
            self.assertEqual(factory.return_value.rerank.call_count, 2)

    def test_local_hypotheses_persist_and_inference_failure_keeps_report(self):
        from unittest.mock import patch

        body = json.loads((Path(__file__).parents[1] / "examples/incident.json").read_text())
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {
            "TRACEPILOT_DB": str(Path(directory) / "test.db"),
            "TRACEPILOT_EMBEDDING_MODEL_DIR": "",
            "TRACEPILOT_RERANKER_MODEL_DIR": "",
            "TRACEPILOT_OLLAMA_MODEL": "local-model", "TRACEPILOT_LANGGRAPH": "",
        }), patch("tracepilot.integrations.ollama.Ollama") as factory:
            factory.return_value.return_value = json.dumps({
                "hypotheses": [{"statement": "Possible database timeout", "supporting_ids": ["log-1"]}],
            })
            with TestClient(app) as client:
                response = client.post("/investigations", json=body)
                self.assertEqual(response.status_code, 200)
                report = response.json()
                self.assertEqual(report["hypotheses"][0]["supporting_ids"], ["log-1"])
                self.assertEqual(client.get("/investigations/" + report["report_id"]).json(), report)

                factory.return_value.side_effect = OSError("Ollama unreachable")
                response = client.post("/investigations", json=body)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["hypotheses"], [])
                self.assertEqual(len(response.json()["evidence"]), 3)
            factory.assert_called_once_with("local-model")

    @unittest.skipUnless(importlib.util.find_spec("langgraph"), "Install the graph extra")
    def test_api_runs_optional_graph_and_persists_cited_report(self):
        from unittest.mock import patch

        body = json.loads((Path(__file__).parents[1] / "examples/incident.json").read_text())
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {
            "TRACEPILOT_DB": str(Path(directory) / "test.db"),
            "TRACEPILOT_EMBEDDING_MODEL_DIR": "",
            "TRACEPILOT_RERANKER_MODEL_DIR": "",
            "TRACEPILOT_OLLAMA_MODEL": "local-model",
            "TRACEPILOT_LANGGRAPH": "1",
        }), patch("tracepilot.integrations.ollama.Ollama") as factory:
            factory.return_value.return_value = json.dumps({
                "hypotheses": [{"statement": "Possible timeout", "supporting_ids": ["log-1"]}],
            })
            with TestClient(app) as client:
                self.assertIsNotNone(app.state.workflow)
                response = client.post("/investigations", json=body)
                self.assertEqual(response.status_code, 200)
                report = response.json()
                self.assertEqual(report["hypotheses"][0]["supporting_ids"], ["log-1"])
                self.assertEqual(client.get("/investigations/" + report["report_id"]).json(), report)
            self.assertIsNone(app.state.workflow)
