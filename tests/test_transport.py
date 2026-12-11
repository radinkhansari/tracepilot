import io
import unittest
from unittest.mock import Mock
from tracepilot.integrations.transport import GitHubTransport
class TransportTests(unittest.TestCase):
    def test_headers_and_payload(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(b'[{"sha":"abc"}]')
        data=GitHubTransport("test",opener=opener)("https://api.github.com/repos/a/b/commits")
        self.assertEqual(data[0]["sha"],"abc")
        self.assertEqual(opener.open.call_args.args[0].get_header("Authorization"),"Bearer test")
    def test_rejects_other_host(self):
        with self.assertRaises(ValueError):
            GitHubTransport()("https://example.org")
    def test_size_limit(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(b'123456')
        with self.assertRaises(ValueError):
            GitHubTransport(max_bytes=3,opener=opener)("https://api.github.com/repos/a/b/commits")
