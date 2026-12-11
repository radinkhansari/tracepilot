import io,json,unittest
from datetime import datetime,UTC,timedelta
from unittest.mock import Mock
from tracepilot.integrations.prometheus import Prometheus
class PrometheusTests(unittest.TestCase):
    def test_range(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(json.dumps({"status":"success","data":{"resultType":"matrix","result":[{"metric":{},"values":[[100,"2"],[101,"3"]]}]}}).encode())
        start=datetime.now(UTC)
        result=Prometheus(opener=opener).query_range("api","up",start,start+timedelta(minutes=2))
        self.assertIn("max=3",result[0].content)
        self.assertIn("127.0.0.1:9090/api/v1/query_range?",opener.open.call_args.args[0])
    def test_limit(self):
        start=datetime.now(UTC)
        with self.assertRaises(ValueError):
            Prometheus().query_range("api","up",start,start+timedelta(days=1),1)
