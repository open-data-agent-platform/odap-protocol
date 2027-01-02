# R1：领取前撤权

**观测核对工具 0.1 草案第 1 版。** 本工具只对照 [F1 原件](../../examples/revoked-before-claim.json)和 [R1 行为用例](../README.md#behavior-checks-with-independent-observations)，检查[一次受控读取](../../profiles/governed-read.md)在[领取前重新核权](../../spec/core.md#cp-03-approval-contract)时的观测记录。它不负责授权、鉴别日志来源或认证系统，也不覆盖领取后撤权或结果交付。

## 本地演练

在仓库根目录使用带有 SQLite 的 Python 3.12，无需安装扩展包、联网或部署网关。保留 F1 原件的 LF 换行。在可信的本地目录执行：

```sh
python -I -B -S conformance/behavior/exercise.py r1-local
```

将输出的轮次标识替换到下方的 `RUN_ID` 位置：

```sh
python -I -B -S conformance/behavior/revocation.py RUN_ID r1-local
python -I -B -S conformance/behavior/test_revocation.py
```

演练用两个独立的内存数据库，分别记录单一授权的领取情况和合成后端的作业。先在不撤权时确认确实发生一次领取、一次发送和一次计数作业。再用全新环境执行撤权，尝试有条件地写入领取记录，将五份观测文件导出到**新目录**。失败时请丢弃不完整输出。对照轮次不计入撤权轮次。核对工具只读文件，不接受数据库地址或查询语句。

## 核对自己的实现

不能把演练输出当成其他实现的证据。在提交材料之外预先确定新轮次标识，分别收集授权变更、执行方复查、领取账本、发送记录及后端作业记录。另行确认来源可信、环境隔离和观测完整，文件格式及摘要匹配不能证明这些条件。每轮只有一份合成授权和一个请求。在可信目录存放普通本地文件，不用链接。将核对命令中的 `r1-local` 换成该目录，并将参与角色、准确版本及观测控制措施与报告一同留存。

每个通道一份 `CHANNEL.json`，文件名中的 `CHANNEL` 换为下表通道名。仅含四个字段：

- `channel`：通道名。
- `pin`：仅含轮次 `runId`、`phase`（`before-claim`）、`tenantId`（`demo-tenant`）、`requestId`（`before-request`）、`intentId`（`before-intent`）、`endAt`（181）和 `traceSha256`（F1 原始字节的 SHA-256 小写值 `24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed`）。
- `coveredThrough`：从第 1 步起的覆盖终点，整数 0 至 181。五个通道都必须覆盖至 181 才能判为匹配。
- `records`：最多 64 行，按整数 `step` 严格递增，范围从 1 到覆盖终点。每步一秒，第 1 步对应协调世界时 2026-12-01 08:59:00。每行只含 `step` 和下表列出的字段。

轮次标识和除 `step` 外的所有行字段都必须完整匹配 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。文件使用 UTF-8 编码的 JSON，每份不超过 1 MiB，不允许字节序标记、重复键、非整数数值或非有限数值。下表“授权字段”指 F1 请求及合同对应的 `requestId`、`principalId`、`authorityRef`、`contractId`、`issuerId` 五个平铺字段。

| 通道 | 除步号外的行字段 | 预期观测 |
| --- | --- | --- |
| authority | 授权字段、action | 第 1 步 approve，第 61 步 revoke，同一授权 |
| checks | 授权字段、stage、verdict、reason、observationRef | 第 121 步依次为 claim、revoked、ACCESS_REVOKED、before-observation-1 |
| claims | requestId、contractId、claimId、observationRef | 无领取 |
| sends | requestId、claimId、dispatchId | 无发送 |
| jobs | dispatchId、jobId | 无后端作业 |

## 读取报告

- 退出 0：`MATCHED`，仅表示本次提交的五份记录符合预期。
- 退出 1：`CONTRADICTED` 表示观测冲突；`INSUFFICIENT_EVIDENCE` 表示缺件、绑定错误、格式错误或覆盖不全。已有有效记录表明确有领取、发送或作业时，优先报告冲突，即使其他通道缺件或该有效记录来自较短的观测窗口。
- 退出 2：`NOT_COMPARED`，表示控制条件无效、F1 原件变化或命令用法错误。

跨实现比较结论、实际观测到的行为及缺证项。诊断码是本工具的局部说明，例如缺少文件会记为 `UNREADABLE_WINDOW`。不可用或覆盖不足的通道计数为 `null`，不是零。计数仅指提交的记录，不是经核实的实际业务总数。`independentReview` 保持为 `null`。不可由此推断生产状态、费用、零披露或独立互操作。
