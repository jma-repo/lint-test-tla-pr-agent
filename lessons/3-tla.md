# 第 3 课：TLA+，穷举所有坏时机

前两课查的是“输入”。这一课查的是“时机”：程序在最倒霉的一刻崩溃、卡住、重试，结果还对吗？

## 场景

几个 worker 一起加载批次。每个 worker 领一个批次，拿到 60 秒的租约。租约到期还没完成，别人就可以接手。

怎样算完成？有三种写法：

| 模式 | 写法 | 你猜安全吗？ |
|---|---|---|
| `naive` | 先写数据，再标记完成，分两步 | |
| `atomic` | 两步放进同一个事务 | |
| `guarded` | 同一个事务，并且先确认批次还没完成 | |

先猜一猜，再往下看。也可以在[互动页](../docs/play.html)里自己当调度员，试着把数据弄重复。

## TLA+ 是什么

用下棋来比喻：

- **棋盘**：系统此刻的状态，比如“B1 被领走了，数据写了 0 次”。
- **走法**：允许发生的动作，比如领取、写入、崩溃。
- **规则**：绝不能出现的局面，比如“同一批数据写了两次”。

你写下棋盘、走法和规则，TLC 这个工具就把**所有可能的棋局**都下一遍，看有没有哪一局走到了不该出现的局面。

它检查的是你对系统的描述，不是系统本身。这一点第 5 课会专门处理。

## 看一看

模型在 [`spec/BatchLoad.tla`](../spec/BatchLoad.tla)，约 120 行。第一次看不用全懂，把[逐行讲解](../docs/read-tla.md)放在旁边对照。

```bash
python tools/tla.py naive
python tools/tla.py atomic
python tools/tla.py guarded
```

输出是一局棋的完整记录，每步只显示变化的部分。比如 `naive`：

```text
1. Claim          w1 领取 b1
2. NaiveWrite     copies = 1，数据写进去了
3. Crash          还没标记完成就崩了
4. Claim          w1 重启，租约已到期，又领到 b1
5. NaiveWrite     copies = 2，重复了
```

（上面的中文说明是我加的，工具输出的是变量的值。）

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

## 随机测试不行吗

行，但靠运气。`tests/test_schedules.py` 随机安排两个 worker 的先后顺序。拿有问题的 `atomic` 做实验，每次最多试这么多组随机顺序，各重复 40 次：

| 每次尝试的组数 | 40 次里有几次找到 bug |
|---|---|
| 20 | 9 |
| 50 | 19 |
| 100 | 19 |
| 200 | 35 |
| 500 | 36 |

TLC 每次都找到，因为它不靠运气，而是全部走一遍。

反过来，随机测试跑的是**真代码**，TLC 跑的是**模型**。所以两个都要。

## 练习

1. 把 `spec/cfg/atomic.cfg` 里的 `MaxStalls` 改成 0，再运行 `atomic`。结果变了吗？说明什么？
2. 把 `BatchLoad.tla` 里 `GuardedCommit` 的 `IF status[holding[w]] = "claimed"` 改成 `IF TRUE`，再运行 `guarded`。
3. 给 `invoice` 表加上 `UNIQUE (batch_id, legacy_id)`，还需要 `guarded` 吗？

改完后工具会标出 `<-- NOT EXPECTED`，意思是结果和原来预期的不同，这正是你要看的。做完用 `git restore spec` 还原。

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
