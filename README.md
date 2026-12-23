<p align="center">
  <h1 align="center">📈 zzshare</h1>
  <p align="center">
    <strong>A股量化数据接口 · 免费 · 开箱即用</strong>
  </p>
  <p align="center">
    <a href="#-快速开始">快速开始</a> •
    <a href="#-接口一览">接口一览</a> •
    <a href="#-使用示例">使用示例</a> •
    <a href="#-常见问题">FAQ</a>
  </p>
</p>

***

## ✨ 特性

- 🚀 **开箱即用** - 无需申请，安装即可使用
- 📅 **数据范围** - 行情数据2005年至今(20年+)，其他数据根据接口提供方数据为准。
- 📊 **丰富数据** - 行情数据、涨停复盘、龙虎榜、情绪指标、板块热度等 40+ 接口。
- 🔄 **兼容 某些接口** - 接口规范兼容某些接口,比如tushare等。
- ⚡ **实时数据** - 支持日线、分钟线、资金流向等盘中实时数据。
- 🐍 **类型提示** - 完整的 `.pyi` 类型文件，IDE 自动补全。
- 🏢 **财务基本面** - 提供估值数据、财务指标、利润表、资产负债表、现金流量表等 5 张核心财务大表（详见 [FUNDAMENTALS.md](FUNDAMENTALS.md)）。

***

## 📦 安装

**推荐安装方式（通过 PyPI）**：

```bash
# 基础安装
pip install zzshare
```

<details>
<summary><b>高级安装选项</b></summary>

如果你想体验最新的开发版本（可能包含未发布的特性）：

```bash
pip install git+https://github.com/zzquant/zzshare.git
```

或克隆后本地安装：

```bash
git clone https://github.com/zzquant/zzshare.git
cd zzshare
pip install -e .
```

</details>

## 更新

```bash
pip install zzshare --upgrade
```

***

## 🚀 快速开始

**使用 API Token 初始化：**

> 💡 **提示**：[可选,需要提高访问频率时使用] 接口 Token 可在官网个人资料页面 [点此免费获取](https://quant.zizizaizai.com/me/profile?tab=2&invite_code=E22541A0)。

```python
from zzshare.client import DataApi

# Token 可在官网个人资料页面免费获取,不传递则匿名使用(调用频率限制比较低)
api = DataApi(token='your_api_token_here')

# 获取日线行情
df = api.daily(ts_code='000001.SZ', start_date='20260302', end_date='20260331')
print(df)
```

### 请求配置与异常处理

请求失败会抛出异常；只有服务端明确成功且没有记录时，接口才返回空列表或空 DataFrame。旧代码如果依赖请求失败返回 `None`，需要改为捕获异常。批量查询中途失败也会抛出异常，不返回未完成的部分数据。

```python
import zzshare

try:
    with zzshare.pro_api(
        timeout=(5, 20),       # 连接超时5秒，读取超时20秒；也兼容 timeout=10
        max_retries=2,        # 最多重试2次，总计最多请求3次；0表示不重试
        backoff_factor=1,     # 退避等待1、2、4……秒
        max_backoff=15,       # 最大退避等待15秒
        total_timeout=45,     # 本次调用的请求与退避总预算，可省略
    ) as api:
        df = api.daily(ts_code="000001.SZ", trade_date="20261201")
        print(df.head())
except zzshare.ApiTimeoutError as exc:
    print("请求超时：", exc)
except zzshare.ApiAuthError as exc:
    print("鉴权失败，请检查Token：", exc)
except zzshare.ApiRateLimitError as exc:
    print("已达到请求频率限制：", exc)
except zzshare.ApiError as exc:
    print("获取数据失败：", exc)
```

同一个API实例复用HTTP连接；建议在循环外创建实例，重复调用后使用 `api.close()`，或使用上面的 `with` 自动关闭。自行传入 `session=requests.Session()` 时，SDK不会关闭外部Session，由调用方管理。并发线程建议分别持有API实例。

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `timeout` | `10` | 单次连接及读取超时，支持秒数或 `(connect, read)` 元组，须为正数 |
| `max_retries` | `3` | 首次请求之外的最多重试次数，须为非负整数 |
| `backoff_factor` | `2` | 指数退避的初始等待秒数，可设为0 |
| `max_backoff` | `30` | 最大重试等待秒数；若服务器要求的等待更长，直接抛出错误，不提前重试 |
| `total_timeout` | `None` | 请求及退避的总预算；未设置时不限制总预算 |
| `retry_statuses` | `(429, 500, 502, 503, 504)` | 可重试的HTTP状态，仅允许429和5xx；传空元组可关闭HTTP状态重试 |

连接错误、连接/读取超时及指定的临时HTTP错误会按配置重试；鉴权失败、参数错误、TLS验证失败、无效JSON和业务错误不重试。支持秒数及HTTP日期格式的 `Retry-After`，不会早于服务器要求的时间重试。

`total_timeout` 限制后续尝试和等待，并在收到响应时检查是否超出预算。底层Requests为阻塞IO，读取超时是无数据到达的等待时间，因此它不是能强制中断所有网络阶段的严格墙钟时限。该预算按每个HTTP调用计算，`stock_basic` 等内部多次请求的方法分别计算。

所有SDK请求异常都继承 `ApiError`：`ApiTimeoutError`、`ApiNetworkError`、`ApiHTTPError`、`ApiAuthError`、`ApiRateLimitError`、`ApiParameterError`、`ApiBusinessError`、`ApiResponseError`。HTTP错误提供 `status_code`，业务错误另提供 `code`；`ApiParameterError` 同时保持对 `ValueError` 的兼容。

**更多示例：**

```python
# 查询全市场股票列表（SS/KSH/SZ/GEM/BJ）
stock_list = api.stock_basic(exchange='',fields='ts_code,name,exchange')



# 获取今日涨停热门板块
hot = api.uplimit_hot(date1='20250205')

# 获取龙虎榜
lhb = api.lhb_list(date1='20250205')

# 获取同花顺热度 Top 100
ths_top = api.ths_hot_top(date1='20250205', top_n=100)

# 获取交易日历
days = api.trade_days(days=30)

# tushare 兼容：获取股票列表
basic = api.stock_basic(exchange='SSE', list_status='L', fields='ts_code,symbol,name,exchange,list_status')
```

***

## 📊 接口一览

### 核心接口 (已实现)

| 分类 | 核心接口 | 功能描述 |
| :--- | :--- | :--- |
| **基础行情** | `daily`, `stk_mins`, `rt_k` | 历史日K、分钟K、实时快照（支持复权） |
| **基础数据** | `stock_basic`, `trade_days`, `stock_info` | 股票列表、交易日历、个股板块等扩展信息 |
| **涨停复盘** | `uplimit_hot`, `uplimit_stocks`, `stock_uplimit_reason` | 涨停梯队、热门板块、个股涨停原因 |
| **龙虎榜单** | `lhb_list`, `lhb_detail`, `lhb_stock_history` | 龙虎榜列表、个股详情、席位交易历史 |
| **情绪热度** | `market_sentiment`, `sentiment_trend`, `ths_hot_top` | 市场情绪指标、情绪趋势、同花顺热度 |
| **板块分析** | `plates_list`, `plates_rank` | 行业/概念板块列表、排名、热门成分股 |
| **财务基本面** | `finance_valuation`, `finance_indicator`, `finance_pit`, `finance_range`, `finance_stock`, `finance_latest` 等 | 5 大核心表 + PIT/区间/单股/最新 4 种高级查询（详见 [FUNDAMENTALS.md](FUNDAMENTALS.md)） |

> 💡 共计 **40+** 个已实现接口，完整列表见下方。

***

## 📖 使用示例

### 股票基础信息（兼容）

```python
# 获取上交所在市股票（默认 list_status='L'）
df_sse = api.stock_basic(
    exchange='SSE',
    list_status='L',
    fields='ts_code,symbol,name,exchange,list_status'
)

# exchange 为空时默认查询全市场（SS/KSH/SZ/GEM/BJ）
df_all_default = api.stock_basic(
    exchange='',
    list_status='L',
    fields='ts_code,symbol,name,exchange,list_status'
)

# 获取科创板股票（扩展市场）
df_ksh = api.stock_basic(
    exchange='KSH',
    fields='ts_code,symbol,name,market,exchange'
)

# 获取全市场（含主板/科创板/创业板/北交所）
df_all = api.stock_basic(
    exchange='ALL',
    list_status='L',
    fields='ts_code,symbol,name,market,exchange,list_status'
)

```

`stock_basic` 的 `exchange` 支持以下取值（大小写不敏感）：

- `SSE` 或 `SH` 或 `SS`：上海证券交易所（主板）
- `KSH` 或 `STAR`：上海科创板
- `SZSE` 或 `SZ`：深圳证券交易所（主板）
- `BSE` 或 `BJ`：北京证券交易所
- `GEM`：创业板（当前后端按独立市场维度提供）
- `ALL`：全市场（SS/KSH/SZ/GEM/BJ）

`stock_basic` 的 `list_status` 支持：

- `L`：上市
- `D`：退市
- `P`：上市暂停（当前返回空表，但保留 tushare 兼容字段）

### 历史日线行情（兼容）

- **数据范围**：支持 A 股历史日线行情（2005年至今）及全市场单日快照。
- **分页限制**：单只股票单次请求最多返回 **1000 条**；获取更多历史数据需配合 `offset` 参数, 分页获取。全市场数据一次最多 **10000 条**,一般传递6000就可以获取全市场当日数据。
- **日期跨度**：单只股票日线区间的结束日期减开始日期最多为 **1500 个自然日**，超限请按日期分段查询。省略结束日期时按当天计算。API 返回 HTTP 422，SDK 抛出 `ValueError` 子类并说明限制；`limit/offset` 在合法请求区间内分页。
- **Agent 输出预算**：MCP 和 CLI 的展示结果受行数及字符预算限制。使用结构化输出时检查 `metadata.output_truncated`。

```python
# 获取单只股票的日线数据（指定日期范围）,1000条以内,超过使用分页方式.
df = api.daily( ts_code='600871.SH', start_date='20260201', end_date='20260203')
# 获取单只股票的日线数据（指定日期范围）,分页获取. 比如: 每次获取100条,获取三页.
df = api.daily( ts_code='600871.SH', start_date='20250101', end_date='20260423' , offset=0, limit=100)
df = api.daily( ts_code='600871.SH', start_date='20250101', end_date='20260423' , offset=100, limit=100)
df = api.daily( ts_code='600871.SH', start_date='20250101', end_date='20260423' , offset=200, limit=100)


# 获取单只股票的日线数据（指定单个交易日）
df = api.daily(ts_code='600871.SH', trade_date='20260203')

# 获取全市场某交易日的所有股票数据（分页取10条）
df = api.daily(trade_date='20260203',offset=0,limit=10)
# 获取全市场某交易日的所有股票数据（一次获取全部 limit=6000)
df = api.daily(trade_date='20260203', limit=6000)

# 指定返回字段
df = api.daily(
    ts_code='600871.SH',
    start_date='20260201',
    end_date='20260203',
    fields='ts_code,trade_date,open,high,low,close,pct_chg,vol,amount'
)

# 使用复权参数（adj='qfq' 前复权，adj='hfq' 后复权）
df = api.daily(
    ts_code='600871.SH',
    start_date='20260101',
    end_date='20260203',
    adj='qfq'
)


```

`daily` 接口返回的字段说明：

| 字段名 | 说明 |
| :--- | :--- |
| `ts_code` | 股票代码（格式：600871.SH） |
| `trade_date` | 交易日期（格式：20260203） |
| `open` | 开盘价 |
| `high` | 最高价 |
| `low` | 最低价 |
| `close` | 收盘价 |
| `pre_close` | 昨收价 |
| `change` | 涨跌额 |
| `pct_chg` | 涨跌幅（%） |
| `vol` | 成交量（股） |
| `amount` | 成交额（元） |

`daily` 接口参数说明：

- `ts_code`：股票代码，格式如 `600871.SH` 或 `000001.SZ`。为空时查询全市场数据
- `trade_date`：交易日期，格式如 `20260203`。当 `ts_code` 为空时必填
- `start_date`：起始日期，格式如 `20260201`
- `end_date`：结束日期，格式如 `20260203`
- `limit`：返回记录数。单股查询上限 1000（默认 1000），全市场查询建议 1-6000
- `offset`：偏移量，配合 `limit` 实现分页。例如：每页100条，则第二页可设置 `offset=100, limit=100`, 第三页可设置 `offset=200, limit=100`
- `fields`：指定返回字段，如 `ts_code,trade_date,close,pct_chg`。传入 `'all'` 可返回全量 18 个字段
- `adj`：复权类型：`qfq` 前复权，`hfq` 后复权，默认不复权
- `export_all`：设为 `True` 时直接开启全量字段模式

> ✨ **全量字段模式说明**：
>
> 为了最大化兼容，默认仅返回上表的 11 种核心字段。
> 但如果您传入 `fields='all'` 或 `export_all=True` 参数，接口将返回 **全部 18 个字段**，以供高阶量化计算所需（需要注意：全量模式下底层原生的 `volume`/`turnover`/`quote_rate` 名字会直接替代缩写版的 `vol`/`amount`/`pct_chg`）。全量模式补充的特殊字段如下：
>
> - `factor`：复权因子
> - `avg_price`：日内均价
> - `high_limit` / `low_limit`：涨停价 / 跌停价
> - `turnover_rate`：换手率
> - `amp_rate`：振幅
> - `is_paused` / `is_st`：是否停牌 / 是否 ST

### 实时日线（兼容）

- 数据说明：实时获取 A 股快照数据，支持单支、多代码并发以及通配符筛选全市场。
- **注意**：本接口需要token才能使用, 限制20次/分钟,token在官网个人资料页面获取(<https://quant.zizizaizai.com/me/profile>)

```python
# 获取单只股票的实时快照
df = api.rt_k(ts_code='600000.SH')

# 并发获取多只股票的实时快照（使用逗号分隔）
df = api.rt_k(ts_code='600000.SH,000001.SZ')


# 支持通配符：一次性过滤获取所有沪市实时快照
df = api.rt_k(ts_code='60*.SH,68*.SH')
# 支持通配符：一次性过滤获取所有沪市主板实时快照
df = api.rt_k(ts_code='60*.SH')
# 支持通配符：一次性过滤获取所有科创板实时快照
df = api.rt_k(ts_code='68*.SH')

# 支持通配符：一次性过滤获取所有深市实时快照
df = api.rt_k(ts_code='0*.SZ,3*.SZ')
# 支持通配符：一次性过滤获取所有深市主板实时快照
df = api.rt_k(ts_code='0*.SZ')
# 支持通配符：一次性过滤获取所有创业板实时快照
df = api.rt_k(ts_code='3*.SZ')

# 支持通配符：一次性过滤获取所有北交所实时快照
df = api.rt_k(ts_code='9*.BJ')

#支持通配符：获取今日开盘以来全市场所有股票实时日线（不建议一次提取全市场，分批提取更快）
df = api.rt_k(ts_code='3*.SZ,0*.SZ,6*.SH,9*.BJ')

# 获取底层全量字段视图（如换手率、涨跌幅、总市值、涨跌停价、竞价成交价、竞价成交量、竞价成交额、多档买盘数据、多档卖盘数据、滚动市盈率、滚动每股收益 等高级指标）
df = api.rt_k(ts_code='000001.SZ', fields='all')
```

`rt_k` 接口默认返回的底层兼容 14 字段说明：

| 字段名 | 说明 |
| :--- | :--- |
| `ts_code` | 股票代码 |
| `name` | 股票名称 |
| `pre_close` | 昨收价 |
| `high` | 最高价 |
| `open` | 开盘价 |
| `low` | 最低价 |
| `close` | 现价/实时收盘价 |
| `vol` | 成交量（股） |
| `amount` | 成交金额（元） |
| `num` | 成交笔数（若源不支持则返回 0） |
| `ask_price1` | 卖一价 |
| `ask_volume1` | 卖一量 |
| `bid_price1` | 买一价 |
| `bid_volume1` | 买一量 |

> 🚀 **增强模式说明**：
> 当指定了 `fields='all'`，接口将会在此基础上补充透传以下高级量化数据（收到数据后，内置会自动将其转为 `float/int` 类型）：
>
> - **行情涨势**：`quote_rate`（涨跌幅）、`turnover_rate`（换手率）、`min5_chgpct`（5分钟涨跌幅）
> - **市值与限额**：`high_limit` / `low_limit`（涨跌停价）、`market_value` / `circulation_value`（总市值 / 流通市值）
> - **集合竞价**：`auction_px`（竞价成交价）、`auction_vol`（竞价成交量）、`auction_val`（竞价成交额）
> - **切片盘口**：`bid_grp`（多档买盘数据）、`offer_grp`（多档卖盘数据）
> - **财务估值**：`ttm_pe_rate`（滚动市盈率）、`eps_ttm`（滚动每股收益）

### 分钟K线（兼容）

区间查询日期跨度上限按 `1min/5min/15min/30min/60min` 分别为 **60/180/365/365/730 个自然日**，超限明确报错，请按日期分段查询。单次区间查询仍最多返回最近 1000 根。`amount` 单位为元，按每根 K 线保留两位小数；各周期独立舍入，汇总时仍可能存在分级尾差。

```python
# 获取某日1分钟K线
df = api.stk_mins(
    ts_code='000001',
    trade_time='20250403',
    freq='1min'
)

# 获取某日5分钟K线
df = api.stk_mins(
    ts_code='600000.SH',
    trade_time='20250403',
    freq='5min'
)

# 按时间区间查询
df = api.stk_mins(
    ts_code='000001',
    start_time='20250403 09:30:00',
    end_time='20250403 10:00:00',
    freq='1min'
)

# 指定时间点查询（以该时间点为截止时间获取历史记录）
df = api.stk_mins(
    ts_code='000001',
    trade_time='2025-04-03 14:30:00',
    freq='1min'
)
```

`stk_mins` 接口返回的字段说明：

| 字段名 | 说明 |
| :--- | :--- |
| `ts_code` | 股票代码（格式：600871.SH） |
| `trade_time` | 交易时间（格式：202504031430） |
| `open` | 开盘价 |
| `high` | 最高价 |
| `low` | 最低价 |
| `close` | 收盘价 |
| `vol` | 成交量（股） |
| `amount` | 成交额（元） |

- **注意**：本接口在未配置 Token 的情况下，访问频率（30次/分钟）。如需更高频次调用，请配置您的 SDK Token。

`stk_mins` 接口参数说明：

- `ts_code`：股票代码，格式如 `600871.SH` 或 `000001.SZ`（必填）
- `freq`：行情频率，支持 `1min`/`5min`/`15min`/`30min`/`60min`，默认 `1min`
- `trade_time`：交易时间，格式如 `20250403` 或 `2025-04-03 14:30:00`
- `start_time`：开始时间，格式如 `20250403 09:30:00`
- `end_time`：结束时间，格式如 `20250403 15:00:00`

**查询方式说明**：

1. **按单日查询**：传入 `trade_time='20250403'`，返回该日全天数据
2. **按时间区间查询**：传入 `start_time` 和 `end_time`，返回区间内数据
3. **按时间点查询**：传入 `trade_time='2025-04-03 14:30:00'`，以该时间点为截止时间获取历史记录

### 涨停复盘

```python
import pandas as pd

# 获取某日涨停热门板块
hot = api.uplimit_hot(date1='20250205')

# 获取某日全部涨停股票记录列表（返回 list，排除炸板和未涨停记录）
stocks = api.uplimit_stocks(date1='20250205')
# 可选筛选：up_limit_desc='2连板'，up_limit_type='自'（封板类型）
# 转换为 DataFrame 后可使用 head()
if stocks is not None:
    print(pd.DataFrame(stocks).head())

# 获取个股涨停原因
reason = api.stock_uplimit_reason(stock_code='000001', date='20250205')
```

### 涨幅梯队

```powershell
zzshare-cli --format json pct_tier --date1 2026-11-13 --days 30
zzshare-cli --format json pct_tier_ladder --end_date 2026-11-13 --window_days 30 --display_days 12 --tier_type up
```

区间梯队按一个基准日返回累计涨跌幅分组；涨幅天梯按多个交易日返回同口径分组，最新日期在前。统计窗口支持 10/20/30，默认 10。天梯展示 1–60 个交易日，默认 12；方向支持 up/down/all，默认 up。日期使用 YYYY-MM-DD，可省略。Python 中可直接调用 zzshare.pct_tier 和 zzshare.pct_tier_ladder，保留接口原始分组结构。

### 龙虎榜

```python
# 获取龙虎榜列表
lhb = api.lhb_list(date1='20250205')

# 获取龙虎榜详情
detail = api.lhb_detail(date1='20250205', stock_code='000001')

# 获取个股龙虎榜历史
history = api.lhb_stock_history(stock_code='000001')
```

### 板块数据

```python
# 获取板块列表 (17=题材, 15=概念, 14=行业)[建议使用某一天的板块排名(plates_rank)来获取板块列表]
plates = api.plates_list(plate_type=17)

# 获取板块排名 (plate_type: 17=题材, 15=概念, 14=行业)
rank = api.plates_rank(plate_type=17, date1='20250205', limit=20)

# 获取板块成分股(按照板块个股人气排名)
stocks = api.market_plate_stocks(plate_type=17, plate_code='801660', date1='20260416', limit=5)

# 获取指定板块的日线行情数据（例如同花顺全A，代码 883957，主要用来查看全市场成交量）
plate_kline = api.plate_kline(b_code="883957", date1="20240101", date2="20260428")
```

#### 同花顺行业、概念与历史成分股

使用 `zzshare >= 0.4.18`。同花顺行业支持一级、二级、三级分类，概念支持历史成份股及调入调出记录；原有板块类型中，`24` 为同花顺行业，`25` 为同花顺概念。

```python
import zzshare

api = zzshare.pro_api()

# 查询某个交易日的二级行业列表；level 可取 1、2、3，省略则返回全部层级
industries = api.ths_boards(kind="industry", level=2, date="2026-11-30")

# 查询概念列表；省略 date 时取最近已同步的完整交易日
concepts = api.ths_boards(kind="concept")

# 查询某个交易日的行业成份股；code 可从行业列表的 plate_code 取得
members = api.ths_board_members(
    kind="industry", code="881271", date="2026-11-30"
)
print(members["items"])

# 查询截至指定日期的概念成员调入、调出记录，包含已调出成员及重新调入的多段记录
history = api.ths_board_members(
    kind="concept", code="885284", date="2026-11-30", history=True
)

# 反查个股截至指定日期的行业归属历史；kind="concept" 可查概念归属
stock_boards = api.ths_stock_boards(
    stock_code="600519.SH", kind="industry", date="2026-11-30", history=True
)

# 查看已同步日期范围、实际源成员数据起点及区间规则
coverage = api.ths_boards_coverage()

# 查询同花顺概念板块未复权日K线（支持 6 位代码或带 .TI 后缀）
concept_kline = api.ths_concept_kline(b_code="885311", date1="2026-01-01", date2="2026-12-23")

# 查询支持日K线的常规指数列表（可按 exchange='SH' 或 'SZ' 筛选）
indices = api.index_list(exchange="SH")

# 查询指定指数日K线（如上证指数 000001.SH、创业板指 399006.SZ）
idx_df = api.index_daily(ts_code="000001.SH", start_date="20260101", end_date="20261223")
```

列表及成员接口返回字典，包含 `date`、`items`、`coverage`；覆盖范围接口直接返回覆盖信息字典。日期使用 `YYYY-MM-DD`，指定日期须为已完整同步的交易日。

成员记录的有效区间为 `[time_in, time_out)`：调入日包含，调出日不包含；`time_out=None` 表示截至查询日仍有效。历史查询隐藏查询日之后的调出日期。板块代码通常使用六位指数代码，无关联指数的行业使用T分类代码；行业成员查询也接受T分类代码。

初始批次的 `time_in=2005-01-01` 是业务基线，不表示源数据完整覆盖到2005年。每个板块实际可查询的成员起点通过 `membership_coverage_start` 返回，查询缺失的早期成员数据会明确报错。

### 情绪指标

```python
# 获取市场情绪K线
sentiment = api.market_sentiment(date1='20250101', date2='20250205')

# 获取情绪趋势
trend = api.sentiment_trend(model=1, date1='20250205')

```

***

## 📚 完整接口列表

<details>
<summary><b>点击展开全部接口</b></summary>

### 基础数据

| 方法名           | 描述                          | 参数                                                              |
| :------------ | :-------------------------- | :-------------------------------------------------------------- |
| `trade_days`  | 交易日历                        | `day_start`, `day_end`, `days`                                  |
| `stock_basic` | 股票基础信息,各个市场股票列表（tushare 兼容） | `ts_code`, `exchange`, `list_status(L/D/P)`, `is_hs`, `fields`, `name` |

`stock_basic.exchange` 说明：

- `SSE/SH/SS` = 上交所
- `KSH/STAR` = 科创板
- `SZSE/SZ` = 深交所
- `BSE/BJ` = 北交所
- `GEM` = 创业板
- `ALL` = 全市场（SS/KSH/SZ/GEM/BJ）

### 复盘数据

| 方法名                          | 描述     | 参数                                    |
| :--------------------------- | :----- | :------------------------------------ |
| `uplimit_hot`                | 涨停热门板块 | `date1`, `board`                      |
| `uplimit_stocks`             | 全部涨停股票列表（支持可选筛选） | `date1`, `up_limit_desc`, `up_limit_type` |
| `review_uplimit_reason`      | 涨停原因复盘 | `date1`, `group`, `page`, `page_size` |
| `review_uplimit_hot_open`    | 涨停热门   | `date1`, `date2`, `board`, `limit`    |
| `review_uplimit_reason_open` | 涨停原因   | `date1`                               |

### 情绪数据

| 方法名                        | 描述     | 参数                        |
| :------------------------- | :----- | :------------------------ |
| `market_sentiment`         | 市场情绪K线 | `date1`, `date2`          |
| `market_hot_sentiment`     | 热门情绪K线 | `date1`, `date2`          |
| `market_style`             | 市场风格择时 | `date1`                   |
| `open_sentiment_data`      | 情绪数据   | `date1`, `date2`          |
| `sentiment_market_hot_day` | 当日市场热度 | `date`                    |
| `sentiment_trend`          | 情绪趋势   | `model`, `date1`          |
| `sentiment_trend_range`    | 情绪趋势区间 | `model`, `date1`, `date2` |
| `updown_distribution`      | 涨跌分布   | `date1`                   |
| `uplimit_trend`            | 涨停趋势   | `date1`                   |
| `sentiment_hot_day`        | 日度市场热度 | `index`, `st`             |
| `sentiment_bull_data`      | 牛熊情绪   | `date1`, `date2`          |

### 板块数据

| 方法名                   | 描述      | 参数                                                 |
| :-------------------- | :------ | :------------------------------------------------- |
| `plates_rank`         | 板块排名    | `plate_type`, `date1`, `limit`                     |
| `market_plate_stocks` | 板块成分股排行 | `plate_code`, `date1`, `is_real`, `limit`          |
| `plates_list`         | 板块列表    | `plate_type`                                       |
| `plates_trend`        | 板块趋势    | `plate_type`, `plate_code`, `day_start`, `day_end` |
| `plates_stocks`       | 板块成分股   | `plate_type`, `plate_code`, `date`                 |
| `ths_boards` | 同花顺行业、概念列表 | `kind`, `level`, `date` |
| `ths_board_members` | 同花顺板块成份股及调入调出历史 | `kind`, `code`, `date`, `history` |
| `ths_stock_boards` | 个股同花顺行业、概念归属 | `stock_code`, `kind`, `date`, `history` |
| `ths_boards_coverage` | 同花顺板块同步覆盖范围 | 无 |

### K线数据

| 方法名       | 描述                     | 参数                                                                                              | 返回        |
| :-------- | :--------------------- | :---------------------------------------------------------------------------------------- | :-------- |
| `daily`   | 日线行情（tushare 兼容）   | `ts_code`, `trade_date`, `start_date`, `end_date`, `offset`, `limit`, `fields`, `adj`                          | DataFrame |
| `stk_mins` | 分钟K线（tushare 兼容） | `ts_code`, `freq`, `trade_time`, `start_time`, `end_time`                                                | DataFrame |
| `plate_kline` | 指定板块日线行情(如同花顺全A) | `b_code`, `date1`, `date2`                                                | DataFrame |
| `index_list` | 支持日线查询的指数列表 | `exchange`                                                                | List[Dict] |
| `index_daily` | 指定指数日线行情(如 `000001.SH`) | `ts_code`, `start_date`, `end_date`, `limit`                              | DataFrame |
| `ths_concept_kline` | 同花顺概念未复权日线行情 | `b_code`, `date1`, `date2`, `limit`                                       | DataFrame |

### 热度数据

| 方法名             | 描述      | 参数               |
| :-------------- | :------ | :--------------- |
| `ths_hot_top`   | 同花顺热度排行 | `date1`, `top_n` |
| `stock_ths_hot` | 个股同花顺热度 | `code`, `date1`  |

### 个股数据

| 方法名                            | 描述   | 参数                               |
| :----------------------------- | :--- | :------------------------------- |
| `stock_uplimit_reason`         | 涨停原因 | `stock_code`, `date`             |
| `stock_uplimit_reason_history` | 涨停历史 | `stock_code`, `page`, `pageSize` |
| `stock_info`                   | `info_type=1` 查同花顺行业及概念，`info_type=12` 查开盘啦板块 | `stock_id`, `info_type` |
| `stock_moneyflow`              | 资金流向 | `stock_id`, `m_type`             |

```python
classification = api.stock_info(stock_id="600519.SH", info_type=1)
industries = classification["industry"]["items"]
concepts = classification["concept"]["items"]

result = api.stock_info(stock_id="600519.SH", info_type=12)
boards = result.get("ListJX") or result.get("List") or []
```

`info_type=1` 返回最近完整同步快照的同花顺分类。`industry` 和 `concept` 各自包含 `date`、`items` 和 `coverage`。查询指定日期或历史调入调出记录请用 `ths_stock_boards()`。

`info_type=12` 保留开盘啦响应结构，`List` 为空时也可能在 `ListJX` 中有数据。上游返回非零错误码时，SDK 抛出 `ApiBusinessError`，原始错误码保存在异常的 `code` 中。

### 龙虎榜

| 方法名                  | 描述      | 参数                                                           |
| :------------------- | :------ | :----------------------------------------------------------- |
| `lhb_list`           | 龙虎榜列表   | `date1`                                                      |
| `lhb_detail`         | 龙虎榜详情   | `date1`, `stock_code`                                        |
| `lhb_stock_history`  | 个股龙虎榜历史 | `stock_code`, `trader_name`                                  |
| `lhb_trader_history` | 席位交易历史  | `trader_name`, `trader_id`, `stock_code`, `page`, `per_page` |

### 题材库数据

| 方法名 | 描述 | 参数 |
| :--- | :--- | :--- |
| `topic_table_list` | 获取题材库表格列表 | `page`, `limit`, `brief` |
| `topic_table_detail` | 获取题材库表格详情 | `tid` |
| `topic_table_stocks` | 获取题材下个股列表 | `tid` |
| `topic_kline` | 获取题材合成指数K线 | `tid`, `start_date` |
| `topic_anchor_ranking` | 获取主线轮动排名及完整锚点股，需有效题材 VIP 或管理员权限 | `before`, `days` |

设置 `ZZSHARE_TOKEN` 为题材 VIP 账号或管理员账号的 SDK Key。观察日 `before` 格式为 `YYYY-MM-DD`，默认北京时间当天。参数 `days` 取 1 至 10，默认 5。

```python
import zzshare

pro = zzshare.pro_api()
result = pro.topic_anchor_ranking(before="2026-12-01", days=5)
```

返回的 `days` 按交易日降序排列，每日的 `topics` 包含排名和各题材的 `anchors`。

```bash
zzshare-cli --format json topic_anchor_ranking --before 2026-12-01 --days 5
```

### 实时数据

| 方法名           | 描述     | 参数                                 |
| :------------ | :----- | :--------------------------------- |
| `market_mf`   | 资金流向分钟 | `stock`, `date`, `wm`, `default_v` |

### 其他

| 方法名                      | 描述       | 参数                                  |
| :----------------------- | :------- | :---------------------------------- |
| `uplimit_market_value`   | 涨停市值统计   | `date1`, `date2`                    |
| `sentiment_market_top_n` | 市场TopN情绪 | `modal_id`, `date1`, `date2`        |
| `movement_alerts`        | 异动数据     | `date1`, `type`, `limit`, `is_real` |
| `zdjk_get`               | 监控数据     | `date1`, `date2`                    |

</details>

***

### 🏢 财务基本面数据 (Fundamentals)

`zzshare` 支持查询 5 张常用的基本面和财务数据表。数据均自动转换为标准的 **pandas DataFrame** 结构，方便进行量化分析。

- **详细字段说明**：关于每个接口的详细定义及包含的列字段，请参阅独立的详细介绍文档 [FUNDAMENTALS.md](FUNDAMENTALS.md)。

```python
# 查询日频估值数据（如 2024-12-31）
df_val = api.finance_valuation("2024-12-31")

# 查询季频财务指标数据（支持 '2024q4' 或 '2024-12-31' 报告期底格式）
df_ind = api.finance_indicator("2024q4")

# 查询利润表
df_inc = api.finance_income("2024q4")

# 查询资产负债表
df_bal = api.finance_balance("2024q4")

# 查询现金流量表
df_cf = api.finance_cash_flow("2024q4")

# ============================================================
# Advanced Queries (Backtest Core)
# ============================================================

# PIT 按观察日筛选，季频表可纳入观察日当天披露的记录
df_pit = api.finance_pit(table="indicator", trade_date="2024-06-03")

# Date range: batch pull across a date range (descending)
df_range = api.finance_range(table="valuation", start_date="2024-01-01", end_date="2024-12-31")

# Single stock: full financial history for one stock
df_stock = api.finance_stock(table="balance", code="600519.SH")

# Latest snapshot: newest available data
df_latest = api.finance_latest(table="valuation")
```

### Advanced Query Methods

| Method | Description | Parameters | Use Case |
| :--- | :--- | :--- | :--- |
| `finance_pit` | Point-in-time query | `table`, `trade_date`, `codes`, `source` | 构建按披露日筛选的历史快照。盘中回测还需核对公告时间，复现历史研究时还需考虑财报重述。 |
| `finance_range` | Date range query | `table`, `start_date`, `end_date`, `codes`, `source`, `limit` | Panel data construction, batch pulls |
| `finance_stock` | Single stock history | `table`, `code`, `start_date`, `end_date`, `source`, `limit` | Deep single-stock analysis |
| `finance_latest` | Latest data snapshot | `table`, `codes`, `source` | Stock screening, real-time snapshot |

> `table` param supports: `valuation` / `indicator` / `income` / `balance` / `cash_flow`


***

## 🔧 通用查询

使用 `query` 方法可以调用任意自定义接口：

```python
result = api.query('your/custom/path', params={'key': 'value'})
```

***

# ✅ 安装 AI Agent (MCP) 扩展支持

```bash
pip install "zzshare[mcp]"

```

***

## 🤖 For AI Agents & LLMs (MCP 全球服务)

`zzshare` 原生支持 **Model Context Protocol (MCP)**。我们精心调优了其在 LLM 上下文环境中的表现，通过 Token 防御与动态 Schema 给大模型带来最佳的零代码获取量化数据体验。

如果你是一名在 **Claude Desktop, Cursor, Zed** 等支持 MCP 协议的软件中的开发者，只需在相关配置中添加如下配置，即可解锁数十个股市查询能力（向 AI 提问如：“今日涨停榜分析” 或 “打印 600519 最近一周走势”）：

**适用于 Claude Desktop 的配置 (`claude_desktop_config.json`)**:

```json
{
  "mcpServers": {
    "zzshare-quant": {
      "command": "zzshare-mcp",
      "args": [],
      "env": {
        "ZZSHARE_TOKEN": "YOUR_API_TOKEN_HERE"
      }
    }
  }
}
```

如果你是在终端构建 AI 智能体（如 GStack Agent / OpenCode），可直接使用我们提供的 `zzshare-cli` 控制台工具进行快速提数。

***

### 查询 SDK 权益、用量和剩余额度

配置 `ZZSHARE_TOKEN` 后，可使用同一个 SDK Key 查询当前账户。以下方法需要服务端支持对应接口。

```python
import zzshare

with zzshare.pro_api() as api:
    points = api.user_points()
    entitlements = api.sdk_entitlements()
```

`user_points()` 返回积分和接口限额表。`sdk_entitlements()` 同时返回有效订阅、当日用量和按限频项列出的剩余额度。窗口的 `remaining` 是查询时的快照，普通分钟额度由同源 IP 共享。无日/月配额时对应字段为 `null`。

### AI Agent / MCP 支持

MCP与CLI共用接口参数契约，提供必填项、类型、枚举及日期说明。Agent结果使用 `ok/data/metadata/error`，MCP失败同时标记 `isError`；默认关闭自动重试，披露请求次数、覆盖范围和输出截断状态。

```bash
zzshare-cli schema ths_board_members
zzshare-cli --agent market_plate_stocks --plate_type 17 --plate_code 801660 --date1 20260817 --is_real 0 --limit 5
```

安装、MCP配置、错误处理、数据单位及覆盖边界详见 [AI Agent使用指南](AGENT_GUIDE.md)。本节功能从0.4.19起提供。升级注意：请求失败改为抛出异常，MCP改为结构化结果；旧代码请参阅“请求配置与异常处理”中的示例适配。

## 💡 AI Agent 使用秘籍 (Pro Tips)

为了让大模型更好地为您提供量化分析建议，我们建议在提示词中加入以下技巧：

### 1. 自动处理非交易日 (Self-Correction)

`zzshare` 内置了**大模型私语 (Secret Prompting)**。当模型查询的数据返回为空时（通常因为当天是周六日或节假日），系统会自动提示模型：“*数据为空，请核实是否为交易日*”。
> **推荐 Prompt**: "如果数据返回为空，请先调用 `trade_days` 检查最近的开盘日期，并以此自动调整查询范围。"

### 2. 语义化工具发现

所有的接口都已配备了**语义化描述**。模型可以清晰地分辨什么是“龙虎榜席位分析”，什么是“市场情绪分布”。
> **示例指令**: "分析一下今天全市场的涨跌停分布，并列出排名前三的热点板块及其领涨股。"

### 3. Token 防御机制

MCP 和 CLI 的 Agent 模式按行数和字符预算限制输出。若 `metadata.output_truncated=true`，可缩小日期范围或分批查询。CLI 也支持用 `--output` 保存本次接口实际返回的数据。

***

## 数据口径与研究复现

| 查询场景 | 需要核对的内容 |
| --- | --- |
| 日线区间 | 单股区间最多跨 1500 个自然日，每次最多返回 1000 条。长历史先按日期分段，再在每段内翻页。以 `ts_code + trade_date` 检查重复和缺口，结合交易日历、上市状态和停牌记录判断原因。 |
| 分钟线 | 按周期选取查询窗口。即使日期跨度合法，区间查询仍最多返回最近 1000 根。做完整区间统计时按交易时段分批拉取。带时间的 `trade_time` 用作截止点，建议写为 `2025-04-03 14:30:00`。 |
| 历史板块排名 | Python SDK 的 `market_plate_stocks` 默认附加当前行情。历史研究显式传 `is_real=0`，并用观察日对应的成份股。 |
| 同花顺成员历史 | 使用返回的 `date` 和 `membership_coverage_start` 判断有效日期。调入日计入，调出日从有效区间排除。 |
| 财务回测 | 区分报告期 `statDate` 和披露日 `pubDate`。季频 PIT 会纳入观察日当天披露的记录。盘中回测需要公告时间或更保守的截止日。 |

记录请求参数、提取时间、数据源及复权口径。接口成功、返回条数少于上限、结果未触发展示截断，都只能说明本次请求的返回情况。涉及整段统计时，还需要核对实际数据范围及缺口。

```python
import zzshare

with zzshare.pro_api() as api:
    stocks = api.market_plate_stocks(
        plate_type=17, plate_code="801660", date1="20260416", is_real=0, limit=5
    )
    print(stocks)
```

进一步了解财务字段和 PIT 的版本边界，见 [财务基本面指南](FUNDAMENTALS.md)。Agent 的参数发现、错误和输出契约见 [AI Agent 使用指南](AGENT_GUIDE.md) 及 [SKILL.md](SKILL.md)。升级行为见 [更新记录](CHANGELOG.md)。

***

## ❓ 常见问题

<details>
<summary><b>Q: 需要申请 Token 吗？</b></summary>
大部分不需要，但是为了保障接口稳定性，zzshare 部分接口需要 API Token。
您可以在 [个人中心](https://api.zizizaizai.com/user/profile) 免费获取初始 Token。

</details>

<details>
<summary><b>Q: 数据更新频率？</b></summary>

- 日线数据：每日收盘后更新
- 涨停/龙虎榜：每日收盘后更新
- 实时数据：盘中实时

</details>

<details>
<summary><b>Q: 支持哪些 Python 版本？</b></summary>

Python 3.8+

</details>

***

## 📄 License

MIT License

***

<p align="center">
  ⭐ 如果这个项目对你有帮助，请给它一个 Star！
</p>
