"""Collect evidence independently; expose source failures, never silently drop them."""
from dataclasses import dataclass
from tracepilot.domain import Evidence

@dataclass(frozen=True)
class Collection:
    evidence: tuple[Evidence,...]
    errors: dict[str,str]

def collect(sources):
    found={}
    errors={}
    for name,fetch in sources.items():
        try:
            batch=tuple(fetch())
            if not all(isinstance(e,Evidence) for e in batch):
                raise TypeError("Expected evidence")
            staged={}
            for e in batch:
                if (e.id in found and found[e.id]!=e) or (e.id in staged and staged[e.id]!=e):
                    raise ValueError("Conflicting evidence ID")
                staged[e.id]=e
            found.update(staged)
        except Exception as exc:
            # Avoid leaking credentials embedded in upstream error messages.
            errors[name]=type(exc).__name__
    return Collection(tuple(found.values()),errors)
