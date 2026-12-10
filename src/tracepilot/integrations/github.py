"""Read-only GitHub commit adapter with dependency-injected HTTP transport."""
from collections.abc import Callable
from datetime import datetime
from urllib.parse import quote, urlencode
from tracepilot.domain import Evidence, Source

Transport = Callable[[str], list[dict]]

class GitHubAdapter:
    def __init__(self, transport: Transport):
        self.transport = transport

    def commits(self, owner: str, repo: str, service: str, since: datetime,
                until: datetime, limit: int = 100) -> tuple[Evidence, ...]:
        if not all(x.strip() for x in (owner, repo, service)):
            raise ValueError("Owner, repository and service are required")
        if since.utcoffset() is None or until.utcoffset() is None or since > until:
            raise ValueError("Invalid time range")
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")
        query = urlencode({"since": since.isoformat(), "until": until.isoformat(), "per_page": limit})
        url = f"https://api.github.com/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/commits?{query}"
        records = self.transport(url)
        evidence = {}
        for record in records[:limit]:
            sha = record["sha"]
            commit = record["commit"]
            stamp = datetime.fromisoformat(commit["committer"]["date"].replace("Z", "+00:00"))
            if since <= stamp <= until:
                key = f"github:{owner}/{repo}:{sha}"
                evidence[key] = Evidence(key, Source.GITHUB, service, stamp,
                                         commit["message"], record["html_url"])
        return tuple(evidence.values())
