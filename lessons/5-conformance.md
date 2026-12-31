# 第 5 课：一致性，代码真的照模型做了吗

TLA+ 有一个很大的洞：**TLC 从来没读过你的 Python。** 模型可以完美，代码可以全错，TLC 照样说通过。

就像图纸通过了审核，不代表施工队照着图纸盖了。

## 亲眼看看这个洞

```bash
python tools/try_bug.py 4
```

这个 bug 删掉了 `loader.py` 里的 `AND state = 'claimed'`。看 `guarded must hold` 那一行：**绿的**。模型没变，所以 TLC 没有意见。

抓到它的是另一行：`code follows the model`。

## 它怎么做到的

```bash
python tools/conformance.py
```

```text
BatchLoad: code and model agree on all 28 steps between 18 states
WatermarkSync: code and model agree on all 450 steps between 242 states
```

过程分三步：

```mermaid
flowchart LR
    A["TLC 列出一个小模型的<br/>每个状态和每一步"] --> B["在真代码上<br/>把每一步都走一遍"]
    B --> C["每走一步就比较<br/>模型说的 = 数据库里的？"]
```

1. TLC 能把整张“棋局图”导出成文件：18 个局面，28 条走法。
2. 对每一条走法，新建一个空数据库，先走到出发的局面，再走这一步。模型说 `Claim`，就调用 `loader.claim()`；说 `GuardedCommit`，就调用 `loader.commit_batch()`；说 `Crash`，就让 worker 忘掉手里的批次。
3. 每走一步都比较：模型说状态是 `done`、写了 1 次，数据库里真的是这样吗？

bug 4 的结果是：

```text
BatchLoad: after Claim -> Claim -> GuardedCommit -> GuardedCommit:
model says ('done', 1), the database says ('done', 2)
```

它直接告诉你按什么顺序操作会出错，以及两边差在哪。

翻译的部分在 [`tools/conformance.py`](../tools/conformance.py) 的 `LoaderDriver` 和 `SyncDriver`，各三四十行。想给自己的模型做一个，照着写就行。

## 和回放测试有什么不同

`tests/test_tla_replay.py` 是手工把 TLC 找到的坏顺序写成测试。两者都有用：

| | 回放测试 | 一致性检查 |
|---|---|---|
| 覆盖 | 几个著名的坏顺序 | 小模型里的每一步 |
| 需要 Java | 不需要 | 需要 |
| 出错时 | 一眼看懂 | 需要对照模型看 |
| 适合 | 说明“为什么有这段代码” | 防止代码和模型慢慢走散 |

## 它仍然保证不了的

- **只覆盖小模型。** 这里是 2 个 worker、1 个批次。
- **只比较我们选中的东西。** 比较的是状态和写入次数，不比较金额对不对，那是测试的事。
- **翻译本身可能写错。** 比如 `Crash` 只是让 worker 忘掉批次，没有真的杀掉进程。提交到一半崩溃的情况，由 `test_crash_in_the_middle_of_a_load_leaves_nothing_behind` 负责。
- **模拟是一步一步来的。** 两个进程真正同时写数据库，要靠数据库自己的锁来保证。

## 练习

1. 把 `loader.py` 里 `claim` 的 `lease_until <= ?` 改成 `lease_until < ?`，运行一致性检查。它会说什么？
2. 给模型加一个新动作：worker 可以主动放弃手里的批次。先别看答案，猜猜 TLC 会怎么说。

```tla
GiveUp(w) ==
    /\ pc[w] = "working"
    /\ Release(w)
    /\ UNCHANGED <<status, copies, crashes, stalls>>
```

把它放在 `AllDone ==` 前面，再把 `Next` 里的 `Finish(w) \/ Crash(w)` 改成 `Finish(w) \/ Crash(w) \/ GiveUp(w)`。然后运行一致性检查。

做完用 `git restore .` 还原。它会丢掉所有没提交的改动。

<details><summary>答案</summary>

1. 会报不一致：`after Claim -> Claim -> GuardedCommit: model says ('done', 1), the database says ('claimed', 0)`。模型说第二个 worker 可以接手，代码却没让它领到，所以它没有批次可以提交。
2. 在核对代码之前，TLC 就先拦住了：`Temporal properties were violated`。worker 可以领取、放弃、再领取、再放弃，**永远循环下去**，批次永远加载不完。这就是第 3 课说的活性。数据没有重复也没有丢，安全性全部满足，但系统是坏的。

   如果把 `spec/cfg/guarded_conformance.cfg` 最后两行（`PROPERTIES` 和 `EventuallyLoaded`）删掉再跑，会看到另一个报错：`the model has a step this driver does not know: GiveUp`。模型多了一步，翻译的部分必须跟着更新，不会悄悄跳过。

</details>

## 带走一句话

模型证明设计是对的，一致性检查证明你写的真的是那个设计。
