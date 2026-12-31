# 第 4 课：验收 agent，看证据，不看 diff

Agent 一天能写很多 PR，人读不过来。所以人不再逐行读 diff，而是设计检查，再看证据。

## 看一看

```bash
python tools/verify.py --base origin/main
```

脚本把前三课的检查全跑一遍，写出 `evidence/report.md`，结论有三种：

| 结论 | 意思 | 谁来决定 |
|---|---|---|
| `FAIL` | 有红灯 | 作者（人或 agent）自己去修 |
| `PASS` | 全绿，检查本身没被动过 | 可以快速合并 |
| `NEEDS_HUMAN` | 全绿，但改了测试、规则、模型或总数 | 必须有人看 |

报告里还有一处容易忽略：`naive must be duplicates`。验收时会特意跑两个**已知有问题**的模型，确认 TLC 仍然抓得到。如果哪天抓不到了，说明检查失灵了，就像定期按一下烟雾报警器的测试键。

## 弄坏它

```bash
python tools/try_bug.py 4
```

这个改动的 bug 和第 3 课一样，但同时删掉了会报警的测试，于是九项检查全绿。

这是让 agent 自主工作时最该防的事：你要求“让检查变绿”，删掉检查也能变绿。应对办法是把“改代码”和“改判断标准”分开，后者必须由人来看。

## 哪些事交给脚本，哪些交给 agent

| 交给脚本 | 交给 agent |
|---|---|
| 有确定答案的：格式、测试、对账、TLC | 需要判断的：改动和 PR 描述相符吗？模型还和代码一致吗？ |

[`accept-pr` skill](../.claude/skills/accept-pr/SKILL.md) 就是按这个分工写的：agent 先跑脚本，再查脚本看不到的地方，发现问题要用失败的测试来证明，最后由人决定是否合并。

在这个 repo 里打开 Claude Code，说：

> 用 accept-pr 验收当前分支

## 练习：走一遍完整流程

提一个带 bug 的 PR，看 CI 把它拦下来。

```bash
git switch main && git pull
git switch -c practice-bug-2
git apply bugs/2-lost-sign.patch
git commit -am "Simplify amount parsing"
git push -u origin practice-bug-2
```

在 GitHub 上开 PR，打开 Checks 里的 `verify`，看它附上的证据报告。然后修好 bug 再推一次，看它变绿。最后换成 `bugs/4-green-by-cheating.patch` 再来一遍：CI 是绿的，但报告写着 `NEEDS_HUMAN`。

## 这套验收还缺什么

- **CI 绿灯不会强制拦人。** `NEEDS_HUMAN` 只写在报告里。而且 CI 跑的是 PR 自己带来的 `verify.py`，所以一个 PR 理论上可以把脚本也改掉。真正上锁要在 GitHub 设置里打开 branch protection，并用 CODEOWNERS 保护这些文件。
- **没有检查的地方，全绿也不代表对。** 比如 `P` 是否真的等于 `paid`，只有业务方知道。
- **这里没有自动合并。** 先看一段时间：它说 `PASS` 的改动，你事后抽查是否真的没问题。信任够了再放权。

## 用到真实的数据迁移

1. 先做对账。让旧系统给出独立的行数和总额，不要用自己的代码算。
2. 把 review 里反复出现的意见变成 lint。
3. 给金额、日期这类转换写性质测试。
4. 只有遇到重试、并发、增量同步时才写 TLA+。
5. 写生产库这一步不可逆，由人来批准。

## 带走一句话

别问“这段代码看起来对吗”，要问“什么证据能让我相信它是对的”。
