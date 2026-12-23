# data_api.pyi
from typing import Any, Dict, List, Optional, Tuple, Union, Iterable
from requests import Session

from pandas import DataFrame


class DataApi:
    request_stats: Dict[str, Any]
    def __init__(
        self,
        token: str = ...,
        timeout: Union[float, Tuple[float, float]] = ...,
        http_url: str = ...,
        *,
        max_retries: int = ...,
        backoff_factor: float = ...,
        max_backoff: float = ...,
        total_timeout: Optional[float] = ...,
        retry_statuses: Iterable[int] = ...,
        session: Optional[Session] = ...
    ) -> None: ...

    def close(self) -> None: ...
    def __enter__(self) -> "DataApi": ...
    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None: ...

    def query(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any: ...

    def user_points(self) -> Dict[str, Any]: ...

    def sdk_entitlements(self) -> Dict[str, Any]: ...

    def pct_tier(
        self, date1: Optional[str] = ..., days: int = ...
    ) -> Optional[Dict[str, Any]]: ...

    def pct_tier_ladder(
        self,
        end_date: Optional[str] = ...,
        window_days: int = ...,
        display_days: int = ...,
        tier_type: str = ...,
    ) -> Optional[Dict[str, Any]]: ...

    # ───────────── 以下为 IDE 补全用的显式签名 ─────────────

    def uplimit_hot(
        self,
        date1: str,
        board: Optional[str] = None
    ) -> Optional[Dict]: ...

    def uplimit_stocks(
        self, date1: str, up_limit_desc: Optional[str] = ..., up_limit_type: Optional[str] = ...
    ) -> Optional[List[Dict[str, Any]]]: ...

    def market_plate_stocks(
        self,
        plate_code: str,
        date1: str,
        is_real: int = 1,
        limit: int = 50
    ) -> Any: ...

    def market_plate_popular_reason(
        self,
        plate_code: str,
        date2: Optional[str] = None
    ) -> Any: ...

    def market_sentiment(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...

    def market_hot_sentiment(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...

    def ths_hot_top(
        self,
        date1: str,
        top_n: int = 100
    ) -> Any: ...

    def stock_ths_hot(
        self,
        code: str,
        date1: str
    ) -> Any: ...

    def market_style(self, date1: str) -> Any: ...

    def open_sentiment_data(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...

    def sentiment_timing(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...

    def rt_k(
        self,
        ts_code: str = '',
        fields: Optional[str] = None,
        **kwargs: Any
    ) -> DataFrame: ...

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
    ) -> DataFrame: ...

    def stk_mins(
        self,
        ts_code: Optional[str] = None,
        trade_time: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        freq: str = "1min",
        count: Optional[int] = None,
        **kwargs: Any
    ) -> DataFrame: ...

    def stock_basic(
        self,
        ts_code: Optional[str] = None,
        exchange: Optional[str] = None,
        list_status: str = "L",
        is_hs: Optional[str] = None,
        fields: Optional[str] = None,
        name: Optional[str] = None,
        **kwargs: Any
    ) -> DataFrame: ...

    def trade_days(self, day_start: Optional[str] = None, day_end: Optional[str] = None, days: int = None) -> Any: ...

    def sentiment_market_hot_day(self, date: str) -> Any: ...

    def sentiment_trend(
        self,
        model: int,
        date1: Optional[str] = None
    ) -> Any: ...

    def sentiment_trend_range(
        self,
        model: int,
        date1: Optional[str] = None,
        date2: Optional[str] = None
    ) -> Any: ...

    def review_uplimit_reason(
        self,
        date1: Optional[str] = None,
        group: Optional[int] = 1,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Any: ...

    def review_uplimit_hot_step(
        self,
        date1: Optional[str] = None,
        board: Optional[str] = None,
        limit: Optional[int] = None
    ) -> Any: ...

    def review_uplimit_hot_open(
        self,
        date1: Optional[str] = None,
        board: Optional[str] = None,
        limit: Optional[int] = None
    ) -> Any: ...

    def stock_uplimit_reason(
        self,
        stock_code: str,
        date: Optional[str] = None
    ) -> Any: ...

    def stock_uplimit_reason_history(
        self,
        stock_code: str,
        page: int = 1,
        pageSize: int = 10
    ) -> Any: ...

    def review_uplimit_reason_open(
        self,
        date1: Optional[str] = None
    ) -> Any: ...

    def stock_info(
        self,
        stock_id: str,
        info_type: int
    ) -> Any: ...

    # ================== 新增接口类型提示 ==================
    
    # 龙虎榜数据
    def lhb_list(self, date1: str) -> Any: ...
    
    def lhb_detail(self, date1: str, stock_code: str) -> Any: ...
    
    def lhb_stock_history(
        self,
        stock_code: str,
        trader_name: Optional[str] = None
    ) -> Any: ...
    
    def lhb_trader_history(
        self,
        trader_name: Optional[str] = None,
        trader_id: Optional[str] = None,
        stock_code: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> Any: ...
    
    # 同花顺行业、概念及成员历史（日期YYYY-MM-DD）
    def ths_boards(self, kind: Optional[str] = None, level: Optional[int] = None, date: Optional[str] = None) -> Any: ...
    def ths_board_members(self, kind: str, code: str, date: Optional[str] = None, history: bool = False) -> Any: ...
    def ths_stock_boards(self, stock_code: str, kind: str = "concept", date: Optional[str] = None, history: bool = False) -> Any: ...
    def ths_boards_coverage(self) -> Any: ...
    def ths_concept_kline(
        self,
        b_code: str,
        date1: Optional[str] = None,
        date2: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> DataFrame: ...

    # 指数列表与日线
    def index_list(self, exchange: Optional[str] = None) -> List[Dict[str, Any]]: ...
    def index_daily(
        self,
        ts_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> DataFrame: ...

    # 板块数据
    def plates_list(self, plate_type: int) -> Any: ...
    
    def plates_rank(
        self,
        plate_type: int,
        date1: str,
        limit: int = 10
    ) -> Any: ...
    
    def plates_trend(
        self,
        plate_type: int,
        plate_code: str,
        day_start: str,
        day_end: str
    ) -> Any: ...

    def trend_minute(
        self,
        code: str,
        date: Optional[str] = None,
        as_df: bool = False
    ) -> Any: ...

    def trend_minute_date(
        self,
        code: str,
        date: str
    ) -> Any: ...

    def plate_minute(
        self,
        code: str,
        date: Optional[str] = None,
        as_df: bool = False
    ) -> Any: ...

    def plate_fenshi(
        self,
        code: str,
        date: Optional[str] = None,
        as_df: bool = False
    ) -> Any: ...
    
    def plates_stocks(
        self,
        plate_type: int,
        plate_code: str,
        date: Optional[str] = None
    ) -> Any: ...
    
    # 涨跌分布与情绪
    def updown_distribution(self, date1: str) -> Any: ...
    
    def uplimit_trend(self, date1: str) -> Any: ...
    
    def sentiment_hot_day(
        self,
        index: int = 0,
        st: int = 100
    ) -> Any: ...
    
    
    def sentiment_bull_data(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...
    
    # 行情实时数据
    def stock_moneyflow(
        self,
        stock_id: str,
        m_type: Optional[str] = None
    ) -> Any: ...
    
    def market_mf(
        self,
        stock: str,
        date: str,
        wm: int = 0,
        default_v: int = 0
    ) -> Any: ...
    
    # 涨停市值统计
    def uplimit_market_value(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...
    
    # 市场TopN情绪
    def sentiment_market_top_n(
        self,
        modal_id: int = 1,
        date1: Optional[str] = None,
        date2: Optional[str] = None
    ) -> Any: ...
    
    # 异动数据
    def movement_alerts(
        self,
        date1: str,
        type: int = 0,
        limit: int = 200,
        is_real: int = 1
    ) -> Any: ...
    
    # 监控数据
    def zdjk_get(
        self,
        date1: str,
        date2: Optional[str] = None
    ) -> Any: ...

    # AI Report
    def ai_report_list(
        self,
        type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Any: ...

    def ai_report_detail(self, post_id: int) -> Any: ...

    # Topic Table
    def topic_table_list(
        self,
        page: int = 1,
        limit: int = 20,
        brief: int = 1
    ) -> Any: ...

    def topic_table_detail(self, tid: int) -> Any: ...
    
    def topic_table_stocks(self, tid: int) -> Any: ...

    def topic_anchor_ranking(self, before: Optional[str] = None, days: int = 5) -> Optional[Dict[str, Any]]: ...
    
    def topic_kline(self, tid: int, start_date: Optional[str] = None) -> DataFrame: ...
    
