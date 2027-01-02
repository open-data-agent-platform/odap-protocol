# 单检查点的两级委托核对

[英文版](DELEGATION.md) | [核心条款](../../spec/core.md) | [受控读取](../../profiles/governed-read.md) | [委托评议](https://github.com/open-data-agent-platform/odap-protocol/issues/7)

`delegation-review:0.1-draft.1` 按 CP-01 和 CP-03 比较合成观测。两级委托和当前策略**各自**必须有一条完整覆盖请求的权限。接收人不符的一条与用途不符的另一条不能拼成授权。

这些是测试条件，不是新协议字段、凭据格式或生产鉴权服务。[F2 原件](../../examples/revoked-before-delivery.json)固定请求、语义发布和拟签合同条款。历史决定和报告**不证明**本次重查。每个目录是单独的假设情形，不是续跑或重试。假定系统健康，其他前提和本阶段所需先行步骤已满足。任何核对结果都不授权执行。

## 本地复跑

使用带 SQLite 的 Python 3.12，保留输入原始 LF 换行，在可信本地位置选用新目录。无需网络、安装依赖、网关或业务数据。从仓库根目录运行。把第一条命令输出中 `claim-changed` 对应的 runId 和 controlSha256 代入第二条命令。

```sh
python -I -B -S conformance/behavior/exercise_delegation.py checkpoints
python -I -B -S conformance/behavior/delegation.py RUN_ID claim CONTROL_SHA256 checkpoints/claim-changed
python -I -B -S conformance/behavior/test_delegation.py -v
```

[采集程序](exercise_delegation.py)在内存库里按条件插入模拟动作标记，仅变动权限、撤销状态和有效期，不发送作业、合同或结果。每个目录使用自己的控制参数和阶段重复第二条命令。各阶段的 `-active` 组预期 PASS 且有一条标记，`-changed` 组预期 BLOCK 且标记为零：

| 阶段 | 角色标识 | 动作标记 | 重查前的变化 |
| --- | --- | --- | --- |
| issue | authority-a | ISSUED | 第二级的用途和接收人分属两条不同权限 |
| claim | executor-a | CLAIMED | 第一级已撤销 |
| dispatch | executor-a | DISPATCHED | 第二级在检查时刻恰好到期 |
| disclose | discloser-a | SENT | 当前策略不再含匹配权限 |

阻断只表示当前检查点不能继续，不替代拒绝、暂缓或重审的具体选择，不恢复已消费的领取权，不抹去先前动作，也不能判断未确认的传输是否送达。

## 核对其他实现

不要用演练输出代替其他实现的证据。事先确定隔离轮次、阶段、可信观测时间和独立取得的控制文件原字节 SHA-256。轮次编号、阶段和小写摘要从目录外传入。仅用可信静止目录中的普通文件，每份为不超过 1 MiB 的 UTF-8 对象，无字节序标记或重复键。轮次和标识符使用 [R1](README.zh-CN.md) 的字符范围。文件不得携带凭据。

**control.json** 仅含 version（本核对格式）、runId、stage、traceSha256（F2 原字节摘要）、at（同 F2 格式的 UTC 秒）、session、owner、basis、first、second、policy。后六个来源可为 null，表示未观测而非明确拒绝。字段和类型必须准确：

- session：请求 scope 的各项，加 tenantId 和布尔值 verified。核对实际认证主体，不用角色或请求副本代替。
- owner：独立观测的 tenantId、sourceId、target、releaseId。本测试不含跨租户授权。
- basis：从当前策略取得 issuerId、authorityRef、policyRevision，与拟签合同比较。
- first、second、policy：各含不同的 id，另有 fromId、toId、tenantId、delegationRef、布尔值 verified 和 revoked、validFrom、expiresAt、rights。依次为 analyst-a 至 broker-a、broker-a 至 agent-a、authority-a 至 agent-a。每项及合同均按 validFrom <= at < expiresAt 核对。
- rights 最多 64 项，每项为 request.action 的七个平铺字段，加 audienceId、recipientId、sourceId。逐值精确比较，包括两个正整数上限（最大 2147483647）。null 表示缺观测，空数组表示不授予任何权限。缺证不能退回调用方自身权限。

**checks.json** 和 **effects.json** 为分开观测的 [R1 式窗口](README.zh-CN.md)，仅含 channel（不带扩展名的文件名）、pin、coveredThrough、records。pin 仅含 version、runId、stage、controlSha256 和 endAt（3）。步骤表示本地顺序，不是时间戳。每行仅含表内对应的 actorId、requestId（after-request）、contractId（after-contract，未签发时为拟用编号）、step 和相应通道字段：

- checks：第 1 步，verdict 为 PASS 或 BLOCK。
- effects：第 2 步，effect 为表内标记，阻断时无行。两个通道均应覆盖到第 3 步。短窗口不能证明零动作，但已经观测到的禁止动作仍能构成反证。

## 解释结果

[核对器](delegation.py)仅在 MATCHED 时退出 0。退出 1 表示 CONTRADICTED（矛盾）或 INSUFFICIENT_EVIDENCE（缺证）。存在矛盾时仍应查看缺失项：会话缺件不能抵消已知撤权。退出 2 表示参数或控制材料不可用。未知次数不能填零。工具不认证来源、不证明日志完整、不验证全部业务动作，也不提供实现认证。另行记录来源、版本、除外范围和复核独立性。
