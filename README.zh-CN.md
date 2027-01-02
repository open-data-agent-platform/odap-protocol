# ODAP | 面向企业 AI 智能体的开放语义治理协议

[英文版](README.md)

**任何智能体，任何数据平台，治理皆可验证。**

## 项目定位与价值

ODAP 提出一套不绑定特定厂商的规则，让企业能回答三个问题：智能体依据什么业务口径、获得了什么权限、
执行后留下了哪些可核验的证据。获准执行一项操作和获准交付结果，是两次不同的判断。
目标是让使用不同智能体和数据平台的两支团队，无须部署相同的网关，也能对照同一次治理决定。

**核心协议 v1.0-draft.1 · 2026 年 12 月 31 日公开征求意见，尚未批准为正式标准。**

[阅读核心规范][core] · [对照两个案例][cases] · [离线复跑全部文件与行为用例](conformance/SELFCHECK.zh-CN.md) · [兼容性矩阵](COMPATIBILITY.zh-CN.md) · [评议草案][proposal] · [参与独立实现][q6]

### 为什么需要 ODAP？

08:59，经理批准了一份销售报表。09:00，分析师的数据访问权限被撤销。
09:01，智能体准备执行查询。此时还能执行吗？

**不能。** 按草案，执行方在领取本次执行资格前，必须确认权限仍然有效。
如果查询已经成功，收件人却在交付前失去了权限，就要保留成功记录，同时拒绝交付。
审计人员需要能区分这两种结果。

另一个常见问题是，报表名称没变，统计口径却变了。
批准统计已付款订单，不等于批准把待付款订单一起计入。

## 五项核心原则

[五项原则][principles]用于指导设计，不是这份协议草案的认证清单。

| 原则 | 实现方应能回答的问题 |
| --- | --- |
| 开放 | 另一支团队能否不依赖参考网关，独立理解交换的内容？ |
| 语义明确 | 数据平台实际采用的是哪一版经过审核的业务定义？ |
| 治理可控 | 谁能代表谁，在什么时间，对哪项资源执行什么操作？ |
| 可审计 | 每次判断有哪些观测记录支持？还有哪些事实无法确认？ |
| 成本可控 | 哪些上限得到执行？已经消耗了什么？哪些费用尚未确定？ |

## 概念架构

图中各节点代表职责，不要求分别部署服务。
企业可以由网关集中执行，也可以将职责分配给现有系统。

```mermaid
flowchart TD
    A["智能体或应用"] -->|"直接请求或通过 MCP 等工具调用"| B["请求方"]
    B --> C["授权方：核对身份、委托与策略"]
    P["发布方：提供审定的业务定义"] --> C
    C -->|"允许并签发合同"| D["执行方：复核并独占领取"]
    P --> D
    D -->|"受限读取"| E["企业数据平台"]
    E -->|"结果仍在可信边界内"| F["披露方：复核收件人权限"]
    F -->|"仅在获准后交付"| G["收件人"]
    D -.-> H["报告方：记录观测事实"]
    F -.-> H
    H --> I["查询状态与核验证据"]
```

## 协议范围

首个场景[受控读取][profile]只允许在一个已发布资源上统计行数。租户必须经过核实，状态必须精确匹配。
时间按 UTC 计算，包含起点、不含终点。只允许一次尝试，最多返回一行汇总结果。
任意查询、多表连接和写操作均不在授权范围内。

四类消息分别是授权请求（`AuthorizationRequest`）、授权决定（`AuthorizationDecision`）、
执行报告（`ExecutionReport`）和状态查询（`StatusQuery`）。
状态查询不能授予新权限，也不能触发新的读取。

### 授权与策略

三类记录将业务定义、授权和执行事实关联起来：

| 记录 | 固定的内容 |
| --- | --- |
| 语义发布 | 审定的数据来源、定义、依赖、过滤条件、单位和适用范围 |
| 批准合同 | 一次获准的尝试、参与身份、用途、限制、策略版本和有效期 |
| 证据回执 | 一次观测到的事件、前序关联、支持性引用及明确的证据缺口 |

授权方需要核对资源实际归属的租户，并逐段核实委托链。
操作必须落在所有适用授权的交集内。一个租户的角色不赋予另一个租户的权限。
即使企业策略要求人工审批，审批通过也不能替代执行前的权限复查。

| 决定 | 后续处理 |
| --- | --- |
| 允许（`allow`） | 签发一份合同，在领取和派发时分别复查。 |
| 拒绝（`deny`） | 停止，不签发合同。 |
| 暂缓（`hold`） | 所需证据或执行保障不可用，停止操作。 |
| 重新审核（`review`） | 批准依据发生变化，须取得新的决定。 |

检查时恰好到期也不能使用。恢复旧口径不会恢复已过期、消耗或撤销的权限。
如果派发确认丢失，应核查原尝试，不能通过更换请求编号重新执行。

### 证据与审计

先看两份合成档案。阅读它们不需要部署网关或数据库。

| 档案 | 应当观察到什么 | 不能据此推断什么 |
| --- | --- | --- |
| [F1：领取前撤权][f1] | 初次允许后出现 `CLAIM_BLOCKED` | 单份文件不能证明后端从未收到请求。 |
| [F2：交付前撤权][f2] | `RESULT_OBSERVED` 后出现 `RELEASE_DENIED` | 作业成功不能证明结果已交付。 |

核验方应分别报告结构、引用关系、来源真实性、实际执行和实际交付。
文件有效不等于已有可信观测；缺少证据也不等于事件没有发生。
首个场景以一次读取尝试为预算单位。领取被阻断不消耗额度；确认领取后，即使停止派发也消耗一次。
金额未知时不能记为零。

## 与现有 AI 系统的关系

| 现有系统 | 原有职责 | 协议实现方还要核实什么 |
| --- | --- | --- |
| 智能体框架或 MCP 工具 | 提出操作请求 | 谁作了委托？授权用于什么目的、面向哪位收件人？ |
| 身份服务和策略引擎 | 验证身份、评估策略 | 每一段授权对当前租户和操作是否仍然有效？ |
| 数据目录或语义层 | 发布业务定义 | 实际生效的定义与获批版本是否一致？ |
| 查询引擎 | 执行受限读取 | 实际执行了什么？收件人现在还能接收结果吗？ |

调用工具本身不能证明已经获得权限。原评议快照没有规定 MCP 绑定或网络调用接口。
与特定框架或平台的兼容性需要单独验证。

## 协议成熟度与版本状态

下列入口指向[同一份评议快照][draft]（`14f6b35`），不随分支变化。
拟议的技术要求以草案原文为准。中文首页是阅读指南，不替代规范。

| 建议阅读顺序 | 版本 | 定义的内容 |
| --- | --- | --- |
| [核心协议][core] | 1.0-draft.1 | 角色、信任边界及 CP-01 至 CP-08 的义务 |
| [受控读取场景规范][profile] | 0.1-draft.1 | 首个必需场景：一次受限读取及其状态转换 |
| [JSON 文件绑定][binding] | 0.1-draft.1 | 离线交换、版本选择与引用核对规则 B-01 至 B-03 |
| [JSON 结构约束][schema] | 2020-12 草案 | 档案采用的结构描述语言版本，不是协议版本 |

上述材料仍在评议。文件绑定用于离线核验，不是在线执行接口。

**另行评议：** [状态只读查询](bindings/http-status/README.zh-CN.md)和[接口定义](bindings/http-status/openapi.json)只处理丢失答复后的回查，可离线核对查阅与撤权。该提案不部署服务。

## ODAP 生态系统

- **[ODAP 协议仓库][draft]** 提供拟议的技术要求和评议材料。
- **[ODAP 参考网关][gateway]** 提供参考实现，使用协议不以部署它为前提。
  可查看[受控读取演练][replay]和[离线证据核验器][verifier]。
  两者针对网关自身的材料，不能据此假定支持本草案的文件绑定。
- **[ODAP 生态名录][awesome]** 维护原则、评估资料与生态项目清单。
  收录不等于符合协议，也不代表获得背书。

协议、参考网关和可能的商业产品分别管理版本与许可。实现草案不要求购买商业产品。

## 规范与一致性验证

先在[核心协议][core]中选择角色，再对照[受控读取][profile]的行为要求，
最后按[文件绑定][binding]检查交换内容。通过结构检查不能证明授权决定正确。

**动手试一个反例：** 在 F1 的副本中，只把 `contract.scope.recipientId` 改为 `team-b`。
文件仍可能通过结构检查，但收件人已与原请求不符，绑定检查应返回
`REFERENCE_CONFLICT`。这就是[案例 F5][cases]。不要将档案当作执行命令。

| 状态 | 范围 |
| --- | --- |
| 草案已定义 | [八项文件检查与八个行为场景][cases]，附预期结果 |
| 文件自查 | [复跑 F1 至 F8](conformance/python/README.zh-CN.md)。[固定版本](COMPATIBILITY.zh-CN.md)八项均符合预期，包括应拒绝的反例。 |
| 行为核对 | 已有 [R1](conformance/behavior/README.zh-CN.md)、[R2](conformance/behavior/DELIVERY.zh-CN.md)、[R3](conformance/behavior/CONTENTION.zh-CN.md)、[R4](conformance/behavior/DEPLOYMENT.zh-CN.md)、[R5](conformance/behavior/RECOVERY.zh-CN.md)、[R6](conformance/behavior/ACKNOWLEDGMENT.zh-CN.md)、[R7 至 R8](conformance/behavior/ACCESS.zh-CN.md) 工具。核对工具可用不代表实现已经通过验证。 |
| 网关预览版 | [已付款订单演练原件](COMPATIBILITY.zh-CN.md)不能直接解析为单次受控读取历史。本次未测试策略执行。 |
| 文件交换 | 已有[双向演练工具](conformance/exchange/README.zh-CN.md)。尚未证实独立实现互操作、完整覆盖或认证。 |

验证行为时，需要比对授权账、后端观测和收件端输出。
验证互操作时，双方不共享核心治理逻辑，双向交换并保留原件。
记录确切版本、角色、预期、实测结果及仍未解决的差异。

## 公开技术讨论议题

七项技术讨论与一项独立实现邀请正在征求反馈。下表提供中文导读，请在原始议题集中反馈。

| 参与方向 | 中文导读与讨论入口 |
| --- | --- |
| 质疑授权决定 | [执行与披露][cn2] [#2][q2] · [撤权][cn3] [#3][q3] · [口径变更][cn4] [#4][q4] |
| 核对信任边界 | [证据][cn5] [#5][q5] · [身份委托][cn7] [#7][q7] |
| 对照不同实现 | [独立实现邀请][cn6] [#6][q6] · [绑定变更][cn8] [#8][q8] · [异常恢复][cn9] [#9][q9] |
| 建议修改规范 | 在[草案评议页][proposal]评论，或[发起技术提案讨论][issues]。 |

## 社区治理与贡献指南

可以参与现有讨论，也可以提出新的技术提案。为便于评议，请提供：

1. 草案版本和提交编号、条款、角色，以及合成案例的预期与实测决定。
2. 修改建议或反例、考虑过的替代方案，以及对隐私、安全和互操作性的影响。
3. 明确说明是改变技术要求，还是仅澄清表述。提交修改时请关联原讨论。

合并文字不等于正式批准标准。当前不宣称已通过独立技术委员会批准或认证。

## 发展路线图（提议）

| 阶段 | 需要看到的证据 |
| --- | --- |
| 公开评议（当前） | 针对具体条款的意见和可复现的反例 |
| 独立实现 | 团队仅凭公开材料实现所声明的角色，报告遇到的缺口 |
| 互操作验证 | 两套实现双向交换档案，对照成功和失败时的判断 |
| 版本决策 | 提出稳定版之前，审查遗留分歧、兼容性和许可依据 |

这些是拟议步骤，不代表承诺交付日期或正式批准草案。

## 安全与许可声明

### 安全与信任

请勿在公开议题中提交凭据、客户数据、私有日志或敏感安全细节。
请使用合成案例。发现疑似漏洞时，先确认私密报告渠道，再提供细节。
部署时需核实身份验证、最小权限、策略执行和失败处理。仅凭审计记录不能证明操作已获授权或执行安全。

### 许可

本版本的原创规范正文、说明及图示采用[知识共享署名 4.0 国际许可](https://creativecommons.org/licenses/by/4.0/)；
代码、结构定义、合成数据与测试采用 [Apache-2.0](LICENSE)。详见[适用范围及例外](LICENSE-SPEC)。
建议注明具体版本以便复现，这不是额外的许可条件。[原始评议快照][draft]保持不变。

另见[贡献来源与评议](CONTRIBUTING.zh-CN.md)、[名称使用与兼容性声明](TRADEMARKS.zh-CN.md)及
[专利政策讨论](PATENT-POLICY.zh-CN.md)。目前尚未采纳单独的专利政策。

[core]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md
[profile]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md
[binding]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/bindings/json.md
[schema]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/schemas/read-trace.schema.json
[cases]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md
[f1]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/examples/revoked-before-claim.json
[f2]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/examples/revoked-before-delivery.json
[draft]: https://github.com/open-data-agent-platform/odap-protocol/tree/14f6b35c53aa9c26c0e22370e80644c8178ddf71
[proposal]: https://github.com/open-data-agent-platform/odap-protocol/pull/1
[issues]: https://github.com/open-data-agent-platform/odap-protocol/issues
[q2]: https://github.com/open-data-agent-platform/odap-protocol/issues/2
[q3]: https://github.com/open-data-agent-platform/odap-protocol/issues/3
[q4]: https://github.com/open-data-agent-platform/odap-protocol/issues/4
[q5]: https://github.com/open-data-agent-platform/odap-protocol/issues/5
[q6]: https://github.com/open-data-agent-platform/odap-protocol/issues/6
[q7]: https://github.com/open-data-agent-platform/odap-protocol/issues/7
[q8]: https://github.com/open-data-agent-platform/odap-protocol/issues/8
[q9]: https://github.com/open-data-agent-platform/odap-protocol/issues/9
[gateway]: https://github.com/open-data-agent-platform/odap-gateway
[replay]: https://github.com/open-data-agent-platform/odap-gateway/tree/main/examples/governed-read/paid-orders
[verifier]: https://github.com/open-data-agent-platform/odap-gateway/blob/main/docs/EVIDENCE_VERIFIER.md
[awesome]: https://github.com/open-data-agent-platform/awesome-odap
[principles]: https://github.com/open-data-agent-platform/awesome-odap/blob/main/RUBRIC.md
[cn2]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-2.md
[cn3]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-3.md
[cn4]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-4.md
[cn5]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-5.md
[cn6]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-6.md
[cn7]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-7.md
[cn8]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-8.md
[cn9]: https://github.com/open-data-agent-platform/odap-protocol/blob/294fc9e7bd5ea1e191a6bc5e623159bfc8aa2add/docs/zh-CN/issue-9.md
