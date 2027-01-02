# ODAP 跨仓库兼容性矩阵

[英文版](COMPATIBILITY.md) | [协议概览](README.zh-CN.md) | [结构化观测记录](conformance/python/paid-orders-review-2.result.json)

**2027 年 1 月 2 日，维护方合成数据自查。** 网关按自身格式复跑成功，但原样输出不能作为受控读取的单请求历史直接解析。
这是两个不同的结果，不是认证结论。

## 核对基线

| 仓库与固定版本 | 角色 |
| --- | --- |
| [协议 0a94df1](https://github.com/open-data-agent-platform/odap-protocol/tree/0a94df198e7949353219b44ebd26b70332d89cd7) | 读取器、结构定义及用例。核心协议 1.0-draft.1、受控读取 0.1-draft.1、JSON 文件绑定 0.1-draft.1 |
| [网关 5972158](https://github.com/open-data-agent-platform/odap-gateway/tree/5972158a5e27aec546793fb6fe8d53947161aa6e) | 输出方。0.3.0-preview.1 系列，合成已付款订单演练，格式为 `paid-orders-review-2` |
| [生态名录 5baee07](https://github.com/open-data-agent-platform/awesome-odap/tree/5baee077f59e8b457741ef47c73d6d33bf0f095c) | 仅提供名录与原则，不是收发方 |

[原始评议稿](https://github.com/open-data-agent-platform/odap-protocol/tree/14f6b35c53aa9c26c0e22370e80644c8178ddf71)与后续读取器快照用途不同。
比较脚本和报告随本矩阵提供，不属于原始评议稿。

## 按方向与范围记录结果

| 输出方 → 接收方或角色 | 状态 | 实测与限制 |
| --- | --- | --- |
| 协议示例 → [文件读取器](conformance/python/README.zh-CN.md) | 本地已验证 | [八个文件用例](conformance/README.md)均符合预期，包括应拒绝的反例。F1、F2 返回 `LINKED`，F5 结构有效但返回 `REFERENCE_CONFLICT`。不能证明签发来源、作业或交付。 |
| 网关演练 → [网关自带核验器](https://github.com/open-data-agent-platform/odap-gateway/tree/5972158a5e27aec546793fb6fe8d53947161aa6e/examples/governed-read/paid-orders) | 本地已验证 | 固定记录与新复跑均通过。仅使用本地 SQLite 和合成回调，不是真实服务执行。 |
| 网关复跑原件 → [文件解析 B-01](bindings/json.md) | 失败 | 返回 `INVALID_MESSAGE`，退出码 1。顶层缺版本组合和必需扩展声明。不能据此判断 B-02 引用关系和 B-03 外部证据。 |
| 网关 → 映射后的 F1、F2、F5 | 待验证 | 本次未转换。多场景金额计算不等于单次计数历史。不得补造事件、身份或授权。 |
| 协议文件 → 网关核验器 | 未测试 | 原件导入结果不能推断反向结果。 |
| [行为核对工具](conformance/behavior/README.zh-CN.md) → 实现证据 | 部分具备 | 已发布 R1 至 R6 工具。固定快照中，R7（租户边界）、R8（状态可见性）有预期，尚无可运行核对器。[R7、R8 工具](conformance/behavior/ACCESS.zh-CN.md)在该快照之后提供。本次未测网关行为。 |
| 不同实现之间的[双向交换](conformance/exchange/README.zh-CN.md) | 待验证 | 工具已发布，尚无据此确认的独立实现组合及双向结果。[提交复跑反馈](https://github.com/open-data-agent-platform/odap-protocol/issues/6)。 |
| 名录收录、在线 HTTP 与 MCP 调用 | 范围外 | 收录不等于符合协议。文件绑定未定义在线接口。 |

## 单次计数领取的原生格式差异

**2027 年 1 月 2 日，维护方实测。** 按[网关 83f4525 的导出步骤](https://github.com/open-data-agent-platform/odap-gateway/blob/83f4525e235f7a53a1c1dc63a8ac0a6ac281f112/examples/governed-read/protocol-files/README.zh-CN.md)和本版本的 [Python 环境说明](conformance/python/README.zh-CN.md)准备。仅使用成功导出的合成原件，单独保管打印的摘要。不要使用客户数据。在协议根目录替换下列路径与摘要；不带选项时仍按原已支付订单包处理。

```sh
python -I -B conformance/python/compare_export.py --monthly-count PATH_TO_COUNT_JSON SHA256
```

网关已用原生验证器核对自己的单请求导出。两次新导出的摘要不同，报告除输入摘要外一致。两次均**退出 1**，B-01 返回 `INVALID_MESSAGE`。退出 2 表示输入、摘要或对照检查有误，不能作为兼容性结论；退出 0 也只表示结构符合。工具只比较结构和部分关联，不替代原生验证，不核实签发者身份，不把 15 个原生顶层字段转换成协议轨迹。

- 三个标识符符合结构要求。另两个同名字段 `release` 和 `contract` 的结构不兼容，缺少八个必需顶层字段。`missingScopeKeys` 只将协议范围字段名与原生契约的直接字段名比较，原件没有协议范围对象。按月统计活跃卡不等于统计已支付订单。
- **F1**：生产方测试阻止了另一次已撤权的领取。该次没有读取导出，不能用已领取的原件证明阻止事件。
- **F2**：一条待确认回执不能证明已观察结果或已作披露决定。执行与交付均未知，未定价不代表免费。
- **F5**：替换租户、请求或意图未通过原生验证，但原件缺少接收人关联，无法据此判断替换接收人的情况。

八项协议文件对照与原件分开。不能据此次比较认定原件通过 B-02 关联检查、R1 至 R8 行为验证或独立互通。

## 补充实测：两个离线读取器

2027 年 1 月 2 日，同一维护方使用[协议 868c7bd](https://github.com/open-data-agent-platform/odap-protocol/blob/868c7bd6086005c3e21dc03e9803312924dbfa89/conformance/exchange/README.zh-CN.md)和[网关 fdd6480](https://github.com/open-data-agent-platform/odap-gateway/blob/fdd648032d515323a965877cfb2bb574cb772252/examples/governed-read/protocol-files/README.zh-CN.md)完成合成文件演练。
**网关离线示例**可以读取协议演练包。它不调用网关原生验证器，也不将之前的网关导出转换为协议轨迹。

1. 按上方协议说明使用 Python 3.12.16 和 jsonschema 4.26.0 新建轮次，分方向保留摘要。
2. 正向 `a-to-b` 使用网关示例和 Node.js 24.22.1；反向 `b-to-a` 使用[协议参考回件工具](conformance/exchange/respond.py)。两端使用各自的文件包读取同一组八个案例，保留两份回件。
3. 按上述顺序，将两个回件摘要交给[协调器](conformance/exchange/README.zh-CN.md)比较。两方向批次不同，应比较各项结论，不要求回件摘要相同。

在 Windows x64 上，两端读取和比较均退出 0。双方八项状态及各判断字段均与预期一致。F1、F2 引用相符，F3 拒绝重复键，F4 指出不支持的扩展，F5 识别收件人冲突，F6 指出历史缺口，F7 拒绝非法流转，F8 识别原件重放。无缺行、待澄清项或两端分歧。
来源、执行及交付仍为证据不足。报告中 `fileMatch` 为真，`independentReview` 和 `interoperability` 均为空。两个方向的输入都由同一协调器产生，并非两方独立产出。此结果不增加 R1 至 R8 行为实证，也不改变网关原件解析失败的结论。

## 复跑步骤

1. 使用 Node.js 24.22.1，按[固定版本网关指南](https://github.com/open-data-agent-platform/odap-gateway/tree/5972158a5e27aec546793fb6fe8d53947161aa6e/examples/governed-read/paid-orders)安装并构建到新目录。
   在已核实的演练包中运行 `node review.mjs MANIFEST_SHA256 --save-rerun ../rerun.json`，用另行保存的清单摘要替换占位符。
   必须退出 0、报告 `fixedAndFresh: true` 且清单摘要相符。单独保留本次输出的 `rerun.traceSha256`。
2. 在包含本页的协议仓库中按[离线核验说明](conformance/python/README.zh-CN.md)准备 Python 3.12 环境。
   仅使用刚生成的合成原件，下方两个参数分别换成实际文件路径及网关核验器返回的摘要，不可直接沿用示例报告的摘要。

```sh
python -I -B conformance/python/run.py
python -I -B conformance/python/compare_export.py PATH_TO_RERUN TRACE_SHA256
```

第一条命令应退出 0。第二条命令退出 1 表示格式被拒绝（本次实测），2 表示输入或对照不可用，0 也只表示结构可解析。
异常退出或报告缺失不计通过。[比较工具](conformance/python/compare_export.py)核对摘要与已知合成外层格式，不验证来源真实性。
它只读取原件，不执行档案内容，只报告已知字段名及结论。14 个源字段均未映射，目标要求的 13 个顶层字段全部缺失。
嵌套对象中出现同名字段不代表含义相同。每次复跑的标识及摘要会变化。

保留失败记录。后续按双方版本、角色、方向、关联关系、环境、命令、退出码与证据另记结果。
如有转换，单列版本、遗漏项与差异，保留原件。维护方自查、独立复跑、独立实现和双向互操作分别计证。
[材料许可](LICENSE-SPEC)不属于兼容性结论。
