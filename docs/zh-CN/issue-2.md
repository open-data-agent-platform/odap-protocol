# 智能体执行查询和交付结果是否需要分别授权？

[英文原文与讨论](https://github.com/open-data-agent-platform/odap-protocol/issues/2) · [返回中文目录](../../README.zh-CN.md)

智能体刚在可信环境内完成查询，接收者随即失去访问权限，结果已经写入缓存。按草案，作业仍然成功，但披露方必须拦截所有出站渠道。如果传输尚未开始，还应记录 `RELEASE_DENIED`。

## 评议问题

如何区分“传输前已拦截”和“接收者可能已经收到”？重试发生后，哪些缓存与接收端记录能说明两者的区别？

请在原议题中注明条款编号、参与角色、合成示例、预期结果和建议措辞。

## 参考资料

ODAP v1.0-draft.1 为公开工作草案，尚未获批为正式标准。

[核心条款 CP-03, CP-04](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md) · [GR-02](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md) · [用例 R2, R6](https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md)

请仅使用虚构数据。不要发布凭据、个人信息、私有日志或业务结果。
