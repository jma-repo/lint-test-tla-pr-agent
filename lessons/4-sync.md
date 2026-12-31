# 第 4 课：增量同步，水位线怎么漏数据

第一次全量搬完以后，旧系统还在用，每天都有新改动。于是需要增量同步：只搬上次之后变过的数据。

最常见的做法是**水位线**（watermark）：记住上次搬到了哪个时间，下次只读比它新的。

```sql
SELECT ... FROM source WHERE updated_at > :watermark
```

看起来没问题。它会漏数据，而且不报错。

## 漏在哪里

关键在于：`updated_at` 是**写入那一刻**盖的章，但别人要等**事务提交后**才看得见这一行。所以，一个旧的时间戳可能很晚才出现。

用邮局打比方：信封上的邮戳是 9:00，但信在邮车里堵了一小时，10:00 才到。你 9:30 查过信箱，记下“9:30 以前的都看过了”。那封 9:00 的信，你永远不会再去找。

```mermaid
sequenceDiagram
    participant A as 事务 c1
    participant B as 事务 c2
    participant S as 同步任务
    A->>A: 时刻 0：写入，updated_at = 0，还没提交
    B->>B: 时刻 1：写入并提交，updated_at = 1
    S->>S: 读到 c2，水位线推到 1
    A->>A: 现在才提交
    S->>S: 下次只读 updated_at > 1，c1 永远漏掉
```

麻烦的是它很难被发现：行数只差一两行，重跑一次也不会补上，测试环境里又没有这么长的事务。

## 看一看

```bash
python tools/tla.py sync_naive
python tools/tla.py sync_lookback_1
python tools/tla.py sync_lookback_2
python tools/tla.py sync_safe
```

模型在 [`spec/WatermarkSync.tla`](../spec/WatermarkSync.tla)，不到 80 行。上一课的符号够你读懂它。规则只有一条：

> `NothingSkipped`：已经提交、又落在读取线以下的数据，必须已经搬过了。

因为读取线以下的，以后再也不会读。

## 四个结果

| 模型 | 做法 | 结果 |
|---|---|---|
| `sync_naive` | 水位线 = 见过的最新时间 | 漏 |
| `sync_lookback_1` | 每次往回多读 1 格，事务最长 1 格 | **还是漏** |
| `sync_lookback_2` | 每次往回多读 2 格，事务最长 1 格 | 不漏 |
| `sync_safe` | 水位线停在最老的未提交事务之前 | 不漏 |

**`sync_naive` 比想象中更脆弱。** TLC 给出的反例甚至不需要长事务，全部发生在同一个时刻：

```text
Begin -> Commit -> Begin -> Pull -> Commit
```

c1 和 c2 的时间戳一样。c1 先提交并被读走，水位线停在这个时刻；c2 随后提交，而 `updated_at > 水位线` 不包括相等的情况。时间戳精度越粗，越容易碰上。

**`sync_lookback_1` 是最值得记住的一个。** “往回多读一点”是很常见的补救办法。直觉会说：事务最长 1 分钟，那就往回读 1 分钟。TLC 找到了反例，因为 `>` 又一次漏掉了刚好相等的那一格。窗口必须**大于**最长事务，等于都不行。

而且 `sync_lookback_2` 的安全有一个前提：**没有事务超过你假设的长度**。哪天有人跑了一个大批量更新，前提不成立，数据就悄悄漏了。

**`sync_safe` 不靠假设。** 它问数据库：“现在最老的、还没提交的事务是从什么时候开始的？”水位线就停在那之前。代价是，只要有一个事务一直不提交，水位线就一直不动。

## 对应的代码

[`sync.py`](../src/conversion/sync.py) 里有两个函数：`pull` 是安全的写法，`pull_lookback` 是往回多读的写法。

两种写法都会重复读到一些行，所以写入时必须**可以重复执行**：

```sql
INSERT INTO synced_change ... ON CONFLICT (change_id) DO NOTHING
```

这叫幂等：做一次和做十次，结果一样。**“宁可多读，写入幂等”**，是增量同步里最该记住的一句话。

真实系统里如果源行会被反复修改，就不能只是 `DO NOTHING`，而要用新值更新。这个练习项目只管“有没有漏”，做了简化。

## 弄坏它

```bash
python tools/try_bug.py 5
```

这个 bug 去掉了“等最老的未提交事务”。看看是谁报警的。

## 放到真实系统

先问清楚三件事：

1. 源表的时间戳是谁盖的？写入时还是提交时？精度是多少？
2. 数据库能不能告诉你最老的未提交事务？很多数据库都有办法，查一下你用的那个版本的文档。
3. 能不能改用基于日志的变更捕获（CDC）？日志按提交顺序排列，天然避开了这个问题。

如果都不行，就用“往回多读 + 幂等写入”，再定期做一次全量对账兜底。

## 练习

1. 把 `spec/cfg/sync_lookback_2.cfg` 里的 `MaxOpen` 从 1 改成 2，再运行。为什么又漏了？
2. 把 `src/conversion/sync.py` 的 `copy_changes` 里 `updated_at > ?` 改成 `updated_at >= ?`，`lag=1` 够用了吗？跑 `pytest tests/test_sync.py` 看看。这样改有代价吗？

做完用 `git restore spec src` 还原。

<details><summary>答案</summary>

1. 事务最长 2 格，窗口也是 2 格，又变成了“刚好相等”。
2. 够了。`test_a_lag_as_long_as_the_transaction_is_still_too_short` 会变红，因为它断言的是“会漏”，而现在不漏了。代价是每次都会重读水位线那一刻的数据，不过写入是幂等的，所以没关系。

</details>

## 带走一句话

时间戳告诉你它什么时候写的，不告诉你它什么时候能看见。
