# 状态只读查询 · 0.1-draft.1

[英文版](README.md) | [接口定义](openapi.json) | [绑定评议](https://github.com/open-data-agent-platform/odap-protocol/issues/8) | [恢复评议](https://github.com/open-data-agent-platform/odap-protocol/issues/9)

**这是可选提案，不是已上线接口。** 只涉及查阅方与发起状态查询的客户端。答复丢失后只能查询原尝试，不能据此重派作业或再次交付。
对应[核心协议第一稿](../../spec/core.md) CP-01/05/06/08 和[受控读取第一稿](../../profiles/governed-read.md) GR-03。以下要求仅适用于此绑定提案。

## H-01 · 传输边界

采用双向认证的 HTTPS，使用 `POST /odap/status`。接口定义中的服务器地址仅作占位。信任根与目标受众另行配置。
传输认证失败即止，不进入查阅。客户端证书本身不授予记录访问权。不得使用查询串、路径标识、正文凭据、内容编码或重定向。
通过本次请求和响应的对应关系关联答复，不使用共享缓存。遇到异常响应或断线，状态仍未知，不能推断作业不存在或可以重试执行。

## H-02 · 选择请求

只接受一个 `Content-Type: application/json`，媒体类型不区分大小写且不带参数。正文最多 4,096 字节，仅一个 UTF-8 对象，不得有字节序标记、未配对代理码、解码后重名的键或尾随内容。
[接口定义](openapi.json)限定字段及标识字符。标识逐字比较，不作网址解析、名称归一或类型转换。

```json
{
  "coreVersion": "1.0-draft.1",
  "profileVersion": "governed-read:0.1-draft.1",
  "bindingVersion": "http-status:0.1-draft.1",
  "requiredExtensions": [],
  "tenantId": "demo-tenant",
  "requestId": "after-request",
  "kind": "StatusQuery",
  "messageId": "after-lookup",
  "inReplyTo": "after-message",
  "intentId": "after-intent",
  "lookupRef": "after-inspection",
  "lostClaimAck": false,
  "stage": "delivery"
}
```

`inReplyTo` 指向原授权请求消息，不是业务请求号。`messageId` 标识查询本身。必须保留原意图号；只有领取确认丢失且无法恢复意图号时，才能显式传空值，并同时指定 `lostClaimAck: true` 和 `stage: "claim"`，请求唯一匹配。不得提交预填答复或报告。

依次核对媒体类型及内容编码（415）、大小（413）、语法和版本头结构（400，要求三个版本字符串和一个必需扩展数组）。其他版本组合或非空必需扩展数组先返回 422，不解释其余内容。其余结构错误返回 400。
400、413 仅返回 `{"code":"INVALID_MESSAGE"}`，415、422 仅返回 `{"code":"UNSUPPORTED"}`。分类这些错误时不得查询记录。本绑定不接收其他协议操作。

## H-03 · 重新核权

每次选择答复前，包括重放时，都要在同一可信时点核实当前调用者、本人、委托链、智能体、受众、收件人、租户、资源归属、策略、时间与独立查阅权。
不能从请求正文、角色名或旧放行决定推定。仅在可信范围内解析 `lookupRef`。要求参与方范围、资源租户和原请求相符。
已给出意图号时须精确匹配；意图号为空时，须先确定同一请求在授权范围内只有一次匹配，再核对原消息号。不得用消息号消除多次尝试之间的歧义。另一租户的记录不计入候选。

在已核实租户内按 CP-06 处理。同一查询号已绑定不同的解码内容或其他消息类型时视为冲突。保留原件，原因留在受保护的审计范围内，对外仅返回不可查。
相同查询重放可以看到更新的已核前缀，也可能失去权限，不得改写旧观测。查询不能产生新决定、领取、业务写入、作业、回执或交付。权限缺失、历史有歧义或证据不明都不能回退使用旧视图。

## H-04 · 不泄露存在性

所有应用响应均使用 `Content-Type: application/json` 和 `Cache-Control: no-store`。不得通过响应头、状态标识、缓存校验值、诊断或元数据泄露目标。
结构有效且版本受支持的查询一律返回 200，正文仅可使用以下两种形式。采用紧凑 UTF-8，字段顺序如下，不附换行：

```json
{"outcome":"STATUS_ONLY","originalMessageId":"after-report-4"}
```

```json
{"outcome":"STATUS_UNAVAILABLE","originalMessageId":null}
```

仅唯一授权匹配时使用第一种，指向最新已核报告；无报告时指向决定。引用不能证明执行、交付或授权。
其余情况，包括不存在、撤权、冲突和歧义，均返回完全相同的第二种。传输或内部故障导致没有可用答复时不能推断结果。不记录正文，不把业务结果写入追踪。基础设施响应头、耗时、日志和缓存需另测，离线检查无法覆盖。

## H-05 · 档案边界与复跑

保留[文件绑定](../json.md)，不与本提案混用。对[合成轨迹 F2](../../examples/revoked-before-delivery.json)，保留原件，取出查询并去掉两个答复字段，带上外层租户和请求号，选择本提案版本组合。
不得复制历史答案、发送语义发布对象或直接更换档案版本号。反向转换有损：答复缺少可信历史、观测位置和权限依据。不能根据不可查答复创建历史，也不能用新进度覆盖旧查询。

从仓库根目录在隔离环境使用 Python 3.12，保留示例原始 LF 换行。后两条命令离线运行。

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/http-status/exercise.py
python -I -B conformance/http-status/test_status.py -v
```

[演练程序](../../conformance/http-status/exercise.py)假定已完成安全路由，通过[进程内模型](../../conformance/http-status/inspect_status.py)对同一查询依次设置[原 R8](../../conformance/behavior/ACCESS.zh-CN.md)的无记录、可查和撤权条件，比较响应码、应用响应头和原始正文字节。
预期依次为不可查、引用 `after-report-4`、不可查。退出 0 表示三项匹配，1 表示差异，2 表示无法比较，其他异常不计通过。[测试](../../conformance/http-status/test_status.py)包含返回旧答复和响应头泄露等反例。
合成快照不能代替身份服务、持久记录、网络测试或零业务副作用实证。[独立实现及双向核对](https://github.com/open-data-agent-platform/odap-protocol/issues/6)仍待完成。

## 可选的本机传输演练

[传输核对 0.1-draft.1](../../conformance/http-status/exercise_tls.py)在同一合成查阅模型外加入实际双向 TLS 握手和 HTTP/1.1 报文收发。不改变本绑定，不部署接口。使用上述 Python 环境、私有临时目录和可信的 OpenSSL 3 命令（实测 3.5.6）。两个命令均可加 `--openssl PATH` 选择程序。不要使用待核材料指定的程序或信任配置。

```sh
python -I -B conformance/http-status/exercise_tls.py
python -I -B conformance/http-status/test_tls.py -v
```

[本机测试程序](../../conformance/http-status/local_tls.py)创建一次性的测试签发方、服务端和两个客户端身份。载入 TLS 上下文后清除临时文件。仅信任测试签发方。主机名为合成标识，仅使用本机配对套接字；不接受外部目标，不部署监听服务，不接入生产身份或修改系统信任库。

- 无客户端证书、服务端名称不符均应在认证阶段停止，不发送 HTTP 查询，快照读取次数为 null。
- 另一个已认证客户端没有查阅方身份映射，应在不读取查阅索引时得到相同的不可查答复。
- 在同一条已认证连接上重放相同的 F2 查询，依次经过无记录、可查和撤权状态。每次须读取新快照，按固定 R8 对照核验状态码、完整解析后的响应头列表（含正文长度）和正文字节。
- 重复媒体类型头、携带内容编码、正文 4097 字节、畸形对象和不支持的扩展均须在查阅前拒绝，依次返回 415、415、413、400、422。

须同时满足退出 0、matched 为真及十一项齐全。退出 1 表示存在差异，退出 2 表示无法比较。超时、报告不完整或缺少依赖均不算通过。[回归测试](../../conformance/http-status/test_tls.py)另含旧答复重放、额外响应头与断线。不能从快照读取次数推断业务副作用为零。本演练不提供通用网络服务，不是部署安全测试、独立实现或互操作证明。
