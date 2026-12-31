# 第 3 课：TLA+，穷举所有坏时机

前两层查的是“输入”。这一课查的是“时机”：程序在最倒霉的一刻崩溃、卡住、重试，结果还对吗？

## 场景

几个 worker 一起加载批次。每个 worker 领一个批次，拿到 60 秒的租约。租约到期还没完成，别人就可以接手。

怎样算完成？有三种写法：

| 模式 | 写法 | 安全吗？ |
|---|---|---|
| `naive` | 先写数据，再标记完成，分两步 | |
| `atomic` | 两步放进同一个事务 | |
| `guarded` | 同一个事务，并且先确认批次还没完成 | |

先猜一猜，再往下看。

## 看一看

[`spec/BatchLoad.tla`](../spec/BatchLoad.tla) 就是这个场景的模型。不用全看懂，先会读三样东西：

- **状态**：`status` 是批次状态，`copies` 是这批数据被写入了几次。
- **动作**：`Claim`、`NaiveWrite`、`Crash` 等。带撇号的 `copies'` 表示动作**之后**的值。
- **规则**：`NoDuplicates` 说的是“任何时候，任何批次最多写入一次”。

TLC 这个工具会从初始状态出发，把所有动作按所有顺序都走一遍，每到一个状态就检查规则。

```bash
python tools/tla.py naive
python tools/tla.py atomic
python tools/tla.py guarded
```

## 三个结果

**`naive` 有问题：崩在两步之间。**

```mermaid
sequenceDiagram
    participant W as worker
    participant T as 目标表
    participant C as 批次状态
    W->>C: 领取 B1
    W->>T: 写入 B1
    Note over W: 崩溃，还没标记完成
    W->>C: 重启，租约到期后再次领取 B1
    W->>T: 又写入一次 B1
```

**`atomic` 也有问题：没人崩溃，只是卡住了。**

```mermaid
sequenceDiagram
    participant W1 as worker 1
    participant W2 as worker 2
    participant D as 数据库
    W1->>D: 领取 B1
    Note over W1: 卡住超过 60 秒
    W2->>D: 租约到期，接手 B1
    W1->>D: 醒来，写入并标记完成
    W2->>D: 也写入并标记完成
```

很多人觉得“放进事务就安全了”。事务保证的是一个 worker 的两步不会只做一半，管不了两个 worker 各做一遍。

**`guarded` 通过。** 3 个 worker、2 个批次、最多 2 次崩溃和 2 次卡住，一共 591 个不同状态，没有一个违反规则。TLC 还检查了 `EventuallyLoaded`：所有批次最终都会加载完，不会永远卡着。

关键只有一句 SQL，在 [`loader.py`](../src/conversion/loader.py)：

```sql
UPDATE batch_control SET state = 'done' WHERE batch_id = ? AND state = 'claimed'
```

更新到 0 行，说明别人已经做完了，这次就什么都不写。

## 弄坏它

```bash
python tools/try_bug.py 3
```

这个 bug 删掉了 `AND state = 'claimed'`。留意两件事：

1. 普通测试和对账全绿。只有 `tests/test_tla_replay.py` 报错，它把 TLC 找到的坏顺序在真代码上重演了一遍。
2. **TLA+ 那三行也是绿的。** TLC 检查的是模型，它根本没读你的 Python。

所以完整的用法是：

```mermaid
flowchart LR
    A[写模型] --> B[TLC 找到坏顺序] --> C[改设计] --> D[写代码] --> E[把坏顺序写成测试]
```

最后一步最容易漏掉，但只有它把模型和代码连在一起。

## 练习

1. 把 `spec/atomic.cfg` 里的 `MaxStalls` 改成 0，再运行 `atomic`。结果变了吗？说明什么？
2. 把 `BatchLoad.tla` 里 `GuardedCommit` 的 `IF status[holding[w]] = "claimed"` 改成 `IF TRUE`，再运行 `guarded`。
3. 给 `invoice` 表加上 `UNIQUE (batch_id, legacy_id)`，还需要 `guarded` 吗？

做完用 `git checkout spec sql` 还原。

<details><summary>答案</summary>

1. 变成安全了。模型只会检查你允许发生的事。假设“worker 绝不会卡住”，它就不会告诉你卡住的后果。读别人的模型，先看它假设了什么。
2. TLC 立刻找到重复写入，因为它又变回了 `atomic`。
3. 两个都要更好。唯一约束是最后一道门，能挡住重复数据，但第二个 worker 会收到一个报错，你还得处理它。`guarded` 让它安静地退出。真实系统里常常两个都用。

</details>

## 什么时候值得用

适合：重试、并发、增量同步、断点续传、两个系统之间保持一致。

不适合：字段映射、格式转换。这些用测试和对账就够了。

## 带走一句话

测试问“这次对不对”，TLA+ 问“有没有哪种顺序会错”。
