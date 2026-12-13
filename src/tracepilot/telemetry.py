"""Replay normalized logs and Prometheus range-query responses."""
from collections.abc import Iterable
from datetime import datetime, UTC
from hashlib import sha256
import json
import math
from pathlib import Path
from tracepilot.domain import Evidence, Source

def _id(source, *parts):
    return source + ":" + sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:24]

def logs(rows: Iterable[dict]) -> tuple[Evidence, ...]:
    result = {}
    for row in rows:
        stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        key = _id("log", row["service"], stamp.isoformat(), row["message"])
        result[key] = Evidence(key, Source.LOG, row["service"], stamp, row["message"], key)
    return tuple(result.values())

def log_export(path) -> tuple[Evidence, ...]:
    """Read a bounded JSON Lines application log export."""
    limit = 4_000_000
    with Path(path).open("rb") as source:
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Log export exceeds size limit")
    return logs(json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip())


def metrics(payload: dict, service: str, query: str) -> tuple[Evidence, ...]:
    if payload.get("status") != "success" or payload["data"].get("resultType") != "matrix":
        raise ValueError("Expected successful Prometheus matrix")
    output = []
    for series in payload["data"]["result"]:
        samples = [(float(t), float(v)) for t, v in series["values"]]
        samples = sorted((t,v) for t,v in samples if math.isfinite(t) and math.isfinite(v))
        if not samples:
            continue
        first, last = samples[0], samples[-1]
        labels = series["metric"]
        key = _id("metric", service, query, labels, first[0], last[0], samples)
        content = f"{query} {json.dumps(labels, sort_keys=True)}: first={first[1]:g}, last={last[1]:g}, min={min(v for _,v in samples):g}, max={max(v for _,v in samples):g}, samples={len(samples)}"
        output.append(Evidence(key, Source.METRIC, service, datetime.fromtimestamp(last[0], UTC), content, key))
    return tuple(output)
