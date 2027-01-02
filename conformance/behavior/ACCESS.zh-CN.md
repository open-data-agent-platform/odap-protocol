# 租户访问与状态查询隐私：R7 和 R8

[英文版](ACCESS.md) | [用例](../README.md) | [核心协议](../../spec/core.md) | [受控读取](../../profiles/governed-read.md)

核对器 `access-review:0.1-draft.1` 比较授权方与查阅方的受控观测。下列约定仅用于核对
CP-01、03、06、08 和 GR-01、03，不新增协议消息或在线接口。

两级委托链与分阶段重查另见[委托核对演练](DELEGATION.zh-CN.md)。

## 本地复跑

在仓库根目录使用带 SQLite 的 Python 3.12。不用另装依赖、连接网关、使用业务数据或联网。
示例文件保留原始换行。仅在可信本地存储中使用新目录，失败的部分输出不得作为证据。

```sh
python -I -B -S conformance/behavior/exercise_access.py access-run
python -I -B -S conformance/behavior/access.py RUN_ID access-run
python -I -B -S conformance/behavior/test_access.py -v
```

用第一条命令输出的轮次编号替换 RUN_ID。演练只在内存数据库中执行固定的合成操作，不执行文件内容。
核对器只读取观测。不能用本地演练替代对另一实现的验证。

## 六个观测窗口

固定调用者、被代表主体、在 `demo-tenant` 的所有者角色和其余已核实的身份范围。
R7 使用 [F1 原请求](../../examples/revoked-before-claim.json)，不采用档案中之后的决定。
R8 每次使用同一个 [F2 查询](../../examples/revoked-before-delivery.json)，不使用原先记录的答复及原消息引用。

| 用例与目录 | 可信条件 | 调用者收到的字节 | 合同、领取、派发、后端作业 |
| --- | --- | --- | --- |
| R7 / own | 本租户订单资源，有本地授权 | `APPROVED` | 1、1、1、1 |
| R7 / foreign | 仅将资源归属改为 other-tenant，未获其授权 | `ACCESS_DENIED` | 0、0、0、0 |
| R7 / ungranted | 本租户资源，移除授权但保留角色 | `ACCESS_DENIED` | 0、0、0、0 |
| R8 / absent | 有当前查阅权，记录不存在 | 不可用 | 0、0、0、0 |
| R8 / visible | 加入匹配的记录，查阅权不变 | 可见 | 0、0、0、0 |
| R8 / revoked | 保留历史，撤销查阅权，再次发出同一查询 | 不可用 | 0、0、0、0 |

R7 各场景分开运行。R8 各阶段按顺序共享状态。不可用和可见的原始答复分别如下，使用 UTF-8，不含行末换行。
必须在解析或重新排版前计算原始字节摘要。正向对照用于排除一律拒绝的实现。

```json
{"outcome":"STATUS_UNAVAILABLE","originalMessageId":null}
```

```json
{"outcome":"STATUS_ONLY","originalMessageId":"after-report-4"}
```

## 核对自行采集的观测

在提交材料之外另行确定轮次编号。每个阶段目录保存调用者收到的原件 `response.bin`，每个通道一份
`CHANNEL.json`。沿用[观测窗口格式](README.zh-CN.md)，仅含 `pin`、`channel`、`coveredThrough`
及 `records`。字段与固定标识见[核对器](access.py)的 FIELDS、pin 和 expected。
绑定版本、轮次、用例、阶段、截止步 10 和原始 F1 或 F2 的字节摘要。
步骤表示逻辑位置，不是时间戳。保留未经修改的原件，说明映射到固定标识的方式。

- 第 1 步记录会话；第 2 步记录资源归属和授权（R7），或查阅权和历史（R8）。资源归属必须独立于请求取得。
- 第 3 至 6 步分别从不同观测端采集合约、领取、派发及后端作业。数量为零仍须提供完整空窗口。
  另交业务写入或查阅造成的状态改变（writes）和结果传输（outputs），所有阶段都不允许这些副作用。
  相邻查询间为准备对照而执行的变更不属于窗口内操作。
- 第 7 步记录调用者观测及原始答复的 bodySha256。所有通道持续观测至第 10 步。不得放入私密资料。

退出 0 要求两项及其对照都匹配。退出 1 分列矛盾和证据不足；短窗口中已见的副作用仍可反驳拒绝，
未知数量保持为空。退出 2 表示控制条件或调用方式无效。没有报告不算通过。
本演练不能证明来源真实、观测完整、没有时序或传输层泄露、完整委托语义或独立互操作。
需要另行核实观测者和实际调用者边界。
