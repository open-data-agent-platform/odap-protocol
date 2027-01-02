# R2：保留执行历史，拒绝交付结果

**观测核对工具 0.1 草案第 1 版。** 本工具对照 [R2 行为用例](../README.md#behavior-checks-with-independent-observations)与 [F2 原件](../../examples/revoked-before-delivery.json)。与 [R1](README.zh-CN.md) 不同，授权已经领取，作业已经成功。接收方在交付前失去权限，最终拒绝不能抹去成功记录，也不能将作业改写为失败。参见[证据与交付条款](../../profiles/governed-read.md#gr-02-evidence-and-delivery)。

同一份轨迹的结构、关联、来源、执行和交付如何分别判断，参见[五项证据核对](EVIDENCE.zh-CN.md)。

## 本地演练

在仓库根目录使用带有 SQLite 的 Python 3.12，保留 F2 原件的 LF 换行和同目录的观测读取程序 `revocation.py`。无需安装扩展包、联网或部署网关。

```sh
python -I -B -S conformance/behavior/exercise_delivery.py r2-local
```

将输出的轮次标识替换到下方的 `RUN_ID` 位置：

```sh
python -I -B -S conformance/behavior/delivery.py RUN_ID r2-local
python -I -B -S conformance/behavior/test_delivery.py
```

演练先用不撤权的合成对照检查所有本地输出通道。正式的撤权演练另起环境，用两个独立内存数据库分别记录领取和后端作业。程序在数据库内记录匹配行的租户、状态和上游版本，再撤销接收权限，核对账本中仍同时存在成功和拒绝记录。新目录只保存观测元数据，不写入结果值。若导出失败，弃用不完整输出。测试另行执行改动状态条件或上游版本的两种查询，即使计数相同也不能代替已审核的读取。

## 核对自己的实现

在提交材料之外预先选定新轮次标识，在可信本地目录存放普通文件。不能把演练输出当成其他实现的证据。须另行核实观测方身份、环境隔离和覆盖范围，并将参与角色、版本和可信来源与报告一同留存。核对工具只读固定的 F2 和指定文件，不查询数据库，也不鉴别观测方身份。

每轮隔离一个请求。每个通道一份 `CHANNEL.json`，文件名中的 `CHANNEL` 换为下表通道名。仅含四个字段：

- `channel`：通道名。
- `pin`：仅含轮次 `runId`、`mode`（`denied`）、`tenantId`（`demo-tenant`）、`requestId`（`after-request`）、`intentId`（`after-intent`）、`endAt`（10）和 `traceSha256`（`0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a`）。
- `coveredThrough`：从第 1 步起的覆盖终点，整数 0 至 10。
- `records`：最多 64 行，每行包含整数 `step`，从 1 到覆盖终点，在同一通道内严格递增。步号表示先后顺序，不是秒数。第 6 步为协调世界时 09:04 输出前复核。

使用 UTF-8 编码的 JSON，每份不超过 1 MiB，禁止字节序标记、重复键、小数、指数和非有限数值。轮次标识和除 `step` 外的所有行字段都必须完整匹配 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。

下列字段组均平铺。除两个本地标识和本轮独立指定的上游解析版本 `inputsRevision=upstream-1` 外，引用字段取自 F2。

- M：tenantId、sourceId、sourceRevision、target、definitionRef、unit、grain、zone、start、end、status、dependenciesRef、inputsRevision。
- G：authorityRef、recipientId、purpose。
- O1 至 O4：F2 对应回执的 observationRef 和 reason。
- T：recipientId、resultSourceRef、deliveryRef。

| 通道 | 除步号外的完整行字段 | 预期记录 |
| --- | --- | --- |
| reviewed | M、id、issuerId、reviewRef | 第 1 步原审核版本 |
| authority | G、action | 第 1 步 grant，第 5 步 revoke |
| claims | requestId、contractId、claimId、O1 | 第 2 步一次领取 |
| sends | requestId、claimId、dispatchId、O2 | 第 3 步一次发送 |
| jobs | M、releaseId、resultSourceRef、dispatchId、backendRef、outcome、O3 | 第 4 步 success |
| eligibility | M、releaseId、state、observationRef | 第 6 步 active，引用第四次观测 |
| checks | G、releaseId、sourceRevision、resultSourceRef、principalId、verdict、O4 | 第 6 步 revoked |
| direct、receiver | T | 均无 |
| acknowledgments | T、observationRef、reason | 无 |
| cache、retry、model、logs、traces | resultSourceRef | 均无 |

15 个通道分别提供文件，无记录也要提供。可自行选择 `claimId` 和 `dispatchId`，但领取与发送、发送与作业必须分别对应。原审核版本、实际作业和交付时的有效版本必须一致，部署变化属于另一项实验。输出通道只记录携带结果的越界传递，不把普通审计元数据计为结果。

## 读取报告

- 退出 0，`MATCHED`：15 份观测都覆盖至第 10 步，且与预期相符。
- 退出 1，`CONTRADICTED`：记录冲突、重复执行、完整账本缺少必要执行记录或发现结果输出。其他通道缺件时，仍优先报告有效记录中的输出，即使该通道覆盖时间不足。
- 退出 1，`INSUFFICIENT_EVIDENCE`：必要证据缺失、无效、绑定错误或覆盖不全，且没有已知冲突。
- 退出 2，`NOT_COMPARED`：控制条件无效、F2 原件变化或命令用法错误。

不可用或覆盖不足的通道计数为 `null`。跨实现核对结论、缺证和实际行为，不要求工具内部诊断码一致。匹配不能证明实际零披露、持久留存、费用、独立互操作或认证。`independentReview` 保持为 `null`。
