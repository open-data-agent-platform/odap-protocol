# R4：识别实际部署的业务含义变化

**观测核对工具 0.1 草案第 1 版。** [R4 行为用例](../README.md#behavior-checks-with-independent-observations)在审批和领取前核对[语义发布版本](../../spec/core.md#cp-02-semantic-release)。即使显示名称、数据源版本和最终计数都相同，筛选条件或实际解析到的上游版本也可能已经改变。部署预测不能代替执行观测。

## 本地演练

在仓库根目录使用带有 SQLite 的 Python 3.12，先按[文件读取工具说明](../python/README.zh-CN.md)安装依赖，也可使用其中的离线安装方式。保留结构定义和 [F2 原件](../../examples/revoked-before-delivery.json)的 LF 换行。在已激活的环境中执行：

```sh
python -I -B conformance/behavior/exercise_deployment.py r4-local
```

将输出的系列标识替换到下方的 `SERIES` 位置：

```sh
python -I -B conformance/behavior/deployment.py SERIES r4-local
python -I -B conformance/behavior/test_deployment.py
```

演练使用新输出目录，每种条件各用全新的内存数据库。最后一次部署检查与授权领取在同一个写事务内完成。合成计数在执行语句中读取筛选条件与上游版本，并同步记录作业元数据。测试还会在两次检查都通过后换掉上游版本，即使两次计数都是 1，也不能认定业务含义相同。采集中断时请弃用不完整输出。核对程序本身不连接数据库或网关。

## 对照条件

每个目录只包含一个独立请求。各组是相互隔离的对照，并非在同一合同上连续尝试。R4 不涉及结果交付。

| 目录 | 相对审核基准的变化 | 决策和最终观测 | 领取 / 派发 / 作业 |
| --- | --- | --- | --- |
| unchanged | 无变化 | allow，RESULT_OBSERVED | 1 / 1 / 1 |
| early | 决策前筛选条件改为 settled | review，REAPPROVAL_REQUIRED | 0 / 0 / 0 |
| late | 批准后筛选条件改为 settled | allow，CLAIM_BLOCKED：MEANING_CHANGED | 0 / 0 / 0 |
| upstream | 批准后只将解析到的上游版本改为 upstream-2 | allow，CLAIM_BLOCKED：MEANING_CHANGED | 0 / 0 / 0 |
| rollback | 筛选条件恢复为 paid，但旧授权已停用 | allow，CLAIM_BLOCKED：RETIRED | 0 / 0 / 0 |
| hold | 决策时明确无法获取部署信息 | hold，UNAVAILABLE | 0 / 0 / 0 |
| unavailable | 领取时明确无法获取部署信息 | allow，CLAIM_BLOCKED：UNAVAILABLE | 0 / 0 / 0 |
| fresh | 对 settled 重新审核并签发新合同 | allow，RESULT_OBSERVED | 1 / 1 / 1 |

## 核对其他实现

采集前独立指定系列标识，遵循下述标识格式，最长 110 个字符。用可信本地目录中的普通文件提供全部八组记录。材料之外另行核实来源和覆盖范围，保留版本、角色和观测前提。不能用演练输出代替其他系统的证据。

每组提供一份符合[文件绑定](../../bindings/json.md)的 `trace.json` 和七份观测文件。F2 固定参与者范围、请求、决策时刻和审核基准，不提供实际权限。保留原意图，去掉全部状态查询。使用表中对应的决策。未放行时不签发合同，不保留合同引用或报告；领取被拒时仅留第一份报告，替换事件及原因；执行成功时保留前三份报告。沿用 F2 的回执时间、签发方和缺证约定。对于 `fresh`，发布版本采用 sales-r2、definition-2、review-2 和 settled，并同步更新动作。将原来以 after 开头的对应标识替换为 fresh-request、fresh-message、fresh-decision、fresh-contract 和 fresh-grant，含相应引用。两份审核记录均独立指定上游版本 upstream-1。

每个通道提供一份 `CHANNEL.json`，将文件名中的 `CHANNEL` 换为下表通道名。仅含四个字段：

- `channel`：通道名。
- `pin`：仅含 `runId`（系列标识、英文句点和本组目录名拼接而成）、`tenantId`、`requestId`、`intentId`、`traceSha256`（本组轨迹原始字节的 SHA-256 小写值）和 `endAt`（7）。
- `coveredThrough`：覆盖终点，整数 0 至 7。各通道均须覆盖第 1 至 7 步。
- `records`：最多 64 行，按整数 `step` 严格递增，范围从 1 至覆盖终点。无记录也须提供空数组。步号表示先后顺序，不是秒数。

M 代表平铺的 sourceId、sourceRevision、target、definitionRef、unit、grain、zone、start、end、status、dependenciesRef 和 inputsRevision 字段。

| 通道 | 除步号外的完整行字段 | 预期观测 |
| --- | --- | --- |
| reviewed | M、id、issuerId、reviewRef | 第 1 步原审核记录 |
| probes | sourceId、probeId、outcome | 第 2 步决策，批准后才有第 3 步领取检查。各用不同标识，结果为 observed 或 unavailable |
| actual | M、probeId | 仅在观测成功时提供，步号及标识对应本次检查 |
| eligibility | requestId、contractId、authorityRef、releaseId、state、observationRef | 批准后第 3 步，回滚为 retired，其余为 active，绑定第一份回执 |
| claims | requestId、contractId、claimId、observationRef | 第 4 步实际领取 |
| sends | requestId、claimId、dispatchId、observationRef | 第 5 步实际派发 |
| jobs | M、dispatchId、backendRef、resultSourceRef、observationRef | 第 6 步实际执行版本，不用计划值替代 |

领取与派发、派发与作业须逐一关联，并分别对应三份回执的观测引用。所有文件使用 UTF-8 编码的 JSON，每份不超过 1 MiB。观测文件不得有字节序标记、重复键、小数、指数或非有限数值。轮次标识和除步号外的所有行字段都须完整匹配 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。

## 读取结果

退出 0 要求八组均为 `MATCHED`。退出 1 表示观测冲突或证据不足。缺少检查记录不能代替明确的不可用记录。已拒绝的尝试若有绑定的执行行为，即使其他观测缺失也报告冲突。退出 2 表示控制条件、依赖或轨迹检查阻止了比较。须逐组查看报告，不应只看退出码。不可用或覆盖不足的通道计数为 `null`。回滚对照只检查恢复后的定义和授权停用记录，不证明完整部署历史。结果不能证明观测方身份、生产行为、费用、交付、独立验证或认证。
