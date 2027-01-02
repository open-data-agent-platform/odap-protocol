# 受控读取离线演练

[英文版](SELFCHECK.md) | [草案用例](README.md) | [分离实现的交换演练](exchange/README.zh-CN.md)

一并运行随附的[文件读取器](python/README.zh-CN.md)和合成行为演练。检查对象是公开工具包，**不是使用者自己的实现**。无需网关、服务、账号或已有数据库。单独提出的网络接口不在本次检查范围内。

Windows x86-64 上的 CPython 3.12 可选用[固定版本安装](python/WHEELS.zh-CN.md)，核对六个安装文件的摘要和离线安装回执。

## 运行

使用干净的仓库副本，保留示例及结构定义原始 LF 换行。从仓库根目录启动带 SQLite 支持的 Python 3.12 虚拟环境。并发演练需要启动本地子进程，临时目录须可信。

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/selfcheck.py
```

仅安装时需要软件源。已有离线安装包目录时，可在第一条命令后加 `--no-index --find-links WHEELS`，替换为实际目录。第二条命令只在本机运行，使用临时观测目录，输出一个结构化报告。分别记录安装和演练耗时。

## 阅读结果

本演练要求**进程退出 0 且报告中 `matched` 为真**。退出 1 表示存在差异或观测不足；退出 2 表示不能完整比较。进程异常、没有报告或目录不完整均不算通过。采集中断时可能只报告阶段和错误类别。不得把未知计数填成零。

- `files.cases` 逐项列出 F1 至 F8 的预期和实测。正确拒绝反例也算匹配。文件不能证明来源、执行和交付。
- `behavior` 用 11 个采集组覆盖 R1 至 R8，保留原始判断、退出码、控制参数和耗时。需检查缺证、矛盾和各通道计数，不能只读汇总。
- [R1](behavior/README.zh-CN.md) 与 [R2](behavior/DELIVERY.zh-CN.md) 区分领取前撤权和作业成功后拒绝交付。[R3](behavior/CONTENTION.zh-CN.md) 覆盖三种竞争条件；[R4](behavior/DEPLOYMENT.zh-CN.md) 保留八种部署变化。
- [R5](behavior/RECOVERY.zh-CN.md) 核对丢失派发确认。[R6](behavior/ACKNOWLEDGMENT.zh-CN.md) 比较已确认交付、确认丢失和传输丢失。[R7 至 R8](behavior/ACCESS.zh-CN.md) 共用一组采集，各含三个阶段。组数不是评分。
- 保留仓库提交、运行环境、命令、实际退出码及原报告。`seconds` 只计本地运行，不计安装、外部团队接入时间或网关性能。独立评审、互操作与网关结论均留空。

## 保留与复查

在可信父目录下指定**尚不存在**的输出目录。下例中将 RUN_ID 替换为 `observations/report.json` 中 R1 组 `controls` 的第一个值。

```sh
python -I -B conformance/selfcheck.py --keep observations
python -I -B conformance/behavior/revocation.py RUN_ID observations/R1
```

每个行为核对器按顺序接收该组的控制参数，再接收组目录。R4 使用系列号；R5 还需原丢失确认的派发号。将原始控制参数另存；能替换整个目录的人也能替换报告。不要运行不可信提交中的代码，也不能把保留的文件视为已认证观测。

维护方回归命令：`python -I -B conformance/test_selfcheck.py -v`。
