import unittest
from datetime import datetime, UTC
from tracepilot.domain import Evidence,Source
from tracepilot.hybrid import hybrid_search
class HybridTests(unittest.TestCase):
    def test_semantic_and_rerank(self):
        rows=tuple(Evidence(str(i),Source.LOG,"api",datetime.now(UTC),t,str(i)) for i,t in enumerate(["pool exhausted","timeout"]))
        embed=lambda texts:[[1,0],[1,0],[0,1]]
        self.assertIn("0",hybrid_search("timeout",rows,embed))
        self.assertEqual(hybrid_search("timeout",rows,embed,lambda pairs:[float(p[1]=="pool exhausted") for p in pairs],k=1),["0"])
    def test_invalid_vectors(self):
        row=Evidence("a",Source.LOG,"api",datetime.now(UTC),"text","a")
        with self.assertRaises(ValueError):
            hybrid_search("query",(row,),lambda texts:[[1],[1,2]])
