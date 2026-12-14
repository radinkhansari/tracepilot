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
        body = json.loads(req.data)
        self.assertFalse(body["stream"])
        hypotheses = body["format"]["properties"]["hypotheses"]
        self.assertEqual(hypotheses["maxItems"], 3)
        self.assertIn("supporting_ids", hypotheses["items"]["required"])

    def test_cloud_models_are_rejected_before_network_use(self):
        opener = Mock()
        for model in ("gemma4:cloud", "gemma4:latest-cloud", "gemma4:CLOUD "):
            with self.subTest(model=model), self.assertRaisesRegex(ValueError, "installed local"):
                Ollama(model, opener=opener)
        opener.open.assert_not_called()

    def test_local_transports_disable_environment_proxies(self):
        from unittest.mock import patch
        from tracepilot.integrations.prometheus import Prometheus
        for module, constructor in (
            ("ollama", lambda: Ollama("local-model")),
            ("prometheus", Prometheus),
        ):
            with patch(f"tracepilot.integrations.{module}.build_opener") as factory:
                constructor()
                self.assertEqual(factory.call_args.args[0].proxies, {})
