"""Read-only Prometheus range queries against a local service."""
from urllib.request import build_opener, ProxyHandler
from urllib.parse import urlencode
from datetime import datetime
import json
from tracepilot.integrations.transport import NoRedirect
from tracepilot.telemetry import metrics

class Prometheus:
    def __init__(self, port=9090, timeout=10, opener=None):
        if not 1<=port<=65535:
            raise ValueError("Invalid port")
        self.base=f"http://127.0.0.1:{port}"
        self.timeout=timeout
        self.opener=opener or build_opener(ProxyHandler({}), NoRedirect())
    def query_range(self, service, query, start: datetime, end: datetime, step=60):
        if start.utcoffset() is None or end.utcoffset() is None or end<=start or step<1 or (end-start).total_seconds()/step>10000:
            raise ValueError("Invalid or excessive query range")
        url=self.base+"/api/v1/query_range?"+urlencode({"query":query,"start":start.timestamp(),"end":end.timestamp(),"step":step})
        with self.opener.open(url,timeout=self.timeout) as response:
            raw=response.read(4000001)
        if len(raw)>4000000:
            raise ValueError("Response exceeds limit")
        return metrics(json.loads(raw),service,query)
