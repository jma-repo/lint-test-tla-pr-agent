# 从 lint 到 TLA+，再到验收 agent

一个可以动手弄坏的小项目。场景是数据迁移：把旧系统的账单搬进新系统，一分钱不能差，一行不能多、不能少。数据全是虚构的。

读完并做完练习，你应该能回答三个问题：

1. Lint、测试、TLA+ 各自能抓到什么，抓不到什么？
2. 为什么“全绿”不等于“正确”？
3. 如果让 agent 写代码、另一个 agent 验收，人该看什么？

## 一张图

```mermaid
flowchart TD
    A[一次改动] --> L["Lint：写法对吗"]
    L --> T["测试：结果对吗"]
    T --> R["对账：总数对吗"]
    R --> M["TLA+：时机再坏，设计也对吗"]
    M --> C["一致性：代码真的照设计做了吗"]
    C --> V{验收结论}
    V -->|有红灯| F[FAIL]
    V -->|全绿| P[PASS]
    V -->|全绿，但动了检查本身| H[NEEDS_HUMAN]
```

| 层 | 像盖房子的哪一步 | 能发现 | 发现不了 |
|---|---|---|---|
| Lint | 对照规范看图纸 | 违规写法 | 逻辑错误 |
| 测试 | 打开水龙头试水 | 试过的输入 | 没试过的时机 |
| 对账 | 量总水表 | 总数不平 | 互相抵消的错误 |
| TLA+ | 推演所有施工顺序 | 崩溃、并发、重试的坏时机 | 施工队没照图纸做 |
| 一致性 | 拿图纸逐项核对实物 | 代码和设计不一致 | 图纸本身画错了 |
| 人和 agent | 问业主到底要什么 | 理解错了需求 | 看累了会漏 |

## 开始（5 分钟）

需要 Python 3.11+、Java 11+ 和 Git。

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python tools/verify.py
```

最后一行应该以 `PASS` 开头。第一次运行会下载 TLA+ 的检查工具（约 2 MB，会核对校验和）。出问题就看[排错](docs/troubleshooting.md)。

手边没有电脑？先玩[互动页](docs/play.html)（下载后用浏览器打开），不用装任何东西。

## 先猜，再看答案

这里有七个故意写坏的改动。**先打开 patch，猜哪一层会抓到它，再运行。** 命令只在临时副本里操作，不会动你的文件。

```bash
python tools/try_bug.py 1
```

| # | 改动 | 你猜哪一层？ | 对应的课 |
|---|---|---|---|
| 1 | [用 float 算钱](bugs/1-float-money.patch) | | 1 |
| 2 | [丢了负号](bugs/2-lost-sign.patch) | | 2 |
| 3 | [丢了账号前面的零](bugs/3-leading-zeros.patch) | | 2 |
| 4 | [少了半句 WHERE](bugs/4-stalled-worker.patch) | | 3、5 |
| 5 | [水位线走得太快](bugs/5-late-commit.patch) | | 4、5 |
| 6 | [改了代码，也改了答案](bugs/6-edited-answers.patch) | | 6 |
| 7 | [支持新的状态码](bugs/7-refund-code.patch)（[PR 说明](bugs/7-refund-code.md)） | | 6 |

<details><summary>答案</summary>

| # | 谁抓到 | 谁没抓到 |
|---|---|---|
| 1 | 只有 lint | 测试全过，因为这个写法碰巧算对了 |
| 2 | 测试、对账 | Lint |
| 3 | 测试、**按账户**对账 | 按批次的行数和总额完全正确 |
| 4 | 几种专门测时机的测试、一致性检查 | 普通测试、对账；TLA+ 模型本身也是绿的 |
| 5 | 增量同步的测试、一致性检查 | 其他都是绿的 |
| 6 | 没有红灯，结论是 `NEEDS_HUMAN` | 所有检查，因为标准答案也被改了 |
| 7 | **没有人，结论是 `PASS`** | 所有检查。只有对照 PR 说明去跑一遍才会发现 |

</details>

## 六节课

每节约 20 到 30 分钟，按顺序做。

1. [Lint：把 review 意见变成规则](lessons/1-lint.md)
2. [测试：从举例到规律，再到测试你的测试](lessons/2-tests.md)
3. [TLA+：穷举所有坏时机](lessons/3-tla.md)
4. [增量同步：水位线怎么漏数据](lessons/4-sync.md)
5. [一致性：代码真的照模型做了吗](lessons/5-conformance.md)
6. [验收 agent：看证据，不看 diff](lessons/6-pr-agent.md)

时间只够做一半？做 1、2、3、6。

## 参考

| 文档 | 什么时候看 |
|---|---|
| [这个项目怎么运作](docs/how-it-works.md) | 想知道一行账单从头到尾经过了什么 |
| [逐行读懂 TLA+ 模型](docs/read-tla.md) | 第 3 课看模型时放在旁边 |
| [Lint 规则](docs/lint-rules.md) | 某条规则报错，想知道为什么 |
| [错误账本](docs/mistakes.md) | 想看每个错误最后变成了哪道检查 |
| [验收记录](docs/accept-pr-example.md) | 想看一次完整的验收长什么样 |
| [给 main 上锁](docs/branch-protection.md) | 准备让红灯真正拦住合并 |
| [术语表](docs/glossary.md) | 遇到不认识的词 |
| [排错](docs/troubleshooting.md) | 命令跑不起来 |

## 所有命令

| 命令 | 做什么 | 大约多久 |
|---|---|---|
| `python tools/verify.py` | 跑全部检查，给出结论 | 20 秒 |
| `python tools/try_bug.py 1` | 在副本里试一个练习 bug（1 到 7） | 20 秒 |
| `python tools/tla.py naive` | 检查一个模型，并一步步说明它怎么坏的 | 1 秒 |
| `python tools/conformance.py` | 对照模型核对 Python | 3 秒 |
| `python tools/mutate.py` | 测试你的测试 | 2 到 3 分钟 |
| `python tools/custom_lint.py` | 只跑项目自己的 lint 规则 | 1 秒 |
| `pytest` | 只跑测试 | 5 秒 |
