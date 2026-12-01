"""CLI and Agent entry point sharing contracts with MCP."""
import argparse
import json
import sys

from zzshare.agent import contracts, schema, run_tool, error_result
from zzshare.ai_utils import format_to_llm
from zzshare.client import DataApi


def boolean(value):
    if value.lower() in ("true","1","yes"):return True
    if value.lower() in ("false","0","no"):return False
    raise argparse.ArgumentTypeError("Expected true/false")


class Parser(argparse.ArgumentParser):
    def error(self,message):
        raise ValueError(message)


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv=list(sys.argv[1:] if argv is None else argv)
    json_mode="--agent" in argv or "--format" in argv and "json" in argv
    try:
        parser=Parser(description="zzshare SDK/AI Agent CLI; use schema to inspect parameters without network access")
        parser.add_argument("--format",choices=["markdown","json"],default="markdown")
        parser.add_argument("--agent",action="store_true",help="Structured success/error envelope and bounded output")
        parser.add_argument("--timeout",type=float,default=20)
        parser.add_argument("--connect-timeout",type=float,default=5)
        parser.add_argument("--max-retries",type=int,default=0,help="Agent/CLI default: no automatic retries")
        parser.add_argument("--total-timeout",type=float,default=30)
        parser.add_argument("--max-output-rows",type=int,default=200)
        parser.add_argument("--max-output-chars",type=int,default=20000)
        parser.add_argument("--output",help="Save full API result as JSON to a new local file; refuses overwrite")
        subs=parser.add_subparsers(dest="command",required=True,parser_class=Parser)
        discover=subs.add_parser("schema",help="List tools or inspect one tool without network access")
        discover.add_argument("tool",nargs="?")
        for name,spec in contracts().items():
            sub=subs.add_parser(name,help=spec["description"])
            for key,p in spec["parameters"].items():
                kwargs={"type":{"integer":int,"number":float,"boolean":boolean}.get(p["type"],str),"required":p["required"],"default":argparse.SUPPRESS,"help":p.get("description",p.get("date_format",key))}
                if "enum" in p:kwargs["choices"]=p["enum"]
                sub.add_argument("--"+key,**kwargs)
        args=parser.parse_args(argv)
        if args.command=="schema":
            if args.tool:
                if args.tool not in contracts():raise ValueError("Unknown tool: "+args.tool)
                result=dict(contracts()[args.tool],input_schema=schema(args.tool))
            else:result={"tools":[{"name":n,"description":s["description"]} for n,s in contracts().items()]}
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        options=vars(args).copy()
        for key in ["command","format","agent","timeout","connect_timeout","max_retries","total_timeout","max_output_rows","max_output_chars","output"]:options.pop(key,None)
        with DataApi(timeout=(args.connect_timeout,args.timeout),max_retries=args.max_retries,total_timeout=args.total_timeout) as api:
            result=run_tool(args.command,options,api,args.max_output_rows,args.max_output_chars,args.output)
        if args.agent:print(json.dumps(result,ensure_ascii=False,allow_nan=False))
        elif not result["ok"]:print(json.dumps(result,ensure_ascii=False),file=sys.stderr)
        elif args.format=="json":print(json.dumps(result["data"],ensure_ascii=False,allow_nan=False))
        else:print(format_to_llm(result["data"],max_rows=args.max_output_rows))
        if result["ok"] and not args.agent and result["metadata"]["output_truncated"]:
            print("Output truncated. Use --agent for metadata or --output for full JSON.",file=sys.stderr)
        return 0 if result["ok"] else 1
    except (ValueError,TypeError) as exc:
        result=error_result(exc)
        print(json.dumps(result,ensure_ascii=False),file=sys.stdout if json_mode else sys.stderr)
        return 2


if __name__=="__main__":sys.exit(main())
