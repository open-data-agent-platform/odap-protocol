# 接收方收件与回传检查草案

[英文版](README.md) · [演练说明](../README.zh-CN.md)

本工具只检查 `odap-file-exercise:0.1-draft.1` 的一个方向。使用 Python 3.12 标准库即可离线运行[单文件检查程序](check.py)，无需协调程序、参考读取器或对方的材料。

## 核验前

通过独立可信渠道取得方向、轮次编号、清单摘要 `batch` 和控制文件摘要 `controlSha256`。没有可信依据就停止。不要从待检查文件自行算出预期值。摘要不能证明发送者身份，也不授予权限。

在无人并发写入的本地目录操作，使用普通单链接文件。把九份输入放在 `packet` 子目录，另行取得的控制文件、[记录结构](../../../schemas/read-trace.schema.json)和检查程序放在子目录外。乙方接收时把最后三个参数替换成独立取得的值：

```sh
python -I -B -S check.py packet control.json read-trace.schema.json a-to-b RUN BATCH CONTROL_SHA256
```

甲方改用 `b-to-a` 及对应的可信值。程序核对原始字节、版本组合、方向、用例顺序与独立的查阅范围。它不解析八份记录，包括故意保留格式错误的输入。F8 必须指向 F1，并具有相同的字节和查阅范围。实际判断由接收方自行实现。

## 回传前

把自己的回件和公开的[回件结构](../reply.schema.json)也放在输入目录外。重复收件检查，并追加两个路径：

```sh
python -I -B -S check.py packet control.json read-trace.schema.json a-to-b RUN BATCH CONTROL_SHA256 --reply reply.json reply.schema.json
```

程序会检查词表、用例摘要和重复导入的前提。仅词表文件允许检出时转换换行。保留回件原件，另行提供报告中的 `replySha256`。不要用检查报告替代回件。

| 退出码 | 状态 | 含义 |
| --- | --- | --- |
| 0 | FILES_MATCH | 收件匹配，尚未检查回件。 |
| 0 | ROWS_PRESENT | 全部行齐全且未报告歧义，结论仍可能全部错误。 |
| 1 | FOLLOW_UP | 有未测项或歧义，保留已有结果。 |
| 2 | INPUT_REJECTED 或 REPLY_REJECTED | 停止并检查对应材料。命令语法错误也退出 2。 |

`findingsChecked` 始终为假。协调方另行比较判断结果。任何一步都不能证明实现独立、实际执行、结果披露、互操作通过或取得认证。
