"""Provider-independent incident and evidence contracts."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

class Source(StrEnum):
    GITHUB = "github"
    LOG = "log"
    METRIC = "metric"
    TRACE = "trace"
    RUNBOOK = "runbook"

@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    source: Source
    service: str
    observed_at: datetime
    content: str
    locator: str

    def __post_init__(self):
        if not all(value.strip() for value in (self.id, self.service, self.content, self.locator)):
            raise ValueError("Evidence fields must not be blank")
        if self.observed_at.utcoffset() is None:
            raise ValueError("Evidence timestamps must be timezone-aware")

@dataclass(frozen=True, slots=True)
class Incident:
    id: str
    service: str
    started_at: datetime
    symptoms: str

    def __post_init__(self):
        if not all(value.strip() for value in (self.id, self.service, self.symptoms)):
            raise ValueError("Incident fields must not be blank")
        if self.started_at.utcoffset() is None:
            raise ValueError("Incident timestamps must be timezone-aware")

@dataclass(frozen=True, slots=True)
class Hypothesis:
    statement: str
    supporting_ids: tuple[str, ...]
    contradicting_ids: tuple[str, ...] = ()

    def validate(self, evidence: tuple[Evidence, ...]) -> None:
        if not self.statement.strip() or not self.supporting_ids:
            raise ValueError("Hypothesis requires a statement and supporting evidence")
        supporting, contradicting = set(self.supporting_ids), set(self.contradicting_ids)
        if supporting & contradicting:
            raise ValueError("Evidence cannot both support and contradict the same hypothesis")
        if (supporting | contradicting) - {item.id for item in evidence}:
            raise ValueError("Unknown evidence reference")
