"""Exercise the real HTTP clients with local protocol fixtures."""
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import unittest
from urllib.parse import parse_qs, urlsplit

from tracepilot.integrations.jaeger import Jaeger
from tracepilot.integrations.ollama import Ollama
from tracepilot.integrations.prometheus import Prometheus


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, payload):
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        request = urlsplit(self.path)
        if request.path == "/api/v3/traces/" + "f" * 32:
            self.reply({"result": {"resourceSpans": [{
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]},
                "scopeSpans": [{"spans": [{
                    "traceId": "f" * 32, "spanId": "1" * 16, "name": "Database timeout",
                    "startTimeUnixNano": "1767225600000000001",
                    "endTimeUnixNano": "1767225600010000001",
                    "status": {"code": 2},
                }]}],
            }]}})
            return
        if request.path != "/api/v1/query_range":
            self.send_error(404)
            return
        params = parse_qs(request.query)
        if params.get("query") != ['up{job="api"}']:
            self.send_error(400)
            return
        stamp = float(params["end"][0])
        self.reply({"status": "success", "data": {"resultType": "matrix",
                   "result": [{"metric": {"job": "api"}, "values": [[stamp, "1"]]}]}})

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/api/generate" or payload.get("model") != "local-test":
            self.send_error(400)
            return
        self.reply({"response": json.dumps({"hypotheses": []})})


class LocalHTTPTests(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.port = server.server_port

    def test_prometheus_range_response(self):
        start = datetime(2026, 1, 1, tzinfo=UTC)
        end = start + timedelta(minutes=5)
        result = Prometheus(port=self.port).query_range("api", 'up{job="api"}', start, end)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].observed_at, end)

    def test_ollama_json_response(self):
        response = Ollama("local-test", port=self.port)("Review this incident")
        self.assertEqual(json.loads(response), {"hypotheses": []})

    def test_jaeger_reads_v3_trace_and_normalizes_span(self):
        clue, = Jaeger(port=self.port).trace("F" * 32)
        self.assertEqual(clue.id, f"jaeger:{'f' * 32}:{'1' * 16}")
        self.assertEqual(clue.service, "api")
        self.assertEqual(clue.content, "Database timeout duration_us=10000 error=True")
        self.assertEqual(clue.observed_at, datetime(2026, 1, 1, tzinfo=UTC))
        with self.assertRaisesRegex(ValueError, "hexadecimal trace ID"):
            Jaeger(port=self.port).trace("invalid")
