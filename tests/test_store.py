import tempfile
import unittest
from pathlib import Path
from tracepilot.store import ReportStore

class StoreTests(unittest.TestCase):
    def test_persists_across_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"reports.db"
            key = ReportStore(path).save({"status":"review_required","evidence":["a"]})
            self.assertEqual(ReportStore(path).get(key)["evidence"],["a"])
            self.assertIsNone(ReportStore(path).get("' OR 1=1 --"))
