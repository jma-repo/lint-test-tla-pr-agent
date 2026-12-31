# 排错

| 现象 | 原因和办法 |
|---|---|
| `No such file or directory: 'java'`，或结论里 model 那几项全红 | 没装 Java。装 11 或更新的版本，再运行 `java -version` 确认 |
| 下载 `tla2tools.jar` 失败 | 网络挡住了。从 [TLA+ 的 v1.7.4 发布页](https://github.com/tlaplus/tlaplus/releases/tag/v1.7.4)手动下载，放到 `.cache/tla2tools-1.7.4.jar` |
| `No module named ruff`（或 pytest、sqlfluff） | 虚拟环境没激活。重新运行 `source .venv/bin/activate`，提示符前面应该有 `(.venv)` |
| `No module named conversion` | 从 repo 根目录运行，并加上 `PYTHONPATH=src`。用 `pytest` 和 `verify.py` 时不需要 |
| Windows 上激活报“禁止运行脚本” | 在 PowerShell 里运行 `Set-ExecutionPolicy -Scope Process RemoteSigned`，只影响当前窗口 |
| `Cannot compare with origin/main` | 本地没有 `origin/main` 的最新记录。运行 `git fetch origin` 再试 |
| `git apply` 说 patch 不适用 | 你已经改过那个文件。先 `git stash`，或者用 `try_bug.py`，它在副本里操作 |
| `python` 找不到 | macOS 和 Linux 上建虚拟环境时用 `python3`，激活以后 `python` 就有了 |
| `mutate.py` 说测试本来就是红的 | 先让 `pytest` 变绿 |
| 改乱了，想从头来 | `git restore .` 丢掉没提交的改动。新建的文件不受影响，自己删 |
