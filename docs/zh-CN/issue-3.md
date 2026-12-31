# 撤销权限后，原来的批准还有效吗？

[英文原文与讨论](https://github.com/open-data-agent-platform/odap-protocol/issues/3) · [返回中文目录](../../README.zh-CN.md)

按协调世界时，08:59 读取获批，09:00 委托人失去权限，09:01 执行方尝试领取授权。草案要求记录 `CLAIM_BLOCKED`，不消耗读取次数，也不派发作业。

如果撤权发生在领取成功之后、作业派发之前，草案要求记录 `DISPATCH_BLOCKED`。这次读取机会已经消耗，但作业没有派发。

## 评议问题

两种情况都没有向后端派发。领取账和派发记录各要保留什么，才能分辨这两种结果？如何用可控时钟测试这个时间差？

请在原议题中注明条款编号、参与角色、合成示例、预期结果和建议措辞。

## 参考资料

ODAP v1.0-draft.1 为公开工作草案，尚未获批为正式标准。

[核心条款 CP-03, CP-06](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md) · [GR-01, GR-02, GR-03](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md) · [用例 R1](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md)

请仅使用虚构数据。不要发布凭据、个人信息、私有日志或业务结果。
