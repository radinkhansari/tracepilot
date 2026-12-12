import unittest
from datetime import datetime,UTC
from tracepilot.collection import collect
from tracepilot.domain import Evidence,Source
class CollectionTests(unittest.TestCase):
    def test_partial_failure(self):
        e=Evidence("id",Source.LOG,"api",datetime.now(UTC),"timeout","loc")
        def failed(): raise RuntimeError("secret")
        result=collect({"success":lambda:[e,e],"failure":failed})
        self.assertEqual(result.evidence,(e,))
        self.assertEqual(result.errors,{"failure":"RuntimeError"})
    def test_conflicting_ids(self):
        n=datetime.now(UTC)
        a=Evidence("id",Source.LOG,"api",n,"a","loc")
        b=Evidence("id",Source.LOG,"api",n,"b","loc")
        result=collect({"a":lambda:[a],"b":lambda:[b]})
        self.assertEqual(result.evidence,(a,))
        self.assertEqual(result.errors,{"b":"ValueError"})
