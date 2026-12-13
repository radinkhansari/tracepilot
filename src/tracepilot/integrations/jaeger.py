"""Normalize Jaeger traces and query a local Jaeger server."""
from datetime import datetime, UTC, timedelta
import json
import re
from urllib.request import build_opener, ProxyHandler

from tracepilot.integrations.transport import NoRedirect
from tracepilot.domain import Evidence,Source

def trace_evidence(payload):
    result={}
    for trace in payload["data"]:
        for span in trace["spans"]:
            service=trace["processes"][span["processID"]]["serviceName"]
            trace_id=span["traceID"]
            span_id=span["spanID"]
            key=f"jaeger:{trace_id}:{span_id}"
            errors=[tag["value"] for tag in span.get("tags",[]) if tag["key"]=="error"]
            content=f'{span["operationName"]} duration_us={span["duration"]} error={any(v is True for v in errors)}'
            result[key]=Evidence(key,Source.TRACE,service,datetime.fromtimestamp(span["startTime"]/1e6,UTC),content,key)
    return tuple(result.values())


class Jaeger:
    """Read a single trace from Jaeger's loopback v3 HTTP query service."""

    def __init__(self, port=16686, timeout=10, opener=None):
        if not 1 <= port <= 65535:
            raise ValueError("Invalid port")
        self.base = f"http://127.0.0.1:{port}"
        self.timeout = timeout
        self.opener = opener or build_opener(ProxyHandler({}), NoRedirect())

    def trace(self, trace_id):
        if not re.fullmatch(r"(?:[a-fA-F0-9]{16}|[a-fA-F0-9]{32})", trace_id):
            raise ValueError("Expected a 16- or 32-character hexadecimal trace ID")
        url = f"{self.base}/api/v3/traces/{trace_id.lower()}"
        with self.opener.open(url, timeout=self.timeout) as response:
            raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ValueError("Trace response exceeds size limit")
        return otlp_evidence(json.loads(raw)["result"])


def otlp_evidence(payload):
    result = {}
    for resource_spans in payload.get("resourceSpans", []):
        attributes = resource_spans.get("resource", {}).get("attributes", [])
        service = next(
            (entry["value"].get("stringValue") for entry in attributes if entry["key"] == "service.name"),
            None,
        )
        if not service:
            continue
        for scope in resource_spans.get("scopeSpans", []):
            for span in scope.get("spans", []):
                key = f'jaeger:{span["traceId"]}:{span["spanId"]}'
                start = int(span["startTimeUnixNano"])
                end = int(span["endTimeUnixNano"])
                seconds, nanos = divmod(start, 1_000_000_000)
                observed = datetime.fromtimestamp(seconds, UTC) + timedelta(microseconds=nanos // 1000)
                error = span.get("status", {}).get("code") in (2, "STATUS_CODE_ERROR")
                content = f'{span["name"]} duration_us={(end - start) // 1000} error={error}'
                result[key] = Evidence(key, Source.TRACE, service, observed, content, key)
    return tuple(result.values())
