# F1 与 F2 的档案签发者核对

[英文版](README.md) | [五项证据核对](../behavior/EVIDENCE.zh-CN.md) | [核心条款 CP-07](../../spec/core.md#cp-07-evidence-receipt)

**可选演练草案 `archive-origin:0.1-draft.1`。** 核对指定签发者是否就 [F1](../../examples/revoked-before-claim.json) 或 [F2](../../examples/revoked-before-delivery.json) 的完整档案中特定对象作出声明。它不对 [JSON 绑定草案](../../bindings/json.md#b-03-trust-and-limits)增加签名要求，不证明原始签发时间或事件真实性。

## 复跑

使用 Node.js 24.22.1，在仓库根目录运行。保留两份示例的 LF 原始字节，无需安装依赖包、登录账号、联网或部署网关。

```sh
node conformance/origin/exercise.mjs
node --test conformance/origin/test.mjs
```

演练为每份档案的每个角色在内存中生成一次性密钥对。输出两行 JSON，分别有四项和七项对象结论。须同时看到两行且退出 0。退出 1 表示判断与预期不符，退出 2 表示无法演练。报告缺失不能算成功。合成签发端与验证器均为维护方工具，不算两套独立实现。

## 提供声明

从 [review.mjs](review.mjs) 导入 `reviewOrigin(input, control, roster, statements)`。只使用普通本地数据结构，不接收提交者提供的可执行对象。输入仅限两份固定示例的字节数组，解析前先比对所选示例的摘要。通用[文件核对](../python/README.zh-CN.md)仍单独进行。

1. 复核方独立选取上下文，字段仅含 `caseId`（F1 或 F2）、`runId`、`snapshotId`、`tenantId`、`requestId`、`intentId` 与 `actors`（请求范围的全部六项）。轮次与快照标识应新建，须符合 `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`。控制输入是在上下文中加入当前查阅权限核对所得的 `mayInspect: true`。不能从档案本身取得权限或可信身份。
2. 复核方提供可信的 Map 名册，以 `kind:objectId` 为键。每项含 `binding`（上下文另加 `role`、`kind`、`objectId`）、`issuerId`、`eligible: true`、`publicKey`（Node 的 Ed25519 公钥对象）。密钥归属和适用资格须另行确认。语义发布用 publisher，授权决定和审批契约用 authority，每张证据回执用 reporter。授权决定取 messageId，其他对象取 id。构建两张表前须拒绝重复键。
3. 声明表使用相同的键。值为 96 字节的 Uint8Array：前 32 字节是所声明的**完整档案原件**的 SHA-256 原始摘要，后 64 字节是对以下 UTF-8 JSON 数组所作的 Ed25519 签名。数组不加额外空白、字节序标记或末尾换行，不预先对数组求摘要。

字段顺序为版本、案例、轮次、快照、租户、请求、意图、调用方、被代表的主体、智能体、委托引用、受众、接收人、角色、对象类型、对象标识、签发者、档案摘要的小写十六进制文本。所有字段均为 ASCII 字符串。以下是 F1 发布方声明的精确签名输入：

```json
["archive-origin:0.1-draft.1","F1","round-1","archive-1","demo-tenant","before-request","before-intent","client-a","analyst-a","agent-a","delegation-a","reader-a","team-a","publisher","SemanticRelease","sales-r1","publisher-a","24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"]
```

## 判读

控制条件或档案原件不符时，在查阅名册前返回 `NOT_COMPARED`。缺少声明、签发者资格不符或签名未认证时，结论是证据不足。只有按指定上下文认证的声明才可能与档案签发者或快照相矛盾。出现矛盾时优先报告矛盾，同时保留其他对象的缺证项。仅当所有必需声明均通过时，才在 `ARCHIVE_STATEMENTS_ONLY` 范围内返回 `VERIFIED`。

这不证明请求者身份、观测者权限、后端执行、交付或另一组 R2 观测记录的来源。不得覆盖原文件读取器的结论，不赋予操作权限，也不代表认证或独立评审。
