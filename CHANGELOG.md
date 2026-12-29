# 更新记录

## 0.4.25（2026-12-29）

- 优化 `rt_k()` 带宽占用：默认按需透传 `fields`（仅请求 14 个基础字段，不再多拉后本地丢弃），单次全市场包体进一步缩减约 37%；显式传 `fields="all"` 仍返回全量 28 字段，同时支持 `basic`/`lite` 及自定义字段列表。
- 为 `rt_k()` 新增客户端 `ETag` / `If-None-Match`（HTTP `304`）缓存支持，20 秒快照窗口内重复轮询零字节返回，大幅节省带宽且不消耗服务端全市场限频额度。

## 0.4.24（2026-12-23）

- 新增 `index_list()` 查询支持日线行情的常规指数代码列表（含交易所与日期覆盖范围，支持按 `exchange` 筛选）。
- 新增 `index_daily()` 查询指定指数的日线行情数据（如 `000001.SH`、`399006.SZ`），返回 DataFrame。
- 新增 `ths_concept_kline()` 查询同花顺概念板块的未复权日线行情数据（支持 6 位概念代码或 `.TI` 后缀），返回 DataFrame。

## 0.4.23（2026-12-19）

- `stock_info(info_type=1)` 返回同花顺行业和概念分类及各自的快照日期和覆盖信息。`info_type=12` 继续查询开盘啦板块，并在文档中补充 `ListJX` 示例。其他类型收到上游非零错误码时抛出 `ApiBusinessError` 并保留错误码。见 [Issue #1](https://github.com/zzquant/zzshare/issues/1)。

## 0.4.22（2026-12-19）

- 新增 `user_points()` 和 `sdk_entitlements()`。使用 SDK Key 查询当前账户积分、有效订阅、当日用量和剩余额度，Python、CLI 和 MCP 均可调用。见 [Issue #12](https://github.com/zzquant/zzshare/issues/12)。

## 0.4.20（2026-12-06）

- 修复 CLI 和 MCP 日线工具将旧参数 `code` 误列为必填的问题。单股查询使用 `ts_code`，全市场查询只传 `trade_date`。工具拒绝旧参数 `code`、`date1` 和 `date2`。见 [Issue #11](https://github.com/zzquant/zzshare/issues/11)。

## 0.4.19（2026-12-02）

### 升级须知

- SDK原有方法、参数和成功返回类型保留。请求失败现在抛出`ApiError`及其子类，不再返回`None`或伪装为空DataFrame。原先依赖空结果处理失败的代码必须增加异常处理。
- MCP工具名称及三个旧入口保留，返回改为`ok/data/metadata/error`结构，失败设置`isError=true`。解析旧文字/表格的Agent需适配。
- CLI命令保留，参数校验更严格；默认不自动重试，输出受行数/字符预算限制。使用`--agent`读取截断标记，使用`--output`保存完整的本次API结果。
- Python原生SDK的`market_plate_stocks`仍默认`is_real=1`。Agent入口默认`is_real=0`，避免历史排名混入当前行情。

### 请求层

- 复用HTTP Session连接，支持`close()`和`with`。
- 可配置连接/读取超时、重试次数、指数退避、最大等待、重试状态和每个HTTP调用的总预算。
- 区分网络、超时、鉴权、限流、HTTP、业务及响应格式异常；只对暂时性错误按策略重试，支持`Retry-After`。
- 日线、分钟线及实时行情不再吞掉请求失败；保留成功且无记录的正常空结果。

### AI Agent

- MCP和CLI共用68个接口的参数契约，提供类型、必填项、枚举和日期说明。
- 提供结构化错误、重试建议、请求统计及源覆盖元数据；不把空结果或返回数量当作完整性证明。
- 增加输出大小限制、截断标记、拒绝覆盖的CLI JSON文件导出和Windows UTF-8输出。
- MCP工具标记只读，补充外部源文本的信任边界及使用指南。

### 验证

- 38项离线检查，覆盖请求重试、异常传播、CLI、MCP实际工具发现与调用、输出边界及文件导出。
- 构建wheel/sdist并检查实际wheel中的CLI及参数Schema。
- MCP使用Python 3.10+，基于mcp 1.27.0协议接口验证；基础SDK/CLI仍兼容Python 3.8+。
