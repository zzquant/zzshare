"""Transport contracts; mocks only, no network or database access."""
import json
import unittest
from unittest.mock import Mock, patch
import requests
import zzshare
from zzshare.core import (ApiError, ApiAuthError, ApiRateLimitError, ApiParameterError,
                          ApiHTTPError, ApiBusinessError, ApiResponseError,
                          ApiNetworkError, ApiTimeoutError)


def response(status=200, payload=None, headers=None, raw=None):
    result = requests.Response()
    result.status_code = status
    result.headers.update(headers or {})
    result._content = raw if raw is not None else json.dumps(payload if payload is not None else {"code":20000,"data":[]}).encode()
    result.close = Mock()
    return result


class TransportTests(unittest.TestCase):
    def client(self, outcomes, **options):
        session = Mock(spec=requests.Session)
        session.get.side_effect = outcomes
        return zzshare.pro_api(session=session, backoff_factor=0, **options), session

    def test_session_reused_and_external_session_not_owned(self):
        api, session = self.client([response(), response()])
        with api:
            self.assertEqual(api.query("one"), [])
            self.assertEqual(api.query("two"), [])
        self.assertEqual(session.get.call_count, 2)
        session.close.assert_not_called()
        with self.assertRaises(ApiNetworkError): api.query("three")

    def test_account_queries_send_sdk_key_and_no_query_parameters(self):
        payload = {"points": 100}
        api, session = self.client(
            [response(payload={"code": 20000, "data": payload}) for _ in range(2)],
            token="test-sdk-key",
        )
        for method, path in [
            (api.user_points, "/v3/user/points"),
            (api.sdk_entitlements, "/v3/user/sdk-entitlements"),
        ]:
            with self.subTest(path=path):
                self.assertEqual(method(), payload)
                call = session.get.call_args
                self.assertTrue(call.args[0].endswith(path))
                self.assertEqual(call.kwargs["headers"]["sdk-key"], "test-sdk-key")
                self.assertFalse(call.kwargs.get("params"))

    def test_owned_session_closed_once(self):
        with patch("zzshare.core.requests.Session") as factory:
            api = zzshare.pro_api()
            api.close(); api.close()
            factory.return_value.close.assert_called_once()

    def test_error_statuses_not_empty(self):
        for status, error in [(400,ApiParameterError),(401,ApiAuthError),(403,ApiHTTPError),(422,ApiParameterError),(429,ApiRateLimitError),(500,ApiHTTPError)]:
            with self.subTest(status=status):
                api, session = self.client([response(status,{"detail":"failure"})], max_retries=0)
                with self.assertRaises(error) as ctx: api.query("x")
                self.assertEqual(ctx.exception.status_code,status)
                self.assertIsInstance(ctx.exception,ApiError)

    def test_business_errors_with_data_still_raise(self):
        api, _ = self.client([response(payload={"code":50000,"message":"source unavailable","data":[]})])
        with self.assertRaises(ApiBusinessError) as ctx: api.query("x")
        self.assertEqual(ctx.exception.code,50000)
        self.assertIn("source unavailable",str(ctx.exception))

    def test_stock_info_surfaces_nested_provider_errors(self):
        payload = {"errcode": 1020, "errmsg": "参数出错"}
        api, session = self.client([response(payload={"code": 20000, "data": payload})])
        with self.assertRaises(ApiBusinessError) as ctx:
            api.stock_info(stock_id="600519", info_type=2)
        self.assertEqual(ctx.exception.code, 1020)
        self.assertIn("参数出错", str(ctx.exception))
        session.get.assert_called_once()

    def test_stock_info_type_one_returns_both_ths_classifications(self):
        industry = {"date": "2026-12-18", "items": [{"name": "白酒"}], "coverage": {}}
        concept = {"date": "2026-12-18", "items": [], "coverage": {}}
        api, session = self.client([
            response(payload={"code": 20000, "data": item}) for item in (industry, concept)
        ])
        self.assertEqual(api.stock_info("600519", 1), {"industry": industry, "concept": concept})
        self.assertEqual(session.get.call_count, 2)
        for request, kind in zip(session.get.call_args_list, ("industry", "concept")):
            self.assertTrue(request.args[0].endswith("/v3/market/ths/stocks/600519.SH/boards"))
            self.assertEqual(request.kwargs["params"], {"kind": kind})

    def test_stock_info_type_one_rejects_malformed_stock_id_before_request(self):
        api, session = self.client([])
        with self.assertRaises(ApiParameterError):
            api.stock_info("../stocks", 1)
        session.get.assert_not_called()

    def test_stock_info_preserves_successful_board_payload_including_list_jx(self):
        payload = {"errcode": "0", "List": [], "ListJX": [["示例板块"]]}
        api, session = self.client([response(payload={"code": 20000, "data": payload})])
        self.assertEqual(api.stock_info("600519.SH", 12), payload)
        call = session.get.call_args
        self.assertTrue(call.args[0].endswith("/v3/open/stock/info"))
        self.assertEqual(call.kwargs["params"], {"stock_id": "600519.SH", "info_type": 12})

    def test_index_list_queries_endpoint_with_optional_exchange(self):
        payload = [{"ts_code": "000001.SH", "exchange": "SSE", "start_date": "2005-01-03", "end_date": "2026-12-23", "bars": 5000}]
        api, session = self.client([response(payload={"code": 200, "data": payload})])
        self.assertEqual(api.index_list(exchange="SH"), payload)
        call = session.get.call_args
        self.assertTrue(call.args[0].endswith("/v3/market/kline/index/list"))
        self.assertEqual(call.kwargs["params"], {"exchange": "SH"})

    def test_index_daily_normalizes_dates_and_returns_dataframe(self):
        rows = [{
            "ts_code": "000001.SH", "trade_date": "2026-12-22",
            "open": 3300.0, "high": 3320.0, "low": 3290.0, "close": 3315.5,
            "prev_close": 3301.0, "volume": 100000.0, "turnover": 2000000.0, "quote_rate": 0.44,
        }]
        api, session = self.client([response(payload={"code": 200, "data": rows})])
        df = api.index_daily("000001.sh", start_date="20261201", end_date="20261223", limit=50)
        call = session.get.call_args
        self.assertTrue(call.args[0].endswith("/v3/market/kline/index/000001.SH"))
        self.assertEqual(call.kwargs["params"], {"date1": "2026-12-01", "date2": "2026-12-23", "limit": 50})
        self.assertEqual(list(df["trade_date"]), ["20261222"])
        self.assertEqual(df.iloc[0]["close"], 3315.5)

    def test_index_daily_rejects_invalid_code_before_request(self):
        api, session = self.client([])
        for bad in ("000001", "885311.TI", "../000001.SH"):
            with self.subTest(code=bad):
                with self.assertRaises(ApiParameterError):
                    api.index_daily(bad)
        session.get.assert_not_called()

    def test_ths_concept_kline_strips_ti_suffix_and_normalizes_dates(self):
        rows = [{
            "trade_date": "2026-12-22",
            "open": 1000.0, "high": 1020.0, "low": 995.0, "close": 1015.0,
            "prev_close": 1001.0, "volume": 50000.0, "turnover": 900000.0, "quote_rate": 1.4,
        }]
        api, session = self.client([response(payload={"code": 200, "data": rows})])
        df = api.ths_concept_kline("885311.TI", date1="20261201", date2="2026-12-23", limit=100)
        call = session.get.call_args
        self.assertTrue(call.args[0].endswith("/v3/market/kline/ths-concept/885311"))
        self.assertEqual(call.kwargs["params"], {"date1": "2026-12-01", "date2": "2026-12-23", "limit": 100})
        self.assertEqual(list(df["trade_date"]), ["20261222"])
        self.assertEqual(df.iloc[0]["close"], 1015.0)

    def test_ths_concept_kline_rejects_invalid_code_before_request(self):
        api, session = self.client([])
        for bad in ("88531", "000001.SH", "../885311"):
            with self.subTest(code=bad):
                with self.assertRaises(ApiParameterError):
                    api.ths_concept_kline(bad)
        session.get.assert_not_called()

    def test_invalid_json_and_envelope(self):
        for res in [response(raw=b"<html>error</html>"),response(payload={"foo":[]}),response(payload={"code":200})]:
            api, _ = self.client([res])
            with self.assertRaises(ApiResponseError): api.query("x")

    def test_successful_empty_data_preserved(self):
        for value in [[],{},None]:
            api, _ = self.client([response(payload={"code":200,"data":value})])
            self.assertEqual(api.query("x"),value)

    def test_no_retry_permanent_statuses(self):
        for status in [400,401,403,404,422]:
            api, session = self.client([response(status)])
            with self.assertRaises(ApiError): api.query("x")
            self.assertEqual(session.get.call_count,1)

    @patch("zzshare.core.time.sleep")
    def test_transient_statuses_retry_and_close(self, sleep):
        for status in [429,500,502,503,504]:
            failed=response(status)
            api, session=self.client([failed,response()])
            self.assertEqual(api.query("x"),[])
            self.assertEqual(session.get.call_count,2)
            failed.close.assert_called_once()

    @patch("zzshare.core.time.sleep")
    def test_network_and_timeout_retry_exhaustion(self, sleep):
        for original, expected in [(requests.Timeout("timeout"),ApiTimeoutError),(requests.ConnectionError("offline"),ApiNetworkError)]:
            api, session=self.client([original,original],max_retries=1)
            with self.assertRaises(expected) as ctx:api.query("x")
            self.assertIs(ctx.exception.__cause__,original)
            self.assertEqual(session.get.call_count,2)

    def test_tls_and_invalid_url_not_retried(self):
        for exc in [requests.exceptions.SSLError("cert"),requests.exceptions.InvalidURL("bad URL")]:
            api, session=self.client([exc])
            with self.assertRaises(ApiNetworkError):api.query("x")
            self.assertEqual(session.get.call_count,1)

    @patch("zzshare.core.time.sleep")
    def test_retry_after_seconds_and_http_date(self, sleep):
        for header in ["5","Thu, 01 Jan 1970 00:01:45 GMT"]:
            api,_=self.client([response(429,headers={"Retry-After":header}),response()])
            with patch("zzshare.core.time.time",return_value=100):api.query("x")
            sleep.assert_called_with(5)

    @patch("zzshare.core.time.sleep")
    def test_long_retry_after_is_not_shortened(self,sleep):
        api,session=self.client([response(429,headers={"Retry-After":"120"})],max_backoff=30)
        with self.assertRaises(ApiRateLimitError):api.query("x")
        sleep.assert_not_called(); self.assertEqual(session.get.call_count,1)

    @patch("zzshare.core.time.sleep")
    def test_backoff_configuration(self,sleep):
        session=Mock(spec=requests.Session)
        session.get.side_effect=[response(503),response(503),response()]
        api=zzshare.pro_api(session=session,backoff_factor=2,max_backoff=3)
        api.query("x")
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[2,3])

    def test_tuple_timeouts_forwarded(self):
        api,session=self.client([response()],timeout=(3,20))
        api.query("x");self.assertEqual(session.get.call_args.kwargs["timeout"],(3,20))

    def test_budget_caps_attempt_timeout(self):
        api,session=self.client([response()],timeout=(10,20),total_timeout=5)
        with patch("zzshare.core.time.monotonic",return_value=100):api.query("x")
        self.assertEqual(session.get.call_args.kwargs["timeout"],(5,5))

    @patch("zzshare.core.time.sleep")
    def test_budget_prevents_long_wait(self,sleep):
        api,session=self.client([response(429,headers={"Retry-After":"8"})],total_timeout=5)
        with patch("zzshare.core.time.monotonic",return_value=100):
            with self.assertRaises(ApiTimeoutError):api.query("x")
        sleep.assert_not_called();self.assertEqual(session.get.call_count,1)

    def test_budget_detects_late_response(self):
        res=response();api,_=self.client([res],total_timeout=5)
        with patch("zzshare.core.time.monotonic",side_effect=[0,0,0,6,6]):
            with self.assertRaises(ApiTimeoutError):api.query("x")
        res.close.assert_called_once()

    def test_invalid_configuration(self):
        for options in [{"timeout":0},{"timeout":(1,)},{"timeout":float("nan")},{"timeout":(1,-1)},{"max_retries":-1},{"max_retries":True},{"total_timeout":0},{"backoff_factor":-1},{"retry_statuses":[401]}]:
            with self.subTest(options=options),self.assertRaises(ValueError):zzshare.pro_api(**options)

    def test_all_wrappers_propagate_failures(self):
        for method,kwargs in [("daily",{"ts_code":"000001.SZ"}),("stk_mins",{"ts_code":"000001.SZ"}),("rt_k",{"ts_code":"000001.SZ"}),("ths_boards",{}),("stock_basic",{})]:
            for res,error in [(response(503),ApiHTTPError),(response(401),ApiAuthError),(response(payload={"code":50000,"data":[]}),ApiBusinessError),(response(raw=b"oops"),ApiResponseError)]:
                with self.subTest(method=method,error=error):
                    api,_=self.client([res],max_retries=0)
                    with self.assertRaises(error):getattr(api,method)(**kwargs)

    def test_wrappers_propagate_exhausted_network_errors(self):
        for method,kwargs in [("daily",{"ts_code":"000001.SZ"}),("stk_mins",{"ts_code":"000001.SZ"}),("rt_k",{"ts_code":"000001.SZ"}),("ths_boards",{})]:
            api,_=self.client([requests.Timeout("offline")],max_retries=0)
            with self.assertRaises(ApiTimeoutError):getattr(api,method)(**kwargs)

    def test_daily_minute_and_realtime_successful_empty_frames(self):
        for method in ["daily","stk_mins","rt_k"]:
            api,_=self.client([response(payload={"code":200,"data":[]})])
            self.assertTrue(getattr(api,method)(ts_code="000001.SZ").empty)

    def test_partial_stock_basic_results_not_returned_on_failure(self):
        api,_=self.client([response(payload={"code":200,"data":{"list":[]}}),response(503)],max_retries=0)
        with self.assertRaises(ApiHTTPError):api.stock_basic()


if __name__ == "__main__":unittest.main()
