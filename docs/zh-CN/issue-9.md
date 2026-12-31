# 执行结果不确定时，智能体应如何恢复？

[英文原文与讨论](https://github.com/open-data-agent-platform/odap-protocol/issues/9) · [返回中文目录](../../README.zh-CN.md)

执行方没有收到派发确认。调用者保留同一业务意图，用新的请求编号重试。草案要求先核对原尝试；结果未明时不得再次派发。

## 评议问题

如何证明作业从未派发，而不是仅丢失了确认？状态查询如何在内部保留这种不确定性，同时对不存在和无权访问的目标统一返回 `STATUS_UNAVAILABLE`？

请在原议题中注明条款编号、参与角色、合成示例、预期结果和建议措辞。

## 参考资料

ODAP v1.0-draft.1 为公开工作草案，尚未获批为正式标准。

[核心条款 CP-05, CP-06](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md) · [GR-02, GR-03](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md) · [用例 R5, R8](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md)

请仅使用虚构数据。不要发布凭据、个人信息、私有日志或业务结果。
