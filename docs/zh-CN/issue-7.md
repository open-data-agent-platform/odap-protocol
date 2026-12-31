# 智能体交接时，哪些身份与委托信息必须保留？

[英文原文与讨论](https://github.com/open-data-agent-platform/odap-protocol/issues/7) · [返回中文目录](../../README.zh-CN.md)

智能体代表租户甲的委托人。调用者在甲拥有所有者角色，但请求的资源属于租户乙，调用者没有获得乙的授权。草案要求在领取或派发之前拒绝请求，且不得泄露乙的资源详情。

## 评议问题

委托链的每一跳需要独立核实哪些事实？如果中间智能体权限大于委托人，请对比一个必须拒绝的例子和一个明确委托有效的例子。应在哪一步收窄实际权限？

请在原议题中注明条款编号、参与角色、合成示例、预期结果和建议措辞。

## 参考资料

ODAP v1.0-draft.1 为公开工作草案，尚未获批为正式标准。

[核心条款 CP-01, CP-03](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md) · [GR-01](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md) · [用例 R7](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md)

请仅使用虚构数据。不要发布凭据、个人信息、私有日志或业务结果。
