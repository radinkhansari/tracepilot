import unittest
import tempfile
from unittest.mock import Mock, patch
from tracepilot.models import LocalModels
class ModelTests(unittest.TestCase):
    def test_missing_model(self):
        with self.assertRaises(ValueError):
            LocalModels("/nonexistent/model")
    def test_local_only_loading(self):
        with tempfile.TemporaryDirectory() as path:
            fake=Mock()
            with patch.dict("sys.modules",{"sentence_transformers":fake}):
                model=LocalModels(path,path)
                self.assertTrue(fake.SentenceTransformer.call_args.kwargs["local_files_only"])
                self.assertFalse(fake.CrossEncoder.call_args.kwargs["trust_remote_code"])
                model.encoder.encode.return_value.tolist.return_value=[[1.0]]
                self.assertEqual(model.embed(["x"]),[[1.0]])
