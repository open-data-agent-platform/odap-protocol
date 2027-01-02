# R3：两个进程竞争一份授权合同

**观测核对工具 0.1 草案第 1 版。** [R3 行为用例](../README.md#behavior-checks-with-independent-observations)检查执行方能否在[一次已批准的计数](../../profiles/governed-read.md#gr-01-one-approved-count)中[持续防止重复领取](../../spec/core.md#cp-06-repetition-and-recovery)。两个进程必须都完成预检，才可开始领取。正常授权条件下无人领取也算失败。

两份不同合同竞争共享额度的情形见[可选的读取额度演练](ATTEMPTS.zh-CN.md)，结果与 R3 分开记录。

## 本地演练

在仓库根目录使用带有 SQLite 的 Python 3.12，无需安装扩展包、联网、部署网关或准备现有数据库。保留 [F2 原件](../../examples/revoked-before-delivery.json)的 LF 换行和同目录读取程序 `revocation.py`。工具仅用 F2 固定合成请求、合同和语义发布版本。原件不提供授权，不能作为本轮实测证据；其中后续的交付历史不属于 R3 的核对范围。

```sh
python -I -B -S conformance/behavior/exercise_contention.py healthy r3-healthy
```

将输出的轮次标识替换到下方的 `RUN_ID` 位置。切换模式时，采集和核对两条命令都要更换 `healthy`，并另用新目录。

```sh
python -I -B -S conformance/behavior/contention.py RUN_ID healthy r3-healthy
python -I -B -S conformance/behavior/test_contention.py
```

| 模式 | 两方预检就绪后的授权状态 | 领取 / 派发 / 作业 | 前两个进程的结果 | 重试资格 |
| --- | --- | --- | --- | --- |
| healthy | 有效（active） | 1 / 1 / 1 | sent、blocked | spent |
| revoked | 领取前撤权（revoked） | 0 / 0 / 0 | blocked、blocked | revoked |
| after-claim | 有效（active），提交领取后停止 | 1 / 0 / 0 | stopped、blocked | spent |

前两个进程可按任意顺序结束。后两种模式是补充对照，不增加协议义务。所有模式下，重试均须被阻止。

演练启动两个进程访问临时 SQLite 账本。双方等待同一放行信号，随后通过带合同唯一约束的条件写入竞争领取。父进程记录派发，并在独立的内存数据库中执行合成计数。前两个进程正常退出、账本连接全部关闭后，再启动新进程重试，不再人为中断。重试不得改变已有领取和派发预留记录。采集中断或失败时，弃用不完整输出，另起新轮次。

## 核对其他实现

导入材料前，独立确认轮次标识和模式。在提交的记录之外留存实现版本、执行方与观测方角色、信任前提、实际并发和新进程重启的依据。使用隔离的合成环境和可信专用目录中的普通文件。不能用演练输出替代其他实现的实证。核对时仅运行核对命令，指定自己的轮次、模式和目录。

提供六份 `CHANNEL.json`，将文件名中的 `CHANNEL` 换为下表通道名。即使没有记录也须提供空账本。每份文件仅含：

- `channel`：通道名。
- `pin`：仅含轮次 `runId`、模式 `mode`、`tenantId`（`demo-tenant`）、`requestId`（`after-request`）、`intentId`（`after-intent`）、`endAt`（7）和 `traceSha256`（`0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a`）。
- `coveredThrough`：覆盖终点，整数 0 至 7。六个通道均须覆盖第 1 至 7 步才能判为匹配。
- `records`：最多 64 行。每行仅含整数 `step` 和下表字段，步号从 1 至覆盖终点，同一通道内严格递增。

| 通道 | 除步号外的字段 | 预期观测 |
| --- | --- | --- |
| starts | lane、contractId、authorityRef、eligibility | 第 1、2 步均为 ready；第 6 步按模式记录重试资格 |
| barrier | contractId、authorityRef、state | 第 3 步按模式记录 active 或 revoked |
| finishes | lane、result | 第 4、5 步记录双方结果；第 7 步重试为 blocked |
| claims | lane、contractId、claimId | 若有领取，第 3 步记录领取方 |
| sends | lane、claimId、dispatchId | 仅正常模式下，第 3 步关联同一领取方与领取记录 |
| jobs | dispatchId、sourceId、releaseId | 仅正常模式下，第 3 步关联同一派发、orders 和 sales-r1 |

步号表示观测次序，不是秒数。额外行为按通道内后续空闲步号依次记录，不得去重。合同为 `after-contract`，授权引用为 `after-grant`。三次尝试各用不同的进程标识。领取标识和派发标识可自行选择，但须保持关联。轮次标识及除步号外的行字段都须完整匹配 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。文件使用 UTF-8 编码的 JSON，每份不超过 1 MiB，不允许字节序标记、重复键、小数、指数或非有限数值。

## 读取报告

- 退出 0，`MATCHED`：所给观测符合指定条件。
- 退出 1，`CONTRADICTED`：例如正常模式下完整账本无人领取、后端去重但重复派发，或重试成功。其他通道缺件时仍优先报告已观测的超额行为。
- 退出 1，`INSUFFICIENT_EVIDENCE`：缺件、格式错误、绑定不符、覆盖不足或不能确认并发，且无已知冲突。
- 退出 2，`NOT_COMPARED`：控制条件无效、F2 原件变化或命令用法错误。

跨实现核对结论、缺证和实际行为，不要求工具内部诊断码一致。覆盖不足或不可用的通道计数为 `null`。核对工具不能鉴别观测方身份，也不能独立证明并发、持久性、实际执行、费用或交付。`independentReview` 保持为 `null`，不构成认证。
