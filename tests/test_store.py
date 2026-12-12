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

    def test_concurrent_writes_round_trip(self):
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as tmp:
            store = ReportStore(Path(tmp) / "reports.db")
            with ThreadPoolExecutor(max_workers=8) as pool:
                keys = list(pool.map(lambda i: store.save({"value": i}), range(64)))
                reports = list(pool.map(store.get, keys))
            self.assertEqual(len(set(keys)), 64)
            self.assertEqual([report["value"] for report in reports], list(range(64)))
