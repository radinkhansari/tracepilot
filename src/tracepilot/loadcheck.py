"""Measure concurrent report round trips against a dedicated local server."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
from pathlib import Path
from time import perf_counter
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

from tracepilot.integrations.transport import NoRedirect


def measure(payload, *, port=8000, requests=50, workers=4):
    if not (1 <= port <= 65535 and 1 <= workers <= 32 and workers <= requests <= 1000):
        raise ValueError("Use a valid port and 1–32 workers with workers <= requests <= 1000")
    origin = f"http://127.0.0.1:{port}"
    body = json.dumps(payload).encode()

    def round_trip(_):
        opener = build_opener(ProxyHandler({}), NoRedirect())
        start = perf_counter()
        request = Request(f"{origin}/investigations", data=body,
                          headers={"Content-Type": "application/json"})
        with opener.open(request, timeout=30) as response:
            submitted = json.load(response)
        report_id = submitted["report_id"]
        with opener.open(f"{origin}/investigations/{quote(report_id, safe='')}", timeout=30) as response:
            saved = json.load(response)
        if saved != submitted:
            raise ValueError("Persisted report differs from submitted result")
        return report_id, (perf_counter() - start) * 1000

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        completed = list(pool.map(round_trip, range(requests)))
    elapsed = perf_counter() - start
    ids, timings = zip(*completed)
    if len(set(ids)) != requests:
        raise ValueError("Concurrent submissions returned duplicate report IDs")
    ordered = sorted(timings)
    return {
        "round_trips": requests,
        "workers": workers,
        "round_trips_per_second": requests / elapsed,
        "p50_ms": ordered[ceil(.50 * requests) - 1],
        "p95_ms": ordered[ceil(.95 * requests) - 1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--requests", type=int, default=50)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    payload = json.loads(args.case.read_bytes())
    print(json.dumps(measure(payload, port=args.port, requests=args.requests, workers=args.workers), indent=2))


if __name__ == "__main__":
    main()
