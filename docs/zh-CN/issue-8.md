# 更换协议绑定时，哪些语义必须保持不变？

[英文原文与讨论](https://github.com/open-data-agent-platform/odap-protocol/issues/8) · [返回中文目录](../../README.zh-CN.md)

首个绑定用于离线交换 JSON 档案，不是调用接口。设想改用另一种传输方式承载同一段历史。接收方可以调整对象成员的顺序，但不能把未知的必需扩展当作成功，也不能因重放而再次执行。

## 评议问题

更换绑定后，哪些标识、引用和失败结果必须保留？请给出一个能保留这些含义的映射，以及一个必须拒绝的映射。欢迎讨论 MCP 或 A2A，这不表示已有兼容性结论。

请在原议题中注明条款编号、参与角色、合成示例、预期结果和建议措辞。

## 参考资料

ODAP v1.0-draft.1 为公开工作草案，尚未获批为正式标准。

[核心条款 CP-05, CP-08](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md) · [B-01, B-02](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/bindings/json.md) · [用例 F4, F5, F8](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md)

请仅使用虚构数据。不要发布凭据、个人信息、私有日志或业务结果。
