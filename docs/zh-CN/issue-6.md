# 独立实现邀请：不依赖参考网关实现受控读取

[英文原文与讨论](https://github.com/open-data-agent-platform/odap-protocol/issues/6) · [返回中文目录](../../README.zh-CN.md)

你的团队能否仅凭公开草案实现一个受控读取角色，不引入 ODAP Gateway 或其治理逻辑？指出两名读者会在哪一步作出不同决定，就是有价值的贡献。

## 参与方式

1. 选择一个角色，例如验证者，并固定到提交 `14f6b35c53aa9c26c0e22370e80644c8178ddf71`。
2. 阅读 [JSON 文件绑定](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/bindings/json.md)和[结构约束](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/schemas/read-trace.schema.json)。比较[领取前撤权](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/examples/revoked-before-claim.json)与[交付前撤权](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/examples/revoked-before-delivery.json)。无需云账号、在线接口或业务数据。
3. 回复时说明所选角色、编程语言、用例编号、预期和实际结果，以及第一处歧义或缺失的要求。欢迎提交实现思路或失败用例。

请区分参与意向、本地文件检查、实际观察到的行为和双向交换。仅通过文件检查不能证明互操作性。我们不要求提交源代码、授予许可或为项目背书。

## 参考资料

ODAP v1.0-draft.1 为公开工作草案，尚未获批为正式标准。

[核心条款 CP-01 至 CP-08](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md) · [GR-01 至 GR-03](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md) · [用例 F1 至 F8](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md)

请仅使用虚构数据。不要发布凭据、个人信息、私有日志或业务结果。
