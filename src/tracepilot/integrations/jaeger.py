"""Normalize Jaeger JSON trace exports into individual span evidence."""
from datetime import datetime,UTC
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
