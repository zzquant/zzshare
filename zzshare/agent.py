"""Shared, offline-inspectable contracts and bounded results for CLI/MCP agents."""
import ast
import inspect
import json
import re
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from zzshare.client import DataApi
from zzshare.core import (ApiError, ApiAuthError, ApiRateLimitError, ApiParameterError,
                         ApiHTTPError, ApiBusinessError, ApiResponseError,
                         ApiNetworkError, ApiTimeoutError)

INTEGER_NAMES = {"limit", "offset", "page", "pageSize", "page_size", "per_page", "count", "days", "n_days", "n_type", "prev_days", "plate_type", "level", "model", "top_n", "group", "tid", "post_id", "trader_id", "type", "info_type", "is_real", "with_pct", "brief", "st", "index", "window_days", "display_days", "candle_mode"}
DATE_NAMES = {"date", "date1", "date2", "date_value", "before", "trade_date", "start_date", "end_date", "day_start", "day_end", "end_date"}
MISSING = object()


def annotation_type(node):
    if isinstance(node, ast.Index):
        return annotation_type(node.value)
    if isinstance(node, ast.Name):
        return {"int":"integer", "float":"number", "bool":"boolean"}.get(node.id,"string")
    if isinstance(node, ast.Subscript):
        return annotation_type(node.slice)
    return "string"


@lru_cache(maxsize=1)
def contracts():
    tree = ast.parse(Path(__file__).with_name("client.pyi").read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "DataApi")
    stubs = {n.name:n for n in cls.body if isinstance(n, ast.FunctionDef)}
    output = {}
    names = set(DataApi.SHORTCUTS) | {"daily", "stk_mins", "stock_basic", "rt_k", "plates_rank_days"}
    for name in sorted(names):
        entry = DataApi.SHORTCUTS.get(name)
        description = entry[3] if entry and len(entry)>3 else name
        stub = stubs.get(name)
        params = {}
        if stub:
            args=stub.args.args[1:]
            defaults=[MISSING]*(len(args)-len(stub.args.defaults))+list(stub.args.defaults)
            for arg,default in zip(args,defaults):
                info={"type":annotation_type(arg.annotation),"required":default is MISSING}
                if default is not MISSING:
                    try: value=ast.literal_eval(default)
                    except (ValueError,TypeError): value=None
                    info["default"]=None if value is Ellipsis else value
                params[arg.arg]=info
        if entry:
            defaults=entry[1] if isinstance(entry[1],dict) else {}
            for key in entry[1]:
                params.setdefault(key,{"type":"integer" if key in INTEGER_NAMES else "string","required":False,"default":None})
            for key,value in defaults.items():
                params[key].update(required=value is None,default=value)
            for key in re.findall(r"{(\w+)}",entry[0]):
                if params[key].get("default") is None:
                    params[key]["required"]=True;params[key].pop("default",None)
        # Explicit implementations are the source of truth for their defaults.
        method=getattr(DataApi,name,None)
        if method:
            for key,value in inspect.signature(method).parameters.items():
                if key in params:
                    params[key]["required"]=value.default is inspect.Parameter.empty
                    if value.default is not inspect.Parameter.empty:params[key]["default"]=value.default
        if name=="daily":
            # The explicit daily method builds its own URL and uses the SDK parameter names.
            for key in ("code", "date1", "date2"):
                params.pop(key, None)
            params.update(adj={"type":"string","required":False,"default":"","enum":["","qfq","hfq"]},candle_mode={"type":"integer","required":False,"default":None,"enum":[0,1,2]})
        if name=="market_plate_stocks":
            params["is_real"].update(default=0)
            params["plate_type"].update(enum=[14,15,17,18])
        if name=="stk_mins":params["ts_code"]["required"]=True
        for key,info in params.items():
            if key in {"history","as_df"}:info["type"]="boolean"
            if key in {"is_real","with_pct","brief","st"}:info["enum"]=[0,1]
            if key=="freq":info["enum"]=["1min","5min","15min","30min","60min"]
            if key=="kind":info["enum"]=["industry","concept"]
            if key=="level":info.update(minimum=1,maximum=3)
            if key in {"limit","count","page","pageSize","page_size","per_page","top_n","days","n_days","window_days","display_days"}:info["minimum"]=1
            if key=="offset":info["minimum"]=0
            if key in DATE_NAMES:
                info["date_format"]="YYYY-MM-DD" if name.startswith("ths_") and name in {"ths_boards","ths_board_members","ths_stock_boards"} or key=="before" else "YYYYMMDD or YYYY-MM-DD"
                if key=="date_value":info["date_format"]="YYYYMMDD, YYYY-MM-DD or YYYYqN (finance indicator/statements)"
            if key in {"start_time","end_time","trade_time"}:info["description"]="Time/date format follows the endpoint; minute examples: YYYYMMDD HH:MM:SS."
            if key=="is_real":info["description"]="0: historical result only; 1: also fetch CURRENT realtime quotes, even for a historical date."
        if name=="topic_anchor_ranking":params["days"].update(default=5,minimum=1,maximum=10)
        if name in {"daily","stk_mins"}:
            key="limit" if name=="daily" else "count"
            params[key].setdefault("default",1000 if name=="daily" else 10)
        output[name]={"name":name,"description":description,"parameters":params,"read_only":True,
                      "completeness":"unknown unless explicitly reported by the source"}
    return output


def schema(name):
    spec=contracts()[name];props={};required=[]
    for key,p in spec["parameters"].items():
        prop={k:v for k,v in p.items() if k not in {"required","date_format"}}
        if not p["required"] and p.get("default") is None:
            prop["type"]=[prop["type"],"null"]
            if "enum" in prop:prop["enum"]=list(prop["enum"])+[None]
        if p.get("date_format"):prop["description"]=p["date_format"]
        props[key]=prop
        if p["required"]:required.append(key)
    return {"type":"object","properties":props,"required":required,"additionalProperties":False}


def validate_params(name, supplied):
    if name not in contracts():raise ApiParameterError("Unknown tool: "+name)
    params=contracts()[name]["parameters"];result={}
    unknown=set(supplied)-set(params)
    if unknown:raise ApiParameterError("Unknown parameters: "+", ".join(sorted(unknown)))
    for key,p in params.items():
        value=supplied.get(key,p.get("default"))
        if value is None:
            if p["required"]:raise ApiParameterError("Missing required parameter: "+key)
            continue
        kind=p["type"]
        if kind=="integer" and (isinstance(value,bool) or not isinstance(value,int)):raise ApiParameterError(key+" must be integer")
        if kind=="number" and (isinstance(value,bool) or not isinstance(value,(float,int))):raise ApiParameterError(key+" must be number")
        if kind=="boolean" and not isinstance(value,bool):raise ApiParameterError(key+" must be boolean")
        if kind=="string" and (not isinstance(value,str) or len(value)>4096):raise ApiParameterError(key+" must be a string of at most 4096 characters")
        if p.get("required") and value=="":raise ApiParameterError("Empty required parameter: "+key)
        if "enum" in p and value not in p["enum"]:raise ApiParameterError("Invalid "+key+"; allowed: "+str(p["enum"]))
        if "minimum" in p and value<p["minimum"] or "maximum" in p and value>p["maximum"]:raise ApiParameterError("Out of range: "+key)
        if key in DATE_NAMES and value:
            quarterly=key=="date_value" and name in {"finance_indicator","finance_income","finance_balance","finance_cash_flow"} and re.fullmatch(r"\d{4}[qQ][1-4]",value)
            if not quarterly:
                fmt="%Y-%m-%d" if "-" in value else "%Y%m%d"
                if name in {"ths_boards","ths_board_members","ths_stock_boards"} and key=="date" or key=="before":fmt="%Y-%m-%d"
                try:
                    parsed=datetime.strptime(value,fmt)
                    if parsed.strftime(fmt)!=value:raise ValueError()
                except ValueError:raise ApiParameterError("Invalid date format/value: "+key)
        result[key]=value
    if name=="daily" and not result.get("ts_code") and not result.get("trade_date"):
        raise ApiParameterError("daily requires ts_code or trade_date")
    return result


def json_value(value):
    if isinstance(value,pd.DataFrame):return json.loads(value.to_json(orient="records",date_format="iso"))
    if isinstance(value,pd.Series):return json.loads(value.to_json(date_format="iso"))
    return json.loads(json.dumps(value,default=str,ensure_ascii=False,allow_nan=False))


def error_result(exc, stats=None, token=None):
    name="ApiParameterError" if isinstance(exc,(ValueError,TypeError)) and not isinstance(exc,ApiError) else type(exc).__name__
    retryable=isinstance(exc,(ApiTimeoutError,ApiRateLimitError)) or isinstance(exc,ApiNetworkError) and isinstance(exc.__cause__,(requests.Timeout,requests.ConnectionError)) and not isinstance(exc.__cause__,requests.exceptions.SSLError) or isinstance(exc,ApiHTTPError) and exc.status_code in (500,502,503,504)
    if not isinstance(exc,(ApiError,ValueError,TypeError)):
        name="InternalError";message="Tool execution failed; inspect local logs."
    else:message=str(exc)
    if token and token!="anonymous":message=message.replace(token,"[REDACTED]")
    message=message[:500]
    return {"ok":False,"data":None,"metadata":{"request":dict(stats or {})},"error":{"error_type":name,"message":message,"retryable":retryable,"retry_after":(stats or {}).get("retry_after"),"status_code":getattr(exc,"status_code",None),"code":getattr(exc,"code",None)}}


def success_result(name, params, value, stats=None, max_rows=200, max_chars=20000):
    if isinstance(max_rows,bool) or not isinstance(max_rows,int) or isinstance(max_chars,bool) or not isinstance(max_chars,int) or not 1<=max_rows<=1000 or not 2000<=max_chars<=100000:raise ApiParameterError("Output limits: rows 1..1000, chars 2000..100000")
    data=json_value(value);budget=[max_rows];truncated=[False]
    def bound(obj):
        if isinstance(obj,list):
            take=min(len(obj),budget[0]);budget[0]-=take
            if take<len(obj):truncated[0]=True
            return [bound(v) for v in obj[:take]]
        if isinstance(obj,dict):return {k:bound(v) for k,v in obj.items()}
        return obj
    bounded=bound(data)
    query={k:(v[:200]+"...[truncated]" if isinstance(v,str) and len(v)>200 else v) for k,v in params.items()}
    meta={"tool":name,"query":query,"fetched_at":datetime.now(timezone.utc).isoformat(),"effective_date":data.get("date") if isinstance(data,dict) else None,"returned_row_count":len(data) if isinstance(data,list) else len(data.get("items",data.get("list",[]))) if isinstance(data,dict) and isinstance(data.get("items",data.get("list",[])),list) else None,"request":dict(stats or {}),"output_truncated":truncated[0],
          "source_completeness":"unknown","empty_result":data is None or data==[] or data=={},
          "coverage":data.get("coverage") if isinstance(data,dict) else None,
          "units":"Not asserted by agent wrapper; consult endpoint units. SDK vol/amount names alone do not establish units.",
          "warnings":[]}
    if name=="daily":meta["adjustment"]={"adj":params.get("adj",""),"candle_mode":params.get("candle_mode",{"qfq":1,"hfq":2}.get(params.get("adj"),0))}
    if name=="stk_mins":meta["units"]={"amount":"CNY (yuan)","vol":"source native; not independently verified","price":"CNY (yuan)"}
    if name=="ths_boards_coverage":meta["coverage"]={k:v for k,v in data.items() if not isinstance(v,(dict,list))} if isinstance(data,dict) else None
    if name=="market_plate_stocks" and params.get("is_real")==1:meta["warnings"].append("Historical rank may contain CURRENT realtime quote fields; do not treat them as historical quotes.")
    if meta["empty_result"]:meta["warnings"].append("No returned records does not prove no trading/event or complete source coverage.")
    result={"ok":True,"data":bounded,"metadata":meta,"error":None}
    if len(json.dumps(result,ensure_ascii=False))>max_chars:
        result["data"]=None;meta["coverage"]=None;meta["output_truncated"]=True
        meta["warnings"].append("Output omitted to meet character budget. Reduce fields/date range/limit or use CLI --output.")
    if meta["output_truncated"]:meta["warnings"].append("Output is partial; do not compute full-period statistics from it.")
    if len(json.dumps(result,ensure_ascii=False))>max_chars:
        result["data"]=None;meta["coverage"]=None;meta["query"]={"omitted":True};meta["output_truncated"]=True
    return result


def run_tool(name, supplied, api=None, max_rows=200, max_chars=20000, output=None):
    owned=api is None
    if owned:api=DataApi(timeout=(5,20),max_retries=0,total_timeout=30)
    api.request_stats={"requests":0,"attempts":0,"elapsed_seconds":0.0,"retry_after":None,"max_retries":api.max_retries,"total_timeout":api.total_timeout,"timeout_scope":"per_http_request"}
    try:
        if isinstance(max_rows,bool) or not isinstance(max_rows,int) or isinstance(max_chars,bool) or not isinstance(max_chars,int) or not 1<=max_rows<=1000 or not 2000<=max_chars<=100000:raise ApiParameterError("Output limits: rows 1..1000, chars 2000..100000")
        if output and Path(output).exists():raise ApiParameterError("Output file already exists; choose a new path")
        params=validate_params(name,supplied)
        value=getattr(api,name)(**params)
        result=success_result(name,params,value,api.request_stats,max_rows,max_chars)
        if output:
            with Path(output).open("x",encoding="utf-8") as handle:json.dump(json_value(value),handle,ensure_ascii=False,allow_nan=False)
            result["metadata"]["output_file"]=str(Path(output).resolve())
        return result
    except Exception as exc:
        return error_result(exc,api.request_stats,api.token)
    finally:
        if owned:api.close()
