# 从 lint 到 TLA+，再到验收 agent

一个可以动手弄坏的小项目。场景是数据迁移：把旧系统的账单搬进新系统，一分钱不能差，一行不能多、不能少。数据全是虚构的。

```mermaid
flowchart LR
    A[一次改动] --> L[Lint<br/>写法对吗]
    L --> T[测试<br/>结果对吗]
    T --> R[对账<br/>总数对吗]
    R --> M[TLA+<br/>时机再坏也对吗]
    M --> V{验收结论}
    V -->|有红灯| F[FAIL]
    V -->|全绿| P[PASS]
    V -->|全绿，但改了检查本身| H[NEEDS_HUMAN]
```

| 层 | 像盖房子的哪一步 | 能发现 | 发现不了 |
|---|---|---|---|
| Lint | 对照规范看图纸 | 违规写法 | 逻辑错误 |
| 测试 | 打开水龙头试水 | 你想到的输入 | 你没想到的时机 |
| 对账 | 量总水表 | 总数不平 | 互相抵消的错误 |
| TLA+ | 推演所有施工顺序 | 崩溃、并发、重试的坏时机 | 代码和模型不一致 |

## 开始（5 分钟）

需要 Python 3.11+、Java 11+ 和 Git。

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python tools/verify.py
```

最后一行应该是 `PASS`。第一次运行会下载 TLA+ 的检查工具（约 2 MB，会核对校验和）。

不想装环境的话，也可以直接看 PR 页面的 Checks，每次运行都附有同一份证据报告。

## 先猜，再看答案

这里有四个故意写坏的改动。**运行之前，先打开 patch 猜一猜哪一层会抓到它。** 命令只在临时副本里操作，不会动你的文件。

```bash
python tools/try_bug.py 1
```

| # | 改动 | 你猜哪一层？ |
|---|---|---|
| 1 | [用 float 算钱](bugs/1-float-money.patch) | |
| 2 | [丢了负号](bugs/2-lost-sign.patch) | |
| 3 | [少了半句 WHERE](bugs/3-stalled-worker.patch) | |
| 4 | [和 3 一样，但全部绿灯](bugs/4-green-by-cheating.patch) | |

<details><summary>答案</summary>

1. **只有 lint。** 所有测试都通过，因为这个写法碰巧算对了。
2. **测试和对账。** 语法完全合规，lint 看不出来。
3. **由 TLA+ 反例写成的测试。** 普通测试和对账都是绿的。
4. **没有红灯。** 它删掉了会报警的测试。验收脚本发现检查本身被改了，结论是 `NEEDS_HUMAN`。

</details>

## 四节课

每节约 20 到 30 分钟，按顺序做。

1. [Lint：把 review 意见变成规则](lessons/1-lint.md)
2. [测试：从举例到规律](lessons/2-tests.md)
3. [TLA+：穷举所有坏时机](lessons/3-tla.md)
4. [验收 agent：看证据，不看 diff](lessons/4-pr-agent.md)

## 代码地图

| 位置 | 内容 |
|---|---|
| `data/` | 旧系统导出的账单，和旧系统自己报的总数 |
| `src/conversion/transform.py` | 清洗一行：金额、日期、状态 |
| `src/conversion/loader.py` | 领取批次、提交批次 |
| `src/conversion/unsafe_loaders.py` | 两种有问题的提交方式，第 3 课用 |
| `src/conversion/pipeline.py` | 串起全流程并对账 |
| `spec/BatchLoad.tla` | 批次加载的 TLA+ 模型 |
| `tools/verify.py` | 验收脚本，人、agent、CI 用同一个 |
| `.claude/skills/accept-pr/` | 给 agent 的验收步骤 |
