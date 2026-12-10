import unittest
from datetime import datetime, UTC
from tracepilot.integrations.github import GitHubAdapter

class GitHubAdapterTests(unittest.TestCase):
    def test_maps_and_deduplicates_commits(self):
        row = {"sha": "abc", "commit": {"message": "change pool", "committer": {"date": "2026-01-02T00:00:00Z"}}, "html_url": "https://github.com/example/repo/commit/abc"}
        urls = []
        def transport(url):
            urls.append(url)
            return [row, row]
        result = GitHubAdapter(transport).commits("example", "repo", "api", datetime(2026,1,1,tzinfo=UTC), datetime(2026,1,3,tzinfo=UTC))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].id, "github:example/repo:abc")
        self.assertIn("per_page=100", urls[0])
    def test_invalid_range(self):
        with self.assertRaises(ValueError):
            GitHubAdapter(lambda _: []).commits("a","b","api",datetime(2026,1,3,tzinfo=UTC),datetime(2026,1,1,tzinfo=UTC))
