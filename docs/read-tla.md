# 逐行读懂 BatchLoad.tla

配合 [`spec/BatchLoad.tla`](../spec/BatchLoad.tla) 看。读完这一篇，另一个模型 `WatermarkSync.tla` 你应该能自己读懂。

## 符号速查

| 写法 | 读作 | Python 里类似 |
|---|---|---|
| `/\` | 并且 | `and` |
| `\/` | 或者 | `or` |
| `~P` | 不是 P | `not P` |
| `P => Q` | 如果 P，那么 Q | `not P or Q` |
| `x = 1` | x 等于 1（是判断，不是赋值） | `x == 1` |
| `x # 1` | x 不等于 1 | `x != 1` |
| `x'` | 这一步**之后**的 x | 没有对应 |
| `\A w \in S : P` | S 里每个 w 都满足 P | `all(P for w in S)` |
| `\E w \in S : P` | S 里至少有一个 w 满足 P | `any(P for w in S)` |
| `[b \in S \|-> 0]` | 每个 b 对应 0 的一张表 | `{b: 0 for b in S}` |
| `f[b]` | 查表 | `f[b]` |
| `[f EXCEPT ![b] = 1]` | 和 f 一样，只是 b 那格变成 1 | `{**f, b: 1}` |
| `@` | 那一格原来的值 | `f[b]` |
| `UNCHANGED x` | x 这一步不变 | |
| `{c \in S : P}` | S 里满足 P 的那些 | `{c for c in S if P}` |
| `A \union B` | 并集 | `A \| B` |
| `CHOOSE x \in S : P` | 取 S 里满足 P 的那一个 | `next(x for x in S if P)` |
| `[]P` | 永远 P | |
| `<>P` | 总有一天 P | |

最容易卡住的是 `=` 和 `'`。TLA+ 不“执行”任何东西，它在**描述前后两张照片的关系**。`copies' = copies + 1` 的意思是：后一张照片里的 copies，比前一张大 1。

## 第一部分：旋钮

```tla
CONSTANTS Workers, Batches, Mode, MaxCrashes, MaxStalls
```

这些值在 `spec/cfg/*.cfg` 里设定。同一个模型配不同的 cfg，就是 `naive`、`atomic`、`guarded` 三次检查。

为什么要限制崩溃次数？不设上限，可能的情况就无穷多，永远跑不完。经验上，大部分设计错误在很小的规模里就会露出来：两个 worker、一个批次就够了。但这是经验，不是保证。

## 第二部分：棋盘

```tla
VARIABLES status, copies, pc, holding, crashes, stalls
```

| 变量 | 意思 | 在 Python 里是 |
|---|---|---|
| `status[b]` | 批次状态 | `batch_control.state` |
| `copies[b]` | 这批数据写入了几次 | 数 `invoice` 表 |
| `pc[w]` | worker 做到哪一步了 | 程序执行到哪一行 |
| `holding[w]` | worker **以为**自己拿着哪个批次 | 内存里的 `batch_id` |

注意“以为”。worker 1 卡住以后，批次已经被别人接手，但它自己不知道。bug 就藏在这里。

## 第三部分：开局

```tla
Init ==
    /\ status = [b \in Batches |-> "pending"]
    /\ copies = [b \in Batches |-> 0]
    ...
```

所有批次都在等待，一次都没写过，所有 worker 都闲着。

## 第四部分：走法

每个走法分两半：**什么时候可以走**（没有撇号），和**走完变成什么样**（有撇号）。

```tla
NaiveWrite(w) ==
    /\ Mode = "naive"                                  \* 可以走的条件
    /\ pc[w] = "working"                               \* 可以走的条件
    /\ copies' = [copies EXCEPT ![holding[w]] = @ + 1]  \* 写入次数加 1
    /\ pc' = [pc EXCEPT ![w] = "written"]              \* 这个 worker 进到下一步
    /\ UNCHANGED <<status, holding, crashes, stalls>>  \* 其他都不动
```

`UNCHANGED` 必须写。没提到的变量，TLA+ 不会当成不变，而会当成“可以变成任何值”，TLC 遇到会直接报错。

`Claim` 比较长，因为领取有三种情况：

```tla
\/ status[b] = "pending"                              批次没人领
\/ status[b] = "claimed" /\ ~HeldByLiveWorker(b)      领的人已经崩了
\/ status[b] = "claimed" /\ HeldByLiveWorker(b) ...   领的人还活着，但租约到期了
```

模型里没有“60 秒”。它只说“租约**有可能**在任何时候到期”。这样更严格：不管 60 秒设得对不对，设计都要扛得住。

`GuardedCommit` 的 `IF` 就是那句关键的 `AND state = 'claimed'`：

```tla
IF status[holding[w]] = "claimed"
THEN 写入数据，标记完成
ELSE 什么都不改
```

## 第五部分：所有走法合在一起

```tla
Next ==
    \/ \E w \in Workers, b \in Batches : Claim(w, b)
    \/ \E w \in Workers : Finish(w) \/ Crash(w)
    \/ Finished
```

每一步，由某个 worker 走某一种走法。选哪个、走哪种，这里没有规定，所以 TLC 会全部试一遍。

```tla
Spec ==
    /\ Init
    /\ [][Next]_vars
    /\ WF_vars(...)
```

从 `Init` 开始，之后每一步都是 `Next`（或者什么都没变）。`WF` 是公平性：一件事如果一直都能做，就迟早会做。没有它，“大家永远发呆”也算一局合法的棋，就没法证明“最终会加载完”。

## 第六部分：规则

```tla
NoDuplicates == \A b \in Batches : copies[b] <= 1
NoLoss == \A b \in Batches : status[b] = "done" => copies[b] >= 1
EventuallyLoaded == <>AllDone
```

- 前两条是**安全性**：坏事永远不发生。违反时 TLC 给出一局走到坏局面的棋。
- 第三条是**活性**：好事最终会发生。

只写安全性不够。一个什么都不做的程序，永远不会写重复，但也永远不会完成。

## 看 TLC 的原始输出

`tools/tla.py` 把输出整理过了。想看原样：

```bash
cd spec
java -cp ../.cache/tla2tools-1.7.4.jar tlc2.TLC -deadlock -metadir /tmp/tlc -config cfg/naive.cfg BatchLoad.tla
```

`-deadlock` 的意思是**不要**检查死锁（名字有点反直觉）。这里的模型都有上限，走到头很正常。
