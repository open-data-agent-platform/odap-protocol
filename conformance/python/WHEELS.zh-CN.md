# 复现离线演练依赖 · Windows x86-64

[英文版](WHEELS.md) | [离线演练](../SELFCHECK.zh-CN.md) | [固定依赖](requirements-cp312-win_amd64.txt) | [组件清单](wheels-cp312-win_amd64.json)

本快照仅适用于 **Windows 上的 64 位 CPython 3.12**，不改变协议、通用依赖或其他平台。使用同一份可信仓库副本并记录提交。清单仅覆盖离线演练使用的六个 Python 安装包，不随仓库分发这些安装包。

## 联网准备

在仓库根目录执行。将 WHEELS 换为仓库外全新的本地目录，操作期间不允许并发写入或混入其他文件。准备和安装使用相同目标平台。

```sh
python -I -m pip --isolated --disable-pip-version-check download --index-url https://pypi.org/simple --only-binary=:all: --require-hashes --dest WHEELS -r conformance/python/requirements-cp312-win_amd64.txt
python -I -B -S conformance/python/wheel_inventory.py WHEELS
```

核对器仅用标准库，先检查锁定清单和目录，再逐件核对原包摘要，匹配后才读取包内信息。输出的结构化内容应与公开清单一致。制作本快照时，六个文件的名称、大小和 SHA-256 均与各组件列出的 PyPI 版本元数据一致。核对器不访问软件源，也不验证发布者身份。仅检查安装包时，`installationReportMatched` 为空。

## 离线安装与对照

启用带 SQLite 支持的**全新**虚拟环境。把 receipt.json 换为 WHEELS 外的私有新文件路径。原始回执可能含本机路径和环境信息，不要公开。

```sh
python -I -m pip --isolated --disable-pip-version-check --no-input install --no-index --only-binary=:all: --require-hashes --no-cache-dir --find-links WHEELS --report receipt.json -r conformance/python/requirements-cp312-win_amd64.txt
python -I -m pip --isolated --disable-pip-version-check --no-input check
python -I -B -S conformance/python/wheel_inventory.py WHEELS --report receipt.json
python -I -B conformance/selfcheck.py
```

逐条检查进程退出状态，失败即停止。清单核对退出 0 表示匹配，退出 2 表示输入被拒。传入第 1 版格式的安装回执时，核对目标环境、本次安装的六个本地文件名、组件名、版本与摘要，要求 `installationReportMatched` 为真。增量安装可能省略已有包，不符合本对照要求。回执未经身份认证，工具不检查已安装环境。分别记录 Python 和 pip 版本、安装耗时、演练耗时、组件清单与演练结果。组件一致、依赖检查成功均不证明治理行为。

## 范围与局限

- 运行时直接依赖 jsonschema，间接依赖 attrs、jsonschema-specifications、referencing、rpds-py 和 typing-extensions。本集合不含仅开发使用的包或可选扩展。解释器、SQLite、pip 和系统库属于环境前提，不在本次下载清单中。
- 许可表达式来自软件包声明。清单记录声明的许可文件及摘要，并列出文件名以 NOTICE 开头的文件。保留原包及随附材料。列表为空不能证明没有其他声明或义务。
- 单列 rpds-py 原生扩展，未拆解其内部库。未报告漏洞扫描和独立审核情况。本清单不是完整产品物料清单或法律评估。
- 其他平台需分别固定依赖并核对。不要换包或放宽摘要要求。[通用安装](../SELFCHECK.zh-CN.md)仍可单独使用，但不能据此声称复现了本快照。

回归命令：`python -I -B -S conformance/python/test_wheel_inventory.py -v`。
