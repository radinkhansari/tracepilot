"""Bounded GitHub HTTPS transport; credentials never follow redirects."""
import json
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class GitHubTransport:
    def __init__(self, token=None, timeout=10, max_bytes=4_000_000, opener=None):
        self.token=token
        self.timeout=timeout
        self.max_bytes=max_bytes
        self.opener=opener or build_opener(NoRedirect())

    def __call__(self, url):
        parsed=urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "api.github.com":
            raise ValueError("Only GitHub API HTTPS requests are supported")
        headers={"Accept":"application/vnd.github+json","User-Agent":"TracePilot"}
        if self.token:
            headers["Authorization"]="Bearer "+self.token
        with self.opener.open(Request(url,headers=headers),timeout=self.timeout) as response:
            raw=response.read(self.max_bytes+1)
        if len(raw)>self.max_bytes:
            raise ValueError("GitHub response exceeds size limit")
        data=json.loads(raw)
        if not isinstance(data,list):
            raise ValueError("Expected GitHub list response")
        return data
