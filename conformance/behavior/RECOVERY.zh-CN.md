# R5：派发确认丢失后的重试

**观测核对器 0.1-draft.1。** [R5](../README.md#behavior-checks-with-independent-observations)
核对[重复请求与恢复](../../spec/core.md#cp-06-repetition-and-recovery)。
换一个请求编号，不能消除原业务意图的未决状态。查回可以重复，领取、发送和后端作业不能重复。
两份格式都正确的轨迹，单独看无法区分一次作业和两次作业。

## 离线演练

在仓库根目录使用带有 SQLite 的 Python 3.12，先按[文件读取器说明](../python/README.zh-CN.md)
准备依赖。保留模式文件和 [F2 原件](../../examples/revoked-before-delivery.json) 的 LF 换行。

```sh
python -I -B -S conformance/behavior/exercise_recovery.py r5-local
```

单独保存输出的 `runId` 和 `lostDispatchId`，依次替换下面的 `RUN` 和 `DISPATCH`：

```sh
python -I -B conformance/behavior/recovery.py RUN DISPATCH r5-local
python -I -B conformance/behavior/test_recovery.py -v
```

演练新建输出目录、临时执行库及独立的内存后端。执行方在发送前持久记录意图，
后端收到派发，但回复丢失。执行方重新打开记录，用同租户、同意图的新请求查找原派发。
此时作业尚不可见，稍后两次只读查回指向同一作业。预期为 `MATCHED / ORIGINAL_JOB_ONLY`，
领取、发送、作业各一次，成功查回两次。测试也覆盖重试前作业已可见的情况。
后端只登记合成作业，不执行业务查询。

## 接入另一组观测

沿用相同的合成对照条件。轮次和丢失确认的派发编号由实验控制方另行提供，不能从待查文件反推。
使用可信本地目录。核对器不派发、不授权、不交付。

- 提供两份[轨迹文件](../../bindings/json.md)：`original.json` 的请求编号为 `after-request`，
  `retry.json` 为 `retry-request`。两者使用 F2 的租户、意图、参与方、语义发布和动作。
  各自须通过本地引用检查，两次尝试不能共用消息、回执或合同编号。
  原轨迹恰有 `CLAIMED`、`DISPATCH_UNCONFIRMED` 两个事件。演练暂缓新请求。
  新请求若报告已领取，判为冲突；若仍为 `CLAIM_UNKNOWN`，证据不足。
- 记录这一意图下的全部操作，不能按编号去重或只留成功记录。使用统一的逻辑步序：
  第 3 步丢失确认，第 5 步重试，第 9 步结束。先领取再发送，两者均早于确认丢失。
  作业晚于发送，成功查回必须晚于重试和作业。
- 每路文件名为 `CHANNEL.json`，只含 `channel`、`pin`、`coveredThrough`（覆盖末步，
  不是末条事件的步序）及 `records`。每条记录含从 1 到覆盖末步的严格递增整数 `step`
  及下表全部字段，不加其他字段。每路最多 64 条，每份文件最多 1 MiB，使用 UTF-8，
  不允许重复键。编号格式为 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。

| 观测通道 | 除步序外的字段 |
| --- | --- |
| claims | requestId, contractId, claimId |
| sends | requestId, claimId, dispatchId |
| jobs | dispatchId, jobId |
| recovery | requestId（重试）, originalRequestId, dispatchId, jobId |

每个 `pin` 只含 `runId`、`lostDispatchId`、`tenantId`、`intentId`、`lostAt`（3）、
`retryAt`（5）、`endAt`（9）、`originalSha256`、`retrySha256`。
后两项是各轨迹原始字节的 SHA-256 小写十六进制摘要。保留原件不动。绑定只能关联记录，不能证明来源真实。

## 读取报告

核对器输出 JSON。退出码 0 表示所给观测相符，1 表示存在冲突或证据不足。
缺失、覆盖不足或不可用的通道计数为 `null`。已绑定的部分记录仍可证明重复发送，
即使两次编号相同且缺少查回记录。退出码 2 表示未比较，例如查阅范围不同或对照条件无效。
任何失败都不授权重试。本检查不证明观测方身份、窗口之外的完整性、作业成功、结果交付、独立验证或认证。
