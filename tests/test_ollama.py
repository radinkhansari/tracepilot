import io,json,unittest
from unittest.mock import Mock
from tracepilot.integrations.ollama import Ollama
class OllamaTests(unittest.TestCase):
    def test_loopback_json(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(b'{"response":"{}"}')
        self.assertEqual(Ollama("local-model",opener=opener)("test"),"{}")
        req=opener.open.call_args.args[0]
        self.assertEqual(req.full_url,"http://127.0.0.1:11434/api/generate")
        self.assertFalse(json.loads(req.data)["stream"])
