"""Optional integration test for a local Jaeger v2 binary and synthetic OTLP."""
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from tracepilot.integrations.jaeger import Jaeger


@unittest.skipUnless(os.getenv("TRACEPILOT_JAEGER_BINARY"), "Set TRACEPILOT_JAEGER_BINARY")
class LiveJaegerTests(unittest.TestCase):
    def test_tracepilot_reads_a_trace_stored_by_jaeger(self):
        # Reserve three distinct loopback ports before handing them to Jaeger.
        listeners = [socket.socket() for _ in range(3)]
        try:
            for listener in listeners:
                listener.bind(("127.0.0.1", 0))
            http_port, grpc_port, otlp_port = [listener.getsockname()[1] for listener in listeners]
        finally:
            for listener in listeners:
                listener.close()

        config = f"""
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
extensions:
  jaeger_storage:
    backends:
      traces:
        memory:
          max_traces: 10
  jaeger_query:
    storage:
      traces: traces
    http:
      endpoint: 127.0.0.1:{http_port}
    grpc:
      endpoint: 127.0.0.1:{grpc_port}
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:{otlp_port}
exporters:
  jaeger_storage_exporter:
    trace_storage: traces
"""
        trace_id = "f" * 32
        payload = {"resourceSpans": [{
            "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "checkout"}}]},
            "scopeSpans": [{"spans": [{
                "traceId": trace_id, "spanId": "1" * 16, "name": "Database timeout",
                "startTimeUnixNano": "1767225600000000001",
                "endTimeUnixNano": "1767225600010000001",
                "status": {"code": 2},
            }]}],
        }]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "jaeger.yml"
            path.write_text(config, encoding="utf-8")
            with (Path(directory) / "jaeger.log").open("w+") as log:
                with subprocess.Popen(
                    [os.environ["TRACEPILOT_JAEGER_BINARY"], "--config", str(path)],
                    stdout=log, stderr=subprocess.STDOUT,
                ) as server:
                    try:
                        opener = build_opener(ProxyHandler({}))
                        request = Request(
                            f"http://127.0.0.1:{otlp_port}/v1/traces",
                            data=json.dumps(payload).encode(),
                            headers={"Content-Type": "application/json"},
                        )
                        self.retry(server, lambda: self.submit(opener, request), log)
                        clues = self.retry(server, lambda: Jaeger(port=http_port).trace(trace_id), log)
                        self.assertEqual(len(clues), 1)
                        self.assertEqual(clues[0].service, "checkout")
                        self.assertEqual(clues[0].observed_at, datetime(2026, 1, 1, tzinfo=UTC))
                        self.assertEqual(clues[0].content, "Database timeout duration_us=10000 error=True")
                    finally:
                        server.terminate()
                        try:
                            server.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            server.kill()

    @staticmethod
    def submit(opener, request):
        with opener.open(request, timeout=1) as response:
            return response.read()

    def retry(self, server, action, log):
        deadline = monotonic() + 8
        last_error = None
        while monotonic() < deadline and server.poll() is None:
            try:
                return action()
            except URLError as exc:
                last_error = exc
                sleep(.05)
        log.seek(0)
        self.fail(f"Jaeger operation did not succeed: {last_error}\n{log.read()}")
