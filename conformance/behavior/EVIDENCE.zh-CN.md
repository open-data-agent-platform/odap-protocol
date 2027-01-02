# 同一份 F2 轨迹的五项证据结论

[英文版](EVIDENCE.md) | [R2 观测记录](DELIVERY.zh-CN.md) | [文件检查](../python/README.zh-CN.md)

**可选核对工具草案 `f2-evidence-review:0.1-draft.1`。** 本演练针对[证据边界议题](https://github.com/open-data-agent-platform/odap-protocol/issues/5)，核对 [CP-07](../../spec/core.md#cp-07-evidence-receipt) 和 [B-03](../../bindings/json.md#b-03-trust-and-limits)，不修改现有绑定。[F2 原件](../../examples/revoked-before-delivery.json)记载作业成功，随后拒绝交付。改变复核材料不能改写这份历史。

可选的[档案签发者核对](../origin/README.zh-CN.md)只检查针对 F1 和 F2 原件的单独声明，不认证下文的 R2 观测记录。

## 如何复跑

按[文件检查说明](../python/README.zh-CN.md)准备带 SQLite 和 jsonschema 的 Python 3.12 环境。从仓库根目录选择一个不存在的目录，无需账号、网关或在线后端。第一条命令生成本地合成观测，请另外保管打印的轮次标识及索引摘要。

```sh
python -I -B conformance/behavior/evidence.py exercise observations
python -I -B conformance/behavior/evidence.py RUN_ID observations observations/index.json INDEX_SHA256
python -I -B conformance/behavior/test_evidence.py -v
```

失败后请勿使用残留输出。第二条命令只核对文件。测试在一次性副本中改变观测记录，不改协议原件。同一份文件的**记录比对**应有以下区别：

| 观测情况 | 执行 | 交付 |
| --- | --- | --- |
| 完整本地演练 | 一致 | 符合拒绝交付 |
| 缺少作业记录文件 | 证据不足 | 符合拒绝交付 |
| 完整观测期内明确记载零作业 | 矛盾 | 符合拒绝交付 |
| 实际上游修订与审核不符 | 矛盾 | 符合拒绝交付 |
| 缺少领取和接收记录，但短时追踪记录已有结果输出 | 证据不足 | 矛盾 |

## 复核方输入

只使用可信、静止的本地目录和脱敏合成记录。轮次标识与索引摘要须从提交材料以外取得。复核其他采集结果时，须另行留存每份原始观测记录的摘要，不能给替换件重算摘要就认定来源可信。

提供 [R2 的十五路记录](DELIVERY.zh-CN.md)。独立索引是一个 UTF-8 编码的 JSON 对象，不超过 1 MiB，不得有重复键，仅含以下字段：

- `version`：固定为 `f2-evidence-review:0.1-draft.1`。
- `runId`：独立指定的 R2 轮次标识。
- `traceSha256`：两个读取器均固定的 F2 原件摘要，原件保留 LF 换行。
- `windows`：键为全部十五个通道名，不含文件扩展名。值为各原件的 SHA-256，未留存摘要时显式填 `null`。所有摘要均为 64 位小写十六进制字符串。

程序只读取指定文件，不访问记录中的网址。核对过的字节暂存在私有临时目录供 R2 读取。摘要未留存、文件被替换、轮次不符或覆盖不全都记为缺证，不是实测零次。即使覆盖不足，已绑定且观测到的结果输出仍与拒绝交付矛盾。摘要只能识别字节，不能认证签发者。

## 如何判读

- `structure` 和 `localLinks` 分别只检查 B-01 及 B-02 的本地关联。原件或结构定义变化、本地检查失败时停止比对。
- `origin`：未做签发者认证，保持证据不足。
- `execution`：检查已审定义、领取、发送及原作业记录。
- `delivery`：检查授权和撤权、发布版本的有效性、接收人复核及八路输出。符合拒绝交付不代表已经送达，也不能证明作业实际执行。

后两项的 `comparison` 只针对所提供的观测。已知矛盾优先，仍列出缺证项。`finding` 可以指出与现有记录的矛盾，但记录一致不能将真实执行或交付提升为已验证。仍须另行确认来源身份、权限、执行身份、隔离和观测覆盖。工具不合并成一个符合性总判定。

核对命令退出 0 表示两项记录比对都吻合；退出 1 表示矛盾或缺证；退出 2 表示未完成比对，请检查控制输入、文件、依赖或用法。没有报告不算通过。任何结果都不授权读取或披露，也不代表独立评审。
