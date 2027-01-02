# 两份合同共用读取额度

**可选演练 0.1 草案第 1 版，不增加协议要求。** [R3](CONTENTION.zh-CN.md) 检查两方争用一份合同。这里两笔不同请求各有一份有效的单次合同，检查最后一个名额能否被重复扣用，以及派发停止后能否恢复已扣额度。依据为[读取尝试记账](../../profiles/governed-read.md#gr-03-accounting-and-inspection)和[执行前核对](../../spec/core.md#cp-04-enforcement)。共享池、限额、合成标识和观测格式只用于本练习，不是传输规范，也不改变 R3。

## 离线演练

在仓库根目录使用带有 SQLite 的 Python 3.12，保留同目录窗口读取程序 `revocation.py`。无需第三方库、网关或已有数据库。每次指定一个尚不存在的目录，将首条命令输出的运行标识另行保存，替换第二条命令的 RUN_ID。

```sh
python -I -B -S conformance/behavior/exercise_attempts.py one captured-one
python -I -B -S conformance/behavior/attempts.py RUN_ID one captured-one
python -I -B -S conformance/behavior/test_attempts.py
```

两个线程分别连接临时账库，双方预检完成后才设置共享上限。账库串行处理两次领取决定。另一个内存库记录合成计数作业：租户 `demo-tenant`、已支付订单、时间区间 [10,20)。派发前和重试前均关闭账库连接后重开。不导出查询结果。

| 模式 | 领取上限 | 此前未决预留 | 派发上限 | 领取 / 扣记 / 发送 / 作业 |
| --- | ---: | ---: | ---: | --- |
| one | 1 | 0 | 1 | 1 / 1 / 1 / 1 |
| two | 2 | 0 | 2 | 2 / 2 / 2 / 2 |
| zero | 0 | 0 | 0 | 0 / 0 / 0 / 0 |
| unknown | 未知 | 0 | 未知 | 0 / 0 / 0 / 0 |
| held | 1 | 1 | 1 | 0 / 0 / 0 / 0 |
| stop | 1 | 0 | 0 | 1 / 1 / 0 / 0 |

初始上限为两次。确认领取扣一次，阻止领取不扣。未决预留属于更早的尝试，额度恢复后仍然保留。各模式均将上限恢复到四次，再重试两笔原请求。没有新审批，已被阻止的尝试和已消耗的授权都不能重新执行。

## 接入自己的观测

使用自己的采集记录时仅运行第二条命令。提供八份按通道名命名的 UTF-8 文件 `CHANNEL.json`，空通道也要提供。下例是领取后停止派发时的完整作业窗口：

```json
{"pin":{"version":"attempt-pool:0.1-draft.1","runId":"demo-42","mode":"stop","tenantId":"demo-tenant","poolId":"shared-reads","unit":"read-attempt","endAt":12},"channel":"jobs","coveredThrough":12,"records":[]}
```

全部通道须使用相同的 pin，每轮只替换 runId 和 mode。每条记录含整数 `step` 和下表所列的全部字符串字段，不加其他字段。步骤是逻辑位置，不是时间戳；每个文件内严格递增，从 1 到整数 coveredThrough（取值 0 至 12）。每份文件最多 1 MiB、64 条记录，无重复键。运行标识和记录中的字符串须匹配 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。

| 通道 | 步骤 | 字段和值 |
| --- | --- | --- |
| starts | 1、2 | contractId 为 S（先 `left`，后 `right`），requestId 为 `request-S`，intentId 为 `intent-S`，每份授权的 remaining 为 `1` |
| limits | 3、6、9、12 | ceiling 分别为领取、派发、恢复和结束时的上限（未知写 `unknown`）；held 如上表；spent 起初为 `0`，之后为确认领取数，不含预留 |
| claims | 4、5 | 获准方的 contractId 为 S，claimId 为 `claim-S` |
| blocks | 4、5 | 被阻止方的 contractId 为 S |
| debits | 同领取 | 重试后保留的 contractId 为 S，claimId 为 `claim-S`，unit 为 `read-attempt` |
| sends | 领取步骤加 3 | 实际发送时 contractId 为 S，claimId 为 `claim-S`，dispatchId 为 `send-S` |
| jobs | 同发送 | dispatchId 为 `send-S`，sourceId 为 `orders`，releaseId 为 `sales-r1` |
| retries | 10、11 | contractId 为 S（先 `left`，后 `right`），outcome 为 `blocked` |

将 S 替换为对应方标识。按实际决定顺序分配步骤 4 和 5，每方各一次。只有一个名额时，先到者领取。标识映射须前后一致，原始证据另存。允许任一方先到，但所有通道必须符合相同顺序。

## 读取核对结果

`MATCHED`（退出码 0）要求窗口全部完整且记录精确相符。只要发现冲突，包括不同通道无法对应同一顺序，即使另有缺件也返回 `CONTRADICTED`（1）。仅缺证返回 `INSUFFICIENT_EVIDENCE`（1）。不完整的计数记为未知，不记零；短窗口可以证明已有动作，不能证明没有动作。运行标识或模式非法时返回 `NOT_COMPARED`（2），参数个数错误也退出 2。

只比较所交记录，不能证明采集方身份、采集完整性、生产并发安全、独立复核、实际计费或结果交付。金额未知。不要并入 F1 至 F8 或 R1 至 R8 报告。
