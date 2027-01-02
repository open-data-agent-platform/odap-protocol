# 双向文件核对演练 · 0.1-draft.1

[英文版](README.md) · [F1 至 F8 用例](../README.md) · [回件结构](reply.schema.json)

两方可以不共享代码，各自核验文件并提交结果。协调方既对照草案预期，也比较双方结论。**双方犯了同一个错误也不通过。** 本格式只用于合成演练，不增加协议消息，不授予执行权限，也不证明来源或代表认证。

## 协调方

从干净的检出目录开始，使用 Python 3.12 虚拟环境，在仓库根目录安装与[离线自查](../python/README.zh-CN.md)相同的依赖。演练本身无需联网、版本控制工具、账号或网关。

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/exchange/coordinate.py prepare exercise
```

使用不存在的新目录。将打印的轮次编号 `run` 和摘要对 `pins` 保存在目录外。操作期间使用可信且无人并发写入的本地目录。保留原检出版本，事先约定提交、接收方实现版本和查阅范围。不要运行参与者提交的代码。

| 接收方 | 输入目录 | 单独交付的控制文件 | 放在演练根目录的回件 |
| --- | --- | --- | --- |
| 乙 | a-to-b | a-to-b.control.json | a-to-b.reply.json |
| 甲 | b-to-a | b-to-a.control.json | b-to-a.reply.json |

每人只接收自己方向的九个输入文件、本说明、回件结构和约定的公开草案材料。另行交付控制文件，通过独立渠道提供可信的轮次编号和摘要。不要随附协调程序、参考实现或对方回件。草案预期公开，本演练不是盲测。

## 不含代码的交接包

准备完成后，由**协调方**为每位核验方分别生成一份材料。沿用干净的检出目录，保留输入原件的 LF 换行。给乙打包时，代入已保存的轮次和 `a-to-b` 对应的两项摘要；复查时再代入打包输出的 `indexSha256`。

```sh
python -I -B -S conformance/exchange/handoff.py pack exercise a-to-b RUN BATCH CONTROL_SHA256 kit-b
python -I -B -S conformance/exchange/handoff.py verify kit-b a-to-b RUN BATCH CONTROL_SHA256 INDEX_SHA256
```

给甲打包时，换用 `b-to-a`、对应摘要和新目录 `kit-a`。协调方重建所选方向的合成输入并核对原件及另存的控制文件，只打包已固定摘要的材料，不复制整个目录。文档、声明及回件结构使用 LF 换行，记录结构与用例字节须原本相符。准备和打包仅需 Python 3.12 标准库；比较回件仍需前述依赖。

打包退出 0 后，在交付前再复查一次。退出 2 时不要分发残留文件，纠正输入后另用新目录。仅向指定接收方交付该包，通过独立可信渠道传递输出的摘要凭单，另行交付对应控制文件。包内附有[接收方说明](receiver/IMPLEMENT.zh-CN.md)，不要发送仓库副本。索引只核对文件，不核实人员身份或独立性。材料完整不代表回件通过。

## 接收方

1. 核对方向和轮次。将控制文件原件摘要与 `controlSha256`、清单原件摘要与 `batch` 对照。再核对控制文件里的批次、方向、轮次及 `schemaSha256` 所指的[记录结构](../../schemas/read-trace.schema.json)。先按 `inputs` 核对全部八个文件的原始字节，缺件或不符即停止。均用原始字节的 SHA-256 小写十六进制摘要，摘要不能证明发送者身份。
2. 依照[核心条款](../../spec/core.md)、[受控读取](../../profiles/governed-read.md)及[文件绑定](../../bindings/json.md)核验，保留格式错误的原始字节。控制文件的 `scopes` 仅供合成查阅，不授权执行，不查询外部记录。各项独立处理，只有 F8 需要先在同方向、同范围接收 F1，且其状态为 `LINKED`，结构和本地关联均为 `VERIFIED`。
3. 回件为一个不超过 1 MiB 的 UTF-8 对象，无字节序标记、重复键或多余字段，含 `batch`、`rows`、`ambiguity`。每个已尝试的用例最多一行，照录清单的 `id`、`sha256` 和 `prior`，附上 `result`。未测项省略，不猜答案。F1 排在 F8 前。
4. `status` 填 CP-08 中首个适用的文件处理结果；本地检查完成且无错误时用 `LINKED`。按 CP-07 分列结构、关联、来源、执行、交付五项结论。未知不等于零。判断依据另存。无歧义时 `ambiguity` 填 null，否则只列首个存疑用例、条款和另存的脱敏说明摘要。回件不含日志或凭据。另行提供回件摘要。

## 比较

把约定的回件放在控制文件旁。依次替换下列命令中的轮次编号、甲至乙回件摘要、乙至甲回件摘要：

```sh
python -I -B conformance/exchange/coordinate.py compare exercise RUN SHA_A_TO_B SHA_B_TO_A
```

仅在相应回件不存在时用 `-`。刚生成输入时可用 `compare exercise RUN - -` 检查空轮次，预期退出 1。程序重新生成两个方向的输入与控制文件，核对原始字节，再检查回件。保留原件，复测使用新轮次。

- **0**：双方完整，均符合文件预期，无待澄清项。
- **1**：缺回件、缺行、结论不符或存在歧义。请逐方向检查 `sides`，不要只看共有行的差异 `disagreements`。
- **2**：参数、材料、依赖或回件有误，未取得有效比较结果。

保留提交、环境、命令、耗时、退出码与报告，另记实现来源、共享逻辑、利益关系和局限。成功比较时，独立复核和互操作结论仍为空。工具不验证身份，也不能证明查询实际执行、被阻止或发生披露。

维护方回归命令 `python -I -B conformance/exchange/test_coordinate.py` 在两侧使用同一随附读取器，不属于独立接收方演练。

## 可选参考回件

维护方对照时沿用上文环境，代入可信轮次和**当前方向**的两个摘要。换向时同时替换四处 `b-to-a`，改用另一方向的摘要。

```sh
python -I -B conformance/exchange/respond.py exercise/b-to-a exercise/b-to-a.control.json b-to-a RUN BATCH CONTROL_SHA256 exercise/b-to-a.reply.json
python -I -B conformance/exchange/test_respond.py
```

[随附读取器](../python/README.zh-CN.md) 按原字节和控制范围自行判断，不导入协调器，也不读取预期答案。输出须为输入目录之外的新文件。退出 0 只表示写出八行，不表示八项都应接受。退出 1 留下不完整回件（未接受 F1 时省略 F8）；退出 2 表示无可用回件。仅将已写出的完整或不完整回件的 `replySha256` 交给协调器。独立交接不含此工具。回件和文件比较均不能证明外部行为。
