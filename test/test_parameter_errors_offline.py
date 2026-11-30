import unittest
from unittest.mock import Mock, patch

from zzshare import DataApi
from zzshare.core import ApiParameterError


class ParameterErrorTests(unittest.TestCase):
    def test_422_is_visible_to_daily_minute_and_query_callers(self):
        api = DataApi()
        response = Mock(status_code=422, text='{"detail":"日期跨度超限，请按日期分段查询。"}')
        response.json.return_value = {"detail": "日期跨度超限，请按日期分段查询。"}
        calls = (
            lambda: api.daily(ts_code="000006.SZ", start_date="20200101", end_date="20261009"),
            lambda: api.stk_mins(ts_code="000006.SZ", start_time="20200101", end_time="20261009"),
            lambda: api.query("v3/market/kline/day/000006.SZ"),
        )
        with patch.object(api, "_request_with_retry", return_value=response):
            for call in calls:
                with self.subTest(call=call), self.assertRaises(ApiParameterError) as raised:
                    call()
                self.assertIsInstance(raised.exception, ValueError)
                self.assertIn("日期跨度超限", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
