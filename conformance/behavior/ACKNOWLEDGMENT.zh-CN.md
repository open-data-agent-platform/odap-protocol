# R6：指定接收方是否确认了这次传输？

**观测核对器 0.1-draft.1。** [R6](../README.md#behavior-checks-with-independent-observations)
要求一次派发、一个成功作业、一次获得授权的传输和一次接收方确认。
作业成功不能证明送达；接收端已收到，也不能证明报告方收到了确认。

## 离线演练

使用带 SQLite 的 Python 3.12，按[读取器说明](../python/README.zh-CN.md)准备依赖。
在仓库根目录操作，保留原件的 LF 换行。

```sh
python -I -B -S conformance/behavior/exercise_acknowledgment.py confirmed r6-ok
python -I -B conformance/behavior/acknowledgment.py RUN confirmed r6-ok
python -I -B conformance/behavior/test_acknowledgment.py -v
```

用第一条命令打印的轮次标识替换 `RUN`。每种情形使用新目录、新轮次，
并在前两条命令中同时替换情形名称。演练在内存中进行合成计数，在本地模拟传输。
另设对照检查观测通道是否能记录输出。导出的记录只含引用，不含查询结果值。

| 情形 | 直接发送 / 接收 / 确认 | 预期报告 |
| --- | --- | --- |
| confirmed | 1 / 1 / 1 | R6，已确认 |
| lost-ack | 1 / 1 / 0 | R6 对照，收到但确认丢失 |
| lost-transfer | 1 / 0 / 0 | R6 对照，未观测到接收 |

后两种对照的报告轨迹逐字节相同，只有接收端记录能区分。
两种对照都不允许据此重传。撤销接收权的情形见 [R2](DELIVERY.zh-CN.md)。

## 接入其他实现的观测

使用隔离、可信的本地目录。轮次标识和情形由实验控制方另行提供，不从待查材料反推。
这是固定合成实验，不是通用验收规则。

1. 按[文件绑定](../../bindings/json.md)提供 `trace.json`。以 [F2](../../examples/revoked-before-delivery.json)
   为基准保留前三份报告、原操作、参与方和审批，不含查询消息，不改原件。
   在 2026 年 12 月 1 日协调世界时 09:04 追加披露方报告，事件为 `DELIVERY_UNCONFIRMED`，
   原因为 `TRANSFER_RESERVED`，观测编号为 `after-observation-4`，唯一缺口为 `receiver-unknown`。
2. 仅正常确认时，在 09:05 追加报告方的 `DELIVERED`，原因为 `RECEIVER_ACK`，
   观测编号为 `after-observation-5`，无缺口。新增报告沿用第三份报告的签发者、
   后端和结果来源，使用 `deliveryRef=transfer-a`，保持序号与前序引用连续。
3. 提供 [R2 的 15 路观测](DELIVERY.zh-CN.md)，字段集合相同，覆盖至第 10 步，
   无事件也须提供空窗口。替换绑定中的轮次编号，`traceSha256` 为提交轨迹原始字节的
   SHA-256 小写十六进制摘要。正常确认的 `mode` 为 `confirmed`，两种对照均为
   `unconfirmed`。租户、请求和意图沿用 F2。
4. 授权保持有效：只有第 1 步授予，没有撤销。第 6 步核对实际部署与审核版本一致，
   接收方检查结论为 `current`，原因为 `TRANSFER_RESERVED`。按对应情形在第 7 步记录发送、
   第 8 步记录接收、第 9 步记录确认。三处须指向约定接收方、同一结果来源和传输编号。
   确认还须包含第五份报告的观测编号和原因。缓存、重试、模型、日志和追踪均不得输出结果。

## 读取报告

- 退出码 0 表示所选情形匹配。只有 `case` 为 `R6` 且 `acknowledged` 为 `true`
  才符合成功确认条件。对照匹配时为 `false`，不代表一定没有送达。
- 退出码 1 表示冲突或证据不足。声称送达时，完整但为空的接收记录构成冲突，
  缺少记录则为证据不足。覆盖不全的计数为 `null`。已绑定的部分记录仍能证明重复操作或旁路输出。
  核对未决时不声称已确认。
- 退出码 2 表示未比较，例如查阅范围不同或控制参数无效。

匹配只针对窗口内提交的观测，不能证明来源真实性、生产运行、独立互操作或正式认证。
