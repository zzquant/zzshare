import re
from typing import Any, Optional, Dict, Callable, List, Union
import pandas as pd

from zzshare.core import ApiBusinessError, ApiParameterError, BaseDataApi
from zzshare.utils import kline_data_to_df, plate_kline_to_df, finance_data_to_df, trend_data_to_df
from zzshare.logger import logger


class DataApi(BaseDataApi):
    def __init__(self, token: str = '', timeout=10, http_url: str = 'https://api.zizizaizai.com', **transport_options):
        super().__init__(token, timeout, http_url, **transport_options)
        self._rt_k_etag_cache: Dict[str, tuple] = {}

    SHORTCUTS = {
        "user_points": (
            "v3/user/points", [], None, "通过 SDK Key 查询当前账户积分与接口限额表"
        ),
        "sdk_entitlements": (
            "v3/user/sdk-entitlements", [], None, "通过 SDK Key 查询当前账户权益、用量与剩余额度"
        ),
        "pct_tier": (
            "v3/market/pct-tier",
            ["date1", "days"],
            None,
            "区间梯队（单日）：date1 为 YYYY-MM-DD（可省略），days 支持 10/20/30（默认 10）"
        ),
        "pct_tier_ladder": (
            "v3/market/pct-tier/ladder",
            ["end_date", "window_days", "display_days", "tier_type"],
            None,
            "涨幅天梯（多日）：end_date 为 YYYY-MM-DD（可省略），window_days 为 10/20/30（默认 10），"
            "display_days 为 1–60 个交易日（默认 12），tier_type 为 up/down/all（默认 up）"
        ),
        # Daily
        "uplimit_hot": (
            "v3/open/review/uplimit/hot",
            ["date1", "board"],
            None,
            "获取当日涨停热点板块及其连板梯队数据"
        ),
        "uplimit_stocks": (
            "v3/open/review/uplimit/stocks/{date1}",
            ["date1", "up_limit_desc", "up_limit_type"],
            None,
            "获取指定日期全部涨停股票记录列表；支持 up_limit_desc 和 up_limit_type 可选筛选"
        ),
        # Sentiment Data
        "market_plate_stocks": (
            "v3/market/plates/{plate_type}/{plate_code}/stocks/rank",
            {"plate_type": 17, "plate_code": None, "date1": None, "is_real": 1, "limit": 50},
            None,
            "获取特定板块内的成分股,按照人气排名"
        ),
        "market_plate_popular_reason": (
            "v3/market/plate/popular/reason",
            ["plate_code", "date2"],
            None,
            "获取板块题材的爆点/原因列表"
        ),
        "market_sentiment": (
            "v3/market/sentiment/0/kline",
            ["date1", "date2"],
            None,
            "综合市场情绪数据量化出来的 K 线数据"
        ),
        "market_hot_sentiment": (
            "v3/market/sentiment/20/kline",
            ["date1", "date2"],
            None,
            "市场热度数据量化出来的 K 线数据"
        ),
        "market_style": (
            "v3/api/timing/market/style",
            ["date1"],
            None,
            "市场风格评估数据,适合什么风格的市场,量化出来的K线数据"
        ),
        "open_sentiment_data": (
            "v3/sentiment/data",
            ["date1", "date2"],
            None,
            "多维情绪聚合数据接口"
        ),
        "sentiment_timing": (
            "v3/sentiment/timing",
            ["date1", "date2"],
            None,
            "获取 VIP 择时信号数据（需 sentiment_vip 权限）"
        ),
        # Kline
        "daily": (
            "v3/open/kline/d/{code}",
            ["code", "date1", "date2"],
            kline_data_to_df,
            "获取日线行情数据"
        ),
        "plate_kline": (
            "v3/market/kline/plate/{b_code}",
            ["b_code", "date1", "date2"],
            plate_kline_to_df,
            "获取指定板块的日线行情数据（例如同花顺全A 883957，主要用来查看全市场成交量）"
        ),
        "index_list": (
            "v3/market/kline/index/list",
            ["exchange"],
            None,
            "查询支持日线行情的指数代码列表（支持按 exchange=SH/SZ 筛选，返回代码、交易所与日期覆盖范围）"
        ),
        "index_daily": (
            "v3/market/kline/index/{ts_code}",
            ["ts_code", "start_date", "end_date", "limit"],
            plate_kline_to_df,
            "获取指定指数的日线行情数据（如 000001.SH、399006.SZ；支持 start_date/end_date 与 limit）"
        ),
        "ths_concept_kline": (
            "v3/market/kline/ths-concept/{b_code}",
            ["b_code", "date1", "date2", "limit"],
            plate_kline_to_df,
            "获取同花顺概念板块的未复权日线行情数据（传 6 位概念代码或带 .TI 后缀，如 885311）"
        ),
        # Base Data
        "trade_days": (
            "v3/market/trade/days",
            ["day_start", "day_end", "days"],
            None,
            "查询 A 股交易日历（识别交易日与假期）"
        ),
        # Third Party
        "ths_hot_top": (
            "v3/open/sentiment/media/ths2/top",
            ["date1", "top_n"],
            None,
            "获取同花顺热搜榜前 N 名龙头的实时排名"
        ),
        "stock_ths_hot": (
            "v3/api/sentiment/media/ths/symbol/{code}",
            ["code", "date1"],
            None,
            "查询特定股票在同花顺平台的热度趋势"
        ),
        "sentiment_market_hot_day": (
            "v3/api/sentiment/market/hot/day",
            ["date"],
            None,
            "每日市场核心热点数据统计"
        ),
        "sentiment_trend": (
            "v3/api/sentiment/trend/{model}",
            ["model", "date1"],
            None,
            "基于特定模型计算的市场情绪分时数据(单日)"
        ),
        "sentiment_trend_range": (
            "v3/api/sentiment/trend/{model}/range",
            ["model", "date1", "date2"],
            None,
            "基于特定模型计算的市场情绪分时数据(多日区间)"
        ),
        "review_uplimit_reason": (
            "v3/api/review/uplimit/reason",
            ["date1", "group", "page", "page_size"],
            None,
            "全市场涨停复盘：包含个股具体的涨停原因与逻辑分析"
        ),
        "review_uplimit_hot_step": (
            "v3/open/review/uplimit/hot",
            ["date1", "board", "limit"],
            None,
            "指定板块下的涨停梯队"
        ),
        "review_uplimit_hot_open": (
            "v3/open/review/uplimit/hot",
            ["date1", "board", "limit"],
            None,
            "指定板块下的涨停梯队"
        ),
        "stock_uplimit_reason": (
            "v3/open/stock/uplimit/reason/{stock_code}",
            ["stock_code", "date"],
            None,
            "查询单只股票指定日期的涨停原因"
        ),
        "stock_uplimit_reason_history": (
            "v3/open/stock/uplimit/reason/history/{stock_code}", ["stock_code", "page", "pageSize"], None, "查询个股历史所有涨停记录及原因"),
        "review_uplimit_reason_open": (
            "v3/open/review/uplimit/reason",
            ["date1"],
            None,
            "指定日期全部涨停个股的涨停数据和原因汇总"
        ),
        "stock_info": (
            "v3/open/stock/info",
            ["stock_id", "info_type"],
            None,
            "按类型查询个股信息：1 为同花顺行业和概念，12 为开盘啦板块"
        ),
        # 龙虎榜数据
        "lhb_list": (
            "v3/market/lhb/list",
            ["date1"],
            None,
            "龙虎榜每日上榜股票概览列表"
        ),
        "lhb_detail": (
            "v3/market/lhb/detail",
            ["date1", "stock_code"],
            None,
            "查询特定股票的龙虎榜席位买卖详情"
        ),
        "lhb_stock_history": (
            "v3/market/lhb/stock/history",
            ["stock_code", "trader_name"],
            None,
            "查询个股或特定营业部的历史龙虎榜表现"
        ),
        "lhb_trader_history": (
            "v3/market/lhb/trader/history",
            ["trader_name", "trader_id", "stock_code", "page", "per_page"],
            None,
            "龙虎榜知名游资/席位的历史交易轨迹"
        ),
        # 板块数据
        "ths_boards": (
            "v3/market/ths/boards", ["kind", "level", "date"], None,
            "同花顺行业(1/2/3级)和常规概念列表；date为YYYY-MM-DD，省略取最近完整快照"
        ),
        "ths_board_members": (
            "v3/market/ths/boards/{kind}/{code}/members", ["kind", "code", "date", "history"], None,
            "同花顺板块成分股；history=true返回截至查询日的多段调入调出记录，初始批次time_in按约定为2005-01-01，实际源覆盖另行披露"
        ),
        "ths_stock_boards": (
            "v3/market/ths/stocks/{stock_code}/boards", ["stock_code", "kind", "date", "history"], None,
            "个股同花顺行业或概念归属；stock_code须带.SH/.SZ/.BJ后缀"
        ),
        "ths_boards_coverage": (
            "v3/market/ths/coverage", [], None, "同花顺板块完整快照覆盖范围与区间语义"
        ),
        "plates_list": (
            "v3/market/plates/{plate_type}",
            ["plate_type"],
            None,
            "获取板块列表：17题材/15概念/14行业（开盘啦），24行业/25概念（同花顺）"
        ),
        "plates_rank": (
            "v3/market/plates/{plate_type}/rank",
            ["plate_type", "date1", "limit"],
            None,
            "获取全市场所有板块（17(题材)/15(概念)/14(行业)）的热度排名"
        ),
        "plates_trend": (
            "v3/market/plates/{plate_type}/trend",
            ["plate_type", "plate_code", "day_start", "day_end"],
            None,
            "获取指定板块的历史日级别走势与指标数据（如区间每日热度、涨跌幅、主力资金等）"
        ),
        "trend_minute": (
            "v3/market/trend/{code}",
            ["code"],
            None,
            "获取个股或板块的当日分时数据（1分钟级别分时K线/走势）"
        ),
        "trend_minute_date": (
            "v3/market/trend/{code}/date/{date}",
            ["code", "date"],
            None,
            "获取个股或板块指定日期的分时数据（1分钟级别分时K线/走势）"
        ),
        "plates_rank_days": (
            "v3/market/plates/{plate_type}/rank/days",
            ["plate_type", "date2", "n_days", "n_type", "limit"],
            None,
            "查询板块类型在过去 N 天内的区间涨跌幅排名（如近5日、10日价格/热度区间排名）"
        ),
        "plates_rank_days_new": (
            "v3/market/plates/{plate_type}/rank/days/new",
            ["plate_type", "date2", "n_days", "n_type", "limit", "prev_days"],
            None,
            "获取指定板块Top N，并标记是否是前几天新进的（区间排名+新进标记）"
        ),
        "plates_stocks": (
            "v3/market/plates/{plate_type}/{plate_code}/stocks",
            ["plate_type", "plate_code", "date"],
            None,
            "查询特定板块包含的所有个股详情"
        ),
        # 涨跌分布与情绪
        "updown_distribution": (
            "v3/open/sentiment/updown/disctribution",
            ["date1"],
            None,
            "全市场每日上涨、下跌家数分布及涨停/跌停总数统计"
        ),
        "uplimit_trend": (
            "v3/open/sentiment/uplimit/trend",
            ["date1"],
            None,
            "全市场涨停家数趋势及赚钱效应分析"
        ),
        "sentiment_hot_day": (
            "v3/open/sentiment/hot/day",
            ["index", "st"],
            None,
            "市场每日核心人气热点排名"
        ),
        "sentiment_bull_data": (
            "v3/open/sentiment/bull/data",
            ["date1", "date2"],
            None,
            "多空情绪对比及牛市指标参考"
        ),
        # 行情实时数据
        # "stock_moneyflow": (
        #     "open/stock/{stock_id}/moneyflow",
        #     ["stock_id", "m_type"],
        #     None,
        #     "个股实时主力主力资金流向（超大单/大单等）"
        # ),
        # "market_mf": (
        #     "open/market/mf",
        #     ["stock", "date", "wm", "default_v"],
        #     None,
        #     "全量市场资金流分布概览"
        # ),
        # 涨停市值统计
        "uplimit_market_value": (
            "v3/api/uplimit/market/value",
            ["date1", "date2"],
            None,
            "基于市值的涨停板个股分布统计"
        ),
        # 市场TopN情绪
        # "sentiment_market_top_n": (
        #     "v2/api/sentiment/market/top/n",
        #     ["modal_id", "date1", "date2"],
        #     None,
        #     "市场最热的前 N 名热点概念动态跟踪"
        # ),
        # 异动数据
        "movement_alerts": (
            "v3/market/movement/alerts",
            ["date1", "type", "limit", "is_real"],
            None,
            "沪深涨幅触发监管以及距离触发的空间"
        ),
        # 监控数据
        "zdjk_get": (
            "v3/open/zdjk/get",
            ["date1", "date2"],
            None,
            "已经触发监管的股票列表"
        ),
        # AI Report
        "ai_report_list": (
            "v3/ai-report/list",
            ["type", "page", "page_size"],
            None,
            "获取 AI 每日收盘/盘前报告列表"
        ),
        "ai_report_detail": (
            "v3/ai-report/detail/{post_id}",
            ["post_id"],
            None,
            "获取 AI 报告的具体详情内容"
        ),
        # Topic Table
        "topic_table_list": (
            "v3/topic/tables",
            {"page": 1, "limit": 20, "brief": 1},
            None,
            "获取题材库表格列表"
        ),
        "topic_table_detail": (
            "v3/topic/table/{tid}",
            ["tid"],
            None,
            "获取题材库表格的详细行数据内容"
        ),
        "topic_table_stocks": (
            "v3/topic/table/{tid}/stocks",
            ["tid"],
            None,
            "获取题材库下关联的个股列表"
        ),
        "topic_anchor_ranking": (
            "v3/topic/tables/anchor-ranking",
            ["before", "days"],
            None,
            "获取主线轮动排名及完整锚点股；before 为 YYYY-MM-DD，days 为 1–10（默认 5）；需有效题材 VIP 或管理员权限"
        ),
        "topic_kline": (
            "v3/topic/table/{tid}/kline",
            ["tid", "start_date"],
            plate_kline_to_df,
            "获取题材合成指数的 K 线数据"
        ),
        # Fundamental Data
        "finance_valuation": (
            "v3/fundamentals/valuation/{date_value}",
            ["date_value"],
            finance_data_to_df,
            "获取指定交易日（如 2024-12-31）的股票估值日频数据"
        ),
        "finance_indicator": (
            "v3/fundamentals/indicator/{date_value}",
            ["date_value"],
            finance_data_to_df,
            "获取指定季度（如 2024q4 或 2024-12-31）的财务指标数据"
        ),
        "finance_income": (
            "v3/fundamentals/income/{date_value}",
            ["date_value"],
            finance_data_to_df,
            "获取指定季度（如 2024q4 或 2024-12-31）的利润表数据"
        ),
        "finance_balance": (
            "v3/fundamentals/balance/{date_value}",
            ["date_value"],
            finance_data_to_df,
            "获取指定季度（如 2024q4 或 2024-12-31）的资产负债表数据"
        ),
        "finance_cash_flow": (
            "v3/fundamentals/cash_flow/{date_value}",
            ["date_value"],
            finance_data_to_df,
            "获取指定季度（如 2024q4 或 2024-12-31）的现金流量表数据"
        ),
        # Fundamental Data - Advanced Queries
        "finance_pit": (
            "v3/fundamentals/{table}/pit/{trade_date}",
            ["table", "trade_date"],
            finance_data_to_df,
            "Point-in-time 查询：给定交易日，返回每只股票在该日之前最新已发布的财务数据（回测核心）"
        ),
        "finance_range": (
            "v3/fundamentals/{table}/range",
            ["table"],
            finance_data_to_df,
            "日期区间查询：返回指定范围内的财务数据（降序）"
        ),
        "finance_stock": (
            "v3/fundamentals/{table}/stock/{code}",
            ["table", "code"],
            finance_data_to_df,
            "单只股票的历史财务数据（降序）"
        ),
        "finance_latest": (
            "v3/fundamentals/{table}/latest",
            ["table"],
            finance_data_to_df,
            "获取最新的财务数据快照"
        ),
    }

    def _register_shortcuts(self):
        """根据 SHORTCUTS 表动态生成方法"""
        for name, entry in self.SHORTCUTS.items():
            if name in ["daily", "index_daily", "ths_concept_kline", "plates_rank", "plates_rank_days", "plates_rank_days_new", "stock_info", "trend_minute"]:
                continue
            
            # 支持旧的三元组或新的四元组
            if len(entry) == 3:
                path_template, param_names, post_process = entry
                description = f"快捷调用：{path_template}"
            else:
                path_template, param_names, post_process, description = entry

            def make_method(
                    template: str = path_template,
                    params_list: Union[List[str], Dict[str, Any]] = param_names,
                    processor: Optional[Callable[[Optional[Dict]], Any]] = post_process,
                    desc: str = description,
                    method_name: str = name  # 用默认参数解决闭包延迟绑定问题
            ):
                # 识别参数名列表
                actual_params = list(params_list.keys()) if isinstance(params_list, dict) else params_list

                def shortcut_method(*args, **kwargs) -> Any:
                    
                    # 1. 应用默认值 (如果是字典)
                    if isinstance(params_list, dict):
                        for k, v in params_list.items():
                            if k not in kwargs:
                                kwargs[k] = v

                    # 2. 将 positional arguments 映射到 actual_params
                    for i, val in enumerate(args):
                        if i < len(actual_params):
                            kwargs[actual_params[i]] = val

                    path = template
                    # 3. 处理路径参数：从 kwargs 中 pop 并替换 {xxx}
                    for param in actual_params:
                        placeholder = f"{{{param}}}"
                        if placeholder in path:
                            if param not in kwargs:
                                raise ValueError(f"缺少路径参数 '{param}' for {method_name}")
                            value = kwargs.pop(param)
                            path = path.replace(placeholder, str(value))

                    # 财务类接口默认启用 format=compact 列式传输，节省带宽（老版本后端会自动忽略该参数）
                    if method_name.startswith("finance_") and "format" not in kwargs:
                        kwargs["format"] = "compact"

                    # 剩下的 kwargs 作为 query 参数
                    data = self._query(path.lstrip('/'), params=kwargs)

                    # 后处理
                    if processor:
                        return processor(data)
                    return data

                # 绑定方法名和文档
                shortcut_method.__name__ = method_name
                shortcut_method.__doc__ = (
                    f"{desc}\n\n"
                    f"API路径：{template}\n"
                    f"参数：{', '.join(actual_params)}（路径参数会自动替换）\n"
                )
                setattr(self, method_name, shortcut_method)

            make_method()

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        return symbol.split(".")[0] if "." in symbol else symbol

    @staticmethod
    def _to_tushare_ts_code(symbol: str) -> str:
        normalized = symbol.strip().upper()
        if "." in normalized:
            code, suffix = normalized.split(".", 1)
            suffix_map = {
                "SS": "SH",
                "SH": "SH",
                "XSHG": "SH",
                "SZ": "SZ",
                "XSHE": "SZ",
                "BJ": "BJ",
                "BSE": "BJ",
            }
            return f"{code}.{suffix_map.get(suffix, suffix)}"
        if normalized.startswith(("6", "5")):
            return f"{normalized}.SH"
        if normalized.startswith(("0", "3")):
            return f"{normalized}.SZ"
        if normalized.startswith(("8", "4", "2", "9")):
            return f"{normalized}.BJ"
        return normalized

    @staticmethod
    def _to_tushare_exchange(symbol: str) -> str:
        code = symbol.split(".")[0] if "." in symbol else symbol
        if code.startswith(("6", "5")):
            return "SSE"
        if code.startswith(("0", "3")):
            return "SZSE"
        if code.startswith(("8", "4", "2", "9")):
            return "BSE"
        return ""

    def stock_info(self, stock_id: str, info_type: int, **kwargs: Any) -> Any:
        """Query the latest THS classifications for type 1, or legacy data for other types."""
        if str(info_type).strip() == "1":
            stock_code = self._to_tushare_ts_code(stock_id)
            if not re.fullmatch(r"[0-9]{6}\.(?:SH|SZ|BJ)", stock_code):
                raise ApiParameterError("stock_id 须为六位股票代码，可带 .SH、.SZ 或 .BJ 后缀")
            return {
                kind: self.ths_stock_boards(stock_code=stock_code, kind=kind)
                for kind in ("industry", "concept")
            }

        params = {"stock_id": stock_id, "info_type": info_type, **kwargs}
        data = self._query(self.SHORTCUTS["stock_info"][0], params=params)
        if isinstance(data, dict):
            code = data.get("errcode")
            if code not in (None, 0, "0"):
                detail = str(data.get("errmsg") or f"错误码 {code}")[:500]
                raise ApiBusinessError(f"stock_info 上游返回错误：{detail}", status_code=200, code=code)
        return data

    @staticmethod
    def _to_backend_exchange(exchange: Optional[str]) -> Optional[str]:
        if not exchange:
            return None
        mapping = {
            "SSE": "SS",
            "SZSE": "SZ",
            "BSE": "BJ",
            "SH": "SS",
            "SZ": "SZ",
            "BJ": "BJ",
            "GEM": "GEM",
            "KSH": "KSH",
            "STAR": "KSH",
            "SS": "SS",
            "ALL": "ALL",
        }
        return mapping.get(exchange.upper())

    @staticmethod
    def _unpack_compact_records(payload: Any) -> List[Dict[str, Any]]:
        """兼容解析 format=compact（columns + rows）与旧版 list（对象数组）。"""
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            if (
                payload.get("format") == "compact"
                and isinstance(payload.get("columns"), list)
                and isinstance(payload.get("rows"), list)
            ):
                cols = payload["columns"]
                return [
                    dict(zip(cols, row))
                    for row in payload["rows"]
                    if isinstance(row, (list, tuple))
                ]
            list_data = payload.get("list")
            if isinstance(list_data, list):
                return [item for item in list_data if isinstance(item, dict)]
        return []

    def rt_k(self, ts_code: str = '', **kwargs: Any):
        """
        获取实时日线快照数据
        :param ts_code: 股票代码（支持多个用逗号隔开，或使用 3*.SZ 这样的通配符）
        :param fields: 字段裁剪模式：默认按需仅请求 14 个基础字段；传 'all' 返回全量 28 字段（含五档盘口）；
                       也支持 'basic'/'lite' 或逗号分隔自定义字段名。
        """
        base_cols = [
            'ts_code', 'name', 'pre_close', 'high', 'open', 'low', 'close',
            'vol', 'amount', 'num', 'ask_price1', 'ask_volume1', 'bid_price1', 'bid_volume1'
        ]
        fields_raw = kwargs.get("fields", "")
        fields_str = fields_raw.strip() if isinstance(fields_raw, str) else ""

        params: Dict[str, Any] = {}
        if ts_code:
            params["ts_code"] = ts_code
        params["format"] = kwargs.get("format") or "compact"
        if fields_str:
            params["fields"] = fields_str
        else:
            params["fields"] = ",".join(base_cols)

        cache_key = f"{params.get('ts_code', '')}|{params['format']}|{params['fields']}"
        cached_entry = self._rt_k_etag_cache.get(cache_key)
        extra_headers = {"If-None-Match": cached_entry[0]} if cached_entry else None

        url = f"{self.http_url}/v3/market/kline/realtime"
        response = self._request_with_retry(url, params=params, headers=extra_headers)
        etag = None
        try:
            if response.status_code == 304 and cached_entry is not None:
                return cached_entry[1].copy()
            etag = response.headers.get("ETag")
            payload = self._decode_response(response)
            if (
                isinstance(payload, dict)
                and payload.get("format") == "compact"
                and isinstance(payload.get("columns"), list)
                and isinstance(payload.get("rows"), list)
            ):
                df = pd.DataFrame(payload["rows"], columns=payload["columns"])
            else:
                data = payload.get("list", []) if isinstance(payload, dict) else payload
                df = pd.DataFrame(data)
        finally:
            response.close()

        if df.empty:
            return pd.DataFrame(columns=base_cols)

        # 转换数字类型
        numeric_cols = [
            'pre_close', 'open', 'high', 'low', 'close', 'vol', 'amount', 'num',
            'ask_price1', 'ask_volume1', 'bid_price1', 'bid_volume1',
            'quote_rate', 'high_limit', 'low_limit', 'turnover_rate', 'market_value', 'circulation_value',
            'min5_chgpct', 'ttm_pe_rate', 'eps_ttm', 'auction_vol', 'auction_val', 'auction_px'
        ]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')

        lower_fields = fields_str.lower()
        if lower_fields in ("all", "basic", "lite"):
            result_df = df
        elif fields_str:
            req_cols = [c.strip() for c in fields_str.split(",") if c.strip() and c.strip() in df.columns]
            result_df = df[req_cols] if req_cols else df
        else:
            keep_cols = [c for c in base_cols if c in df.columns]
            result_df = df[keep_cols] if keep_cols else df

        if etag:
            if len(self._rt_k_etag_cache) >= 16 and cache_key not in self._rt_k_etag_cache:
                oldest_key = next(iter(self._rt_k_etag_cache))
                self._rt_k_etag_cache.pop(oldest_key, None)
            self._rt_k_etag_cache[cache_key] = (etag, result_df.copy())

        return result_df

    def daily(
        self,
        ts_code: Optional[str] = None,
        trade_date: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        offset: Optional[int] = None,
        limit: Optional[int] = None,
        fields: Optional[str] = None,
        **kwargs: Any
    ):
        use_ts_code = self._to_tushare_ts_code(ts_code) if ts_code else None
        normalized_trade_date = trade_date.replace("-", "") if trade_date else None
        normalized_start = start_date.replace("-", "") if start_date else None
        normalized_end = end_date.replace("-", "") if end_date else None
        params: Dict[str, Any] = {}
        adj = str(kwargs.pop("adj", "")).lower()
        candle_mode = kwargs.pop("candle_mode", None)
        if candle_mode is None:
            if adj == "qfq":
                candle_mode = 1
            elif adj == "hfq":
                candle_mode = 2
            else:
                candle_mode = 0
        params["candle_mode"] = candle_mode

        if not use_ts_code:
            if not normalized_trade_date:
                raise ValueError("当 ts_code 为空时，trade_date 不能为空")
            params["trade_date"] = normalized_trade_date
            if offset is not None:
                params["offset"] = offset
            if limit is not None:
                params["limit"] = limit
            url = f"{self.http_url}/v3/market/kline/day"
        else:
            if normalized_trade_date:
                params["get_type"] = "range"
                params["start_date"] = normalized_trade_date
                params["end_date"] = normalized_trade_date
            else:
                params["get_type"] = "range"
                if normalized_start:
                    params["start_date"] = normalized_start
                if normalized_end:
                    params["end_date"] = normalized_end
            url = f"{self.http_url}/v3/market/kline/day/{use_ts_code}"
            if limit is not None:
                params["limit"] = limit
            if offset is not None:
                params["offset"] = offset

        params.update(kwargs)
        params.setdefault("format", "compact")
        data: Optional[Union[Dict[str, Any], List[Any]]] = None
        res = self._request_with_retry(url, params=params)
        try:
            data = self._decode_response(res, allow_raw=True)
        finally:
            res.close()

        data_ts_code: Optional[str] = data.get("ts_code") if isinstance(data, dict) else None
        records: List[Dict[str, Any]] = self._unpack_compact_records(data)

        if records:
            normalized_rows: List[Dict[str, Any]] = []
            for row in records:
                row_ts_code = row.get("ts_code") or row.get("symbol") or row.get("code") or data_ts_code or use_ts_code
                row_close = row.get("close", row.get("c"))
                row_prev_close = row.get("prev_close", row.get("pre_close"))
                row_high = row.get("high", row.get("h"))
                row_low = row.get("low", row.get("l"))
                row_change = row.get("change")
                if row_change is None and row_close is not None and row_prev_close is not None:
                    try:
                        row_change = round(float(row_close) - float(row_prev_close), 2)
                    except Exception:
                        pass

                row_quote_rate = row.get("quote_rate", row.get("pct_chg", row.get("pct_change")))
                row_amp_rate = row.get("amp_rate")
                if candle_mode != 0 and row_prev_close:
                    try:
                        prev_f = float(row_prev_close)
                        if prev_f > 0:
                            if row_close is not None:
                                calc_quote = round((float(row_close) - prev_f) / prev_f * 100, 4)
                                if row_quote_rate is None or abs(float(row_quote_rate) - calc_quote) > 0.05:
                                    row_quote_rate = calc_quote
                            if row_high is not None and row_low is not None:
                                calc_amp = round((float(row_high) - float(row_low)) / prev_f * 100, 4)
                                if row_amp_rate is None or abs(float(row_amp_rate) - calc_amp) > 0.05:
                                    row_amp_rate = calc_amp
                    except Exception:
                        pass

                normalized_rows.append({
                    "ts_code": self._to_tushare_ts_code(str(row_ts_code)) if row_ts_code else None,
                    "trade_date": str(row.get("trade_date") or row.get("date") or row.get("day") or "").replace("-", ""),
                    "open": row.get("open", row.get("o")),
                    "high": row_high,
                    "low": row_low,
                    "close": row_close,
                    "pre_close": row_prev_close,
                    "change": row_change,
                    "pct_chg": row_quote_rate,
                    "vol": row.get("vol", row.get("volume")),
                    "amount": row.get("amount", row.get("turnover")),
                    "volume": row.get("volume", row.get("vol")),
                    "turnover": row.get("turnover", row.get("amount")),
                    "factor": row.get("factor"),
                    "prev_close": row_prev_close,
                    "avg_price": row.get("avg_price"),
                    "high_limit": row.get("high_limit"),
                    "low_limit": row.get("low_limit"),
                    "turnover_rate": row.get("turnover_rate"),
                    "amp_rate": row_amp_rate,
                    "quote_rate": row_quote_rate,
                    "is_paused": row.get("is_paused"),
                    "is_st": row.get("is_st"),
                })
            df = pd.DataFrame(normalized_rows)
        else:
            df = pd.DataFrame()

        export_all = str(kwargs.get("export_all", "")).lower() in ["true", "1", "yes"]
        all_import_columns = [
            "ts_code", "trade_date", "open", "high", "low", "close",
            "volume", "turnover", "factor", "prev_close", "avg_price",
            "high_limit", "low_limit", "turnover_rate", "amp_rate",
            "quote_rate", "is_paused", "is_st"
        ]

        if df.empty:
            if fields == "all" or export_all:
                return pd.DataFrame(columns=all_import_columns)
            else:
                default_columns = [
                    "ts_code", "trade_date", "open", "high", "low", "close",
                    "pre_close", "change", "pct_chg", "vol", "amount"
                ]
                return df.reindex(columns=default_columns)

        if "ts_code" not in df.columns:
            df["ts_code"] = use_ts_code
        else:
            df["ts_code"] = df["ts_code"].apply(lambda x: self._to_tushare_ts_code(str(x)) if pd.notna(x) and str(x) else "")
        if "trade_date" in df.columns:
            df["trade_date"] = df["trade_date"].astype(str).str.replace("-", "", regex=False)
        numeric_columns = [
            "open", "high", "low", "close", "pre_close", "change", "pct_chg", "vol", "amount",
            "volume", "turnover", "factor", "prev_close", "avg_price", "high_limit", "low_limit",
            "turnover_rate", "amp_rate", "quote_rate"
        ]
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        if "change" in df.columns and "pre_close" in df.columns and "close" in df.columns:
            missing_change = df["change"].isna()
            df.loc[missing_change, "change"] = df.loc[missing_change, "close"] - df.loc[missing_change, "pre_close"]
        if "pct_chg" in df.columns and "change" in df.columns and "pre_close" in df.columns:
            missing_pct = df["pct_chg"].isna()
            valid_pre_close = df["pre_close"] != 0
            fill_mask = missing_pct & valid_pre_close
            df.loc[fill_mask, "pct_chg"] = (df.loc[fill_mask, "change"] / df.loc[fill_mask, "pre_close"]) * 100

        if fields == "all" or export_all:
            ordered_columns = all_import_columns
        else:
            ordered_columns = [
                "ts_code", "trade_date", "open", "high", "low", "close",
                "pre_close", "change", "pct_chg", "vol", "amount"
            ]
            if fields:
                requested_fields = [field.strip() for field in fields.split(",") if field.strip()]
                for f in requested_fields:
                    if f in df.columns and f not in ordered_columns:
                        ordered_columns.append(f)

        df = df.reindex(columns=ordered_columns)
        df = df.sort_values(by="trade_date", ascending=False).reset_index(drop=True)
        # 已经由后端处理了 offset 和 limit，无需在客户端二次切片

        if fields and fields != "all":
            requested_fields = [field.strip() for field in fields.split(",") if field.strip()]
            selected_fields = [field for field in requested_fields if field in df.columns]
            if selected_fields:
                return df[selected_fields]
            return df.iloc[:, 0:0]

        return df

    def stk_mins(
        self,
        ts_code: Optional[str] = None,
        trade_time: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        freq: str = "1min",
        count: Optional[int] = None,
        **kwargs: Any
    ):
        use_ts_code = self._to_tushare_ts_code(ts_code) if ts_code else None
        if not use_ts_code:
            raise ValueError("ts_code 不能为空")

        params: Dict[str, Any] = {}
        params["freq"] = freq

        if trade_time:
            params["trade_time"] = trade_time
        if start_time:
            params["start_time"] = start_time
        if end_time:
            params["end_time"] = end_time
        if count is not None:
            params["count"] = count

        params.update(kwargs)
        params.setdefault("format", "compact")
        url = f"{self.http_url}/v3/market/kline/minute/{use_ts_code}"

        data: Optional[Union[Dict[str, Any], List[Any]]] = None
        res = self._request_with_retry(url, params=params)
        try:
            data = self._decode_response(res, allow_raw=True)
        finally:
            res.close()

        records: List[Dict[str, Any]] = self._unpack_compact_records(data)

        if records:
            normalized_rows: List[Dict[str, Any]] = []
            for row in records:
                row_ts_code = row.get("code") or row.get("ts_code") or use_ts_code
                trade_time_str = row.get("trade_time", "")
                normalized_rows.append({
                    "ts_code": self._to_tushare_ts_code(str(row_ts_code)) if row_ts_code else None,
                    "trade_time": trade_time_str,
                    "open": row.get("open"),
                    "high": row.get("high"),
                    "low": row.get("low"),
                    "close": row.get("close"),
                    "vol": row.get("vol"),
                    "amount": row.get("amount"),
                })
            df = pd.DataFrame(normalized_rows)
        else:
            df = pd.DataFrame()

        if df.empty:
            default_columns = [
                "ts_code", "trade_time", "open", "high", "low", "close", "vol", "amount"
            ]
            return df.reindex(columns=default_columns)

        if "ts_code" not in df.columns:
            df["ts_code"] = use_ts_code
        else:
            df["ts_code"] = df["ts_code"].apply(lambda x: self._to_tushare_ts_code(str(x)) if pd.notna(x) and str(x) else "")

        numeric_columns = ["open", "high", "low", "close", "vol", "amount"]
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        ordered_columns = [
            "ts_code", "trade_time", "open", "high", "low", "close", "vol", "amount"
        ]
        df = df.reindex(columns=ordered_columns)
        df = df.sort_values(by="trade_time", ascending=False).reset_index(drop=True)
        return df

    @staticmethod
    def _normalize_iso_date(value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        if not text:
            return None
        if re.fullmatch(r"[0-9]{8}", text):
            return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
        return text

    def index_daily(
        self,
        ts_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
        **kwargs: Any,
    ) -> pd.DataFrame:
        """获取指定指数的日线行情数据（如 000001.SH、399006.SZ）。"""
        code = (ts_code or "").strip().upper()
        if not re.fullmatch(r"[0-9]{6}\.(?:SH|SZ)", code):
            raise ApiParameterError("ts_code 须为 6 位指数代码加 .SH 或 .SZ 后缀（如 000001.SH、399006.SZ）")
        params: Dict[str, Any] = {}
        d1 = self._normalize_iso_date(start_date or kwargs.pop("date1", None))
        d2 = self._normalize_iso_date(end_date or kwargs.pop("date2", None))
        if d1:
            params["date1"] = d1
        if d2:
            params["date2"] = d2
        if limit is not None:
            params["limit"] = limit
        params.update(kwargs)
        data = self._query(f"v3/market/kline/index/{code}", params=params)
        return plate_kline_to_df(data)

    def ths_concept_kline(
        self,
        b_code: str,
        date1: Optional[str] = None,
        date2: Optional[str] = None,
        limit: Optional[int] = None,
        **kwargs: Any,
    ) -> pd.DataFrame:
        """获取同花顺概念板块的未复权日线行情数据（支持 6 位代码或带 .TI 后缀）。"""
        code = (b_code or "").strip().upper()
        if code.endswith(".TI"):
            code = code[:-3]
        if not re.fullmatch(r"[0-9]{6}", code):
            raise ApiParameterError("b_code 须为 6 位同花顺概念代码（如 885311 或 885311.TI）")
        params: Dict[str, Any] = {}
        d1 = self._normalize_iso_date(date1 or kwargs.pop("start_date", None))
        d2 = self._normalize_iso_date(date2 or kwargs.pop("end_date", None))
        if d1:
            params["date1"] = d1
        if d2:
            params["date2"] = d2
        if limit is not None:
            params["limit"] = limit
        params.update(kwargs)
        data = self._query(f"v3/market/kline/ths-concept/{code}", params=params)
        return plate_kline_to_df(data)

    def trend_minute(
        self,
        code: str,
        date: Optional[str] = None,
        as_df: bool = False
    ) -> Any:
        """
        获取个股或板块的分钟级别分时数据（1分钟分时K线/走势）

        :param code: 股票代码或板块代码（如 '801660' 概念板块，'000001' 个股）
        :param date: 可选，指定历史交易日（格式支持 'YYYYMMDD' 或 'YYYY-MM-DD'）。若不传则获取最新/当日分时
        :param as_df: 是否直接转换为包含 time, price, avg_price, vol, pct_chg 等字段的 DataFrame，默认为 False
        :return: 包含 begin_px, preclose_px, trend 等的原始字典，或转换后的分时 DataFrame
        """
        if date:
            clean_date = str(date).replace("-", "")
            date_param = f"{clean_date[:4]}-{clean_date[4:6]}-{clean_date[6:]}" if len(clean_date) == 8 else str(date)
            data = self._query(f"v3/market/trend/{code}/date/{date_param}")
        else:
            data = self._query(f"v3/market/trend/{code}")

        if as_df:
            return trend_data_to_df(data)
        return data

    plate_minute = trend_minute
    plate_fenshi = trend_minute

    def plates_rank(self, plate_type: int, date1: str, limit: int = 10):
        """
        获取全市场所有板块的热度排名
        :param plate_type: 板块类型 (17:题材, 15:概念, 14:行业)
        :param date1: 查询日期 (YYYY-MM-DD 或 YYYYMMDD)
        :param limit: 返回条数，默认 10
        :return: 板块排名数据
        """
        params = {
            "date1": date1,
            "limit": limit
        }
        return self._query(f"v3/market/plates/{plate_type}/rank", params=params)

    def plates_rank_days(self, plate_type: int, date2: str, n_days: int = 5, n_type: int = 3, limit: int = 10):
        """
        查询板块累加排名(区间排名)
        :param plate_type: 板块类型 (17:题材, 15:概念, 14:行业)
        :param date2: 截止日期 (YYYY-MM-DD 或 YYYYMMDD)
        :param n_days: 累计天数，默认 5 天
        :param n_type: 排序类型 (1:涨幅, 3:净额, 9:强度)
        :param limit: 返回条数，默认 10
        :return: 板块区间排名数据
        """
        params = {
            "date2": date2,
            "n_days": n_days,
            "n_type": n_type,
            "limit": limit
        }
        return self._query(f"v3/market/plates/{plate_type}/rank/days", params=params)

    def plates_rank_days_new(self, plate_type: int, date2: str, n_days: int = 5, n_type: int = 3, limit: int = 20, prev_days: int = 3):
        """
        查询板块累加排名(区间排名)，并标记是否是前几天新进的
        :param plate_type: 板块类型 (17:题材, 15:概念, 14:行业)
        :param date2: 截止日期 (YYYY-MM-DD 或 YYYYMMDD)
        :param n_days: 累计天数，默认 5 天
        :param n_type: 排序类型 (1:涨幅, 3:净额, 9:强度)
        :param limit: 返回条数，默认 20
        :param prev_days: 往前追溯的天数，默认 3
        :return: 带有 is_new 标记的板块排名数据
        """
        params = {
            "date2": date2,
            "n_days": n_days,
            "n_type": n_type,
            "limit": limit,
            "prev_days": prev_days
        }
        return self._query(f"v3/market/plates/{plate_type}/rank/days/new", params=params)

    def stock_basic(
        self,
        ts_code: Optional[str] = None,
        exchange: Optional[str] = None,
        list_status: str = "L",
        is_hs: Optional[str] = None,
        fields: Optional[str] = None,
        name: Optional[str] = None,
        **kwargs: Any
    ):
        requested_status = (list_status or "L").upper()
        if requested_status not in {"L", "D", "P"}:
            raise ValueError("list_status 仅支持 L/D/P")

        backend_exchange = self._to_backend_exchange(exchange)
        if exchange and backend_exchange is None:
            raise ValueError("exchange 仅支持 SSE/SZSE/BSE/SH/SZ/BJ/GEM/KSH/STAR/SS/ALL")

        if requested_status == "P":
            df_empty = pd.DataFrame(columns=[
                "ts_code", "symbol", "name", "area", "industry", "fullname", "enname",
                "cnspell", "market", "exchange", "curr_type", "list_status",
                "list_date", "delist_date", "is_hs"
            ])
            if fields:
                requested_fields = [field.strip() for field in fields.split(",") if field.strip()]
                selected_fields = [field for field in requested_fields if field in df_empty.columns]
                if selected_fields:
                    return df_empty[selected_fields]
                return df_empty.iloc[:, 0:0]
            return df_empty

        query_status = requested_status if requested_status in {"L", "D"} else "ALL"
        exchange_list = [backend_exchange] if backend_exchange else ["SS", "KSH", "SZ", "GEM", "BJ"]
        rows: List[Dict[str, Any]] = []
        for ex in exchange_list:
            data = self._query(
                "v3/open/stocks/list",
                params={
                    "exchange": ex,
                    "list_status": query_status,
                    "format": "records"
                }
            )
            if isinstance(data, dict):
                batch = data.get("list") or []
                if isinstance(batch, list):
                    rows.extend(batch)

        normalized_codes: Optional[List[str]] = None
        if ts_code:
            normalized_codes = [self._normalize_symbol(item.strip()) for item in ts_code.split(",") if item.strip()]

        result_rows: List[Dict[str, Any]] = []
        for row in rows:
            code = str(row.get("code", "")).strip()
            if not code:
                continue
            if normalized_codes is not None and code not in normalized_codes:
                continue
            row_name = str(row.get("name", "")).strip()
            if name and name not in row_name:
                continue

            ex_name = self._to_tushare_exchange(code)
            type_code = str(row.get("type_code", "")).upper()
            market_name = "创业板" if type_code == "GEM" else "科创板" if "KSH" in type_code else ""
            result_rows.append({
                "ts_code": self._to_tushare_ts_code(code),
                "symbol": code,
                "name": row_name,
                "area": "",
                "industry": "",
                "fullname": row_name,
                "enname": "",
                "cnspell": "",
                "market": market_name,
                "exchange": ex_name,
                "curr_type": "CNY",
                "list_status": str(row.get("list_status", query_status)).upper(),
                "list_date": "",
                "delist_date": "",
                "is_hs": "",
            })

        df = pd.DataFrame(result_rows)
        ordered_columns = [
            "ts_code", "symbol", "name", "area", "industry", "fullname", "enname",
            "cnspell", "market", "exchange", "curr_type", "list_status",
            "list_date", "delist_date", "is_hs"
        ]
        if df.empty:
            df = pd.DataFrame(columns=ordered_columns)
        else:
            df = df[ordered_columns].drop_duplicates(subset=["ts_code"]).reset_index(drop=True)

        if is_hs:
            flag = is_hs.upper()
            if flag in {"H", "S"}:
                df = df.iloc[0:0]

        if fields:
            requested_fields = [field.strip() for field in fields.split(",") if field.strip()]
            selected_fields = [field for field in requested_fields if field in df.columns]
            if selected_fields:
                return df[selected_fields]
            return df.iloc[:, 0:0]

        return df
