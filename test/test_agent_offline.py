"""Agent contracts/protocol checks without network or database access."""
import asyncio
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

import pandas as pd
import requests

from zzshare.agent import contracts,schema,validate_params,success_result,error_result,run_tool
from zzshare.cli import main
from zzshare.core import ApiParameterError,ApiHTTPError,ApiRateLimitError,ApiNetworkError
from zzshare.client import DataApi


class AgentTests(unittest.TestCase):
    def api(self,value=None,exc=None):
        api=Mock()
        api.token="private-secret"
        api.max_retries=0
        api.total_timeout=30
        api.request_stats={}
        api.ths_boards.return_value=value
        if exc:api.ths_boards.side_effect=exc
        return api

    def test_all_sdk_shortcuts_and_static_methods_have_contracts(self):
        self.assertTrue(set(DataApi.SHORTCUTS)<=set(contracts()))
        for name,spec in contracts().items():
            self.assertTrue(spec["read_only"])
            self.assertFalse(schema(name)["additionalProperties"])
            self.assertEqual(set(schema(name)["properties"]),set(spec["parameters"]))

    def test_typed_bool_enum_and_required(self):
        props=schema("ths_board_members")
        self.assertEqual(props["properties"]["history"]["type"],"boolean")
        self.assertEqual(props["required"],["kind","code"])
        self.assertEqual(props["properties"]["kind"]["enum"],["industry","concept"])
        self.assertEqual(validate_params("market_plate_stocks",{"plate_code":"801660","date1":"20260817"})["is_real"],0)

    def test_invalid_parameters_rejected(self):
        for name,params in [("ths_board_members",{"kind":"concept"}),("ths_boards",{"history":"false"}),("ths_boards",{"level":4}),("ths_boards",{"kind":"bad"}),("ths_boards",{"date":"2026-02-30"}),("ths_boards",{"date":"20261201"}),("ths_board_members",{"kind":"concept","code":"885284","history":"false"}),("topic_anchor_ranking",{"days":11}),("daily",{}),("daily",{"ts_code":"000001.SZ","limit":True})]:
            with self.subTest(name=name,params=params),self.assertRaises(ApiParameterError):validate_params(name,params)

    def test_quarter_and_datetime_semantics(self):
        self.assertEqual(validate_params("finance_income",{"date_value":"2024q4"})["date_value"],"2024q4")
        with self.assertRaises(ApiParameterError):validate_params("finance_valuation",{"date_value":"2024q4"})

    def test_empty_is_success_but_not_proof_of_completeness(self):
        result=success_result("ths_boards",{},[])
        self.assertTrue(result["ok"]);self.assertTrue(result["metadata"]["empty_result"])
        self.assertEqual(result["metadata"]["source_completeness"],"unknown")
        self.assertTrue(result["metadata"]["warnings"])

    def test_output_rows_chars_and_nested_truncation(self):
        value={"items":[{"x":i} for i in range(1000)],"coverage":{"start_date":"2026-01-01"}}
        result=success_result("ths_boards",{},value,max_rows=3)
        self.assertEqual(len(result["data"]["items"]),3)
        self.assertTrue(result["metadata"]["output_truncated"])
        self.assertEqual(result["metadata"]["coverage"],value["coverage"])
        result=success_result("daily",{"fields":"x"*4096},[{"x":"a"*5000}],max_chars=2000)
        self.assertLessEqual(len(json.dumps(result,ensure_ascii=False)),2000)
        self.assertTrue(result["metadata"]["output_truncated"])
        self.assertIsNone(result["data"])

    def test_dataframe_null_is_valid_json(self):
        result=success_result("daily",{},pd.DataFrame([{"close":float("nan")}]))
        self.assertIsNone(result["data"][0]["close"])
        json.dumps(result,allow_nan=False)

    def test_structured_errors_and_redaction(self):
        result=error_result(ApiRateLimitError("private-secret forbidden",429),{"retry_after":"30","attempts":1},"private-secret")
        self.assertFalse(result["ok"]);self.assertTrue(result["error"]["retryable"])
        self.assertEqual(result["error"]["retry_after"],"30")
        self.assertNotIn("private-secret",json.dumps(result))
        self.assertFalse(error_result(ApiParameterError("bad"))["error"]["retryable"])
        exc=ApiNetworkError("TLS verification failed");exc.__cause__=requests.exceptions.SSLError("cert")
        self.assertFalse(error_result(exc)["error"]["retryable"])
        self.assertEqual(error_result(RuntimeError("secret"))["error"]["error_type"],"InternalError")
        self.assertNotIn("secret",json.dumps(error_result(RuntimeError("secret"))))

    def test_full_export_and_refuse_overwrite_before_request(self):
        api=self.api([{"x":i} for i in range(20)])
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"result.json"
            result=run_tool("ths_boards",{},api,max_rows=2,output=target)
            self.assertTrue(result["ok"]);self.assertEqual(len(json.loads(target.read_text())),20)
            api.ths_boards.reset_mock()
            result=run_tool("ths_boards",{},api,output=target)
            self.assertFalse(result["ok"]);api.ths_boards.assert_not_called()

    def test_owned_agent_client_has_no_automatic_retries_and_closes(self):
        api=self.api([])
        with patch("zzshare.agent.DataApi",return_value=api) as factory:
            result=run_tool("ths_boards",{})
        self.assertTrue(result["ok"])
        self.assertEqual(factory.call_args.kwargs["max_retries"],0)
        api.close.assert_called_once()

    def test_cli_schema_and_errors_are_machine_readable_without_network(self):
        for args,expected in [(["--agent","schema","ths_boards"],0),(["--agent","ths_boards","--level","abc"],2),(["--agent","ths_boards","--kind","bad"],2),(["--agent","schema","unknown"],2)]:
            with self.subTest(args=args),patch("zzshare.cli.DataApi") as factory,contextlib.redirect_stdout(io.StringIO()) as stream:
                self.assertEqual(main(args),expected);json.loads(stream.getvalue());factory.assert_not_called()

    def test_cli_boolean_false_is_boolean(self):
        api=self.api();api.ths_board_members.return_value=[]
        api.__enter__=Mock(return_value=api);api.__exit__=Mock(return_value=False)
        with patch("zzshare.cli.DataApi",return_value=api),contextlib.redirect_stdout(io.StringIO()) as stream:
            code=main(["--agent","ths_board_members","--kind","concept","--code","885284","--history","false"])
        self.assertEqual(code,0);self.assertFalse(api.ths_board_members.call_args.kwargs["history"])
        self.assertTrue(json.loads(stream.getvalue())["ok"])

    def test_cli_daily_routes_single_stock_and_market_queries(self):
        base_args = ["--agent", "daily", "--trade_date", "20261203"]
        cases = [
            (["--ts_code", "600519.SH"], 0, "/v3/market/kline/day/600519.SH"),
            ([], 0, "/v3/market/kline/day"),
            (["--code", "600519.SH"], 2, None),
            (["--date1", "20261201"], 2, None),
            (["--date2", "20261203"], 2, None),
        ]
        for args, expected_status, path in cases:
            with self.subTest(args=args), contextlib.redirect_stdout(io.StringIO()) as stream:
                with patch.object(DataApi, "_request_with_retry") as request:
                    with patch.object(DataApi, "_decode_response", return_value=[]):
                        status = main(base_args + args)
                result = json.loads(stream.getvalue())
                self.assertEqual(status, expected_status, result)
                if path is None:
                    request.assert_not_called()
                    self.assertEqual(result["error"]["error_type"], "ApiParameterError")
                else:
                    request.assert_called_once()
                    self.assertTrue(request.call_args.args[0].endswith(path))
                    self.assertTrue(result["ok"])


class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_tools_list_has_concrete_parameters_and_readonly_annotations(self):
        from zzshare.mcp import mcp
        tools=await mcp.list_tools();tool=next(t for t in tools if t.name=="quant_api_ths_board_members")
        self.assertNotIn("kwargs",tool.inputSchema["properties"])
        self.assertEqual(tool.inputSchema["required"],["kind","code"])
        self.assertEqual(tool.inputSchema["properties"]["history"]["type"],"boolean")
        self.assertTrue(tool.annotations.readOnlyHint);self.assertFalse(tool.annotations.destructiveHint)

    async def test_mcp_failure_is_error_with_structured_content(self):
        from zzshare.mcp import mcp
        api=AgentTests().api(exc=ApiHTTPError("unavailable",503))
        with patch("zzshare.agent.DataApi",return_value=api):
            result=await mcp.call_tool("quant_api_ths_boards",{})
        self.assertTrue(result.isError);self.assertFalse(result.structuredContent["ok"])
        self.assertTrue(result.structuredContent["error"]["retryable"])

    async def test_mcp_parameter_failures_are_structured_before_io(self):
        from zzshare.mcp import mcp
        for name,args in [("quant_api_ths_boards",{"typo":1}),("quant_api_ths_boards",{"level":"2"}),("quant_api_ths_board_members",{"code":"885284"}),("quant_api_ths_boards",{"output_max_rows":True})]:
            with patch("zzshare.agent.DataApi") as factory:
                result=await mcp.call_tool(name,args)
            self.assertTrue(result.isError);factory.assert_not_called()
            self.assertEqual(result.structuredContent["error"]["error_type"],"ApiParameterError")

    async def test_mcp_success_preserves_data_and_marks_partial(self):
        from zzshare.mcp import mcp
        api=AgentTests().api([{"code":str(i)} for i in range(10)])
        with patch("zzshare.agent.DataApi",return_value=api):
            result=await mcp.call_tool("quant_api_ths_boards",{"output_max_rows":2})
        self.assertFalse(result.isError);self.assertEqual(len(result.structuredContent["data"]),2)
        self.assertTrue(result.structuredContent["metadata"]["output_truncated"])

    async def test_daily_tools_advertise_and_accept_sdk_parameters(self):
        from zzshare.mcp import mcp

        tools = {tool.name: tool for tool in await mcp.list_tools()}
        args = {"ts_code": "600519.SH", "trade_date": "20261203"}
        for name in ("quant_api_daily", "get_daily_market_data"):
            with self.subTest(name=name):
                input_schema = tools[name].inputSchema
                self.assertFalse(input_schema.get("required"))
                properties = {"ts_code", "trade_date", "start_date", "end_date", "offset",
                              "limit", "fields", "adj", "candle_mode"}
                self.assertEqual(set(schema("daily")["properties"]), properties)
                self.assertEqual(set(input_schema["properties"]),
                                 properties | {"output_max_rows", "output_max_chars"})
                api = AgentTests().api()
                api.daily.return_value = [{"ts_code": args["ts_code"]}]
                with patch("zzshare.agent.DataApi", return_value=api):
                    result = await mcp.call_tool(name, args)
                self.assertFalse(result.isError)
                api.daily.assert_called_once_with(**args, adj="")


if __name__=="__main__":unittest.main()
