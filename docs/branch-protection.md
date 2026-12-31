# 给 main 上锁

现在的 CI 会告诉你结论，但不会阻止任何人合并。要让它真的拦人，需要在 GitHub 上改设置。这是你的 repo 设置，所以没有替你改。

## 步骤

GitHub 的界面会变，名称对不上时以[官方文档](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository)为准。

1. 打开 repo 的 **Settings → Rules → Rulesets**，新建一个针对分支的规则。
2. 目标选默认分支（`main`）。
3. 打开这几项：
   - 合并前必须开 pull request
   - 必须通过状态检查，选 `verify` 和 `mutation`
   - 必须由 code owner 审批
   - 禁止强制推送
4. 把状态改成启用，然后保存。

## 每一项挡住什么

| 设置 | 挡住 |
|---|---|
| 必须开 PR | 直接推到 `main`，绕过所有检查 |
| 必须通过检查 | 带着红灯合并 |
| code owner 审批 | 改了测试或规则却没人看，也就是练习 bug 6 |

受保护的文件列在 [`.github/CODEOWNERS`](../.github/CODEOWNERS)，和 `tools/verify.py` 里的清单对应。

## 只有一个人的 repo 要注意

GitHub 不允许你审批自己的 PR。如果 PR 是用你自己的账号开的，“code owner 审批”会把你自己也锁在外面。可以选一种：

- 给自己（管理员）留一个绕过权限，用的时候心里有数。
- 先不开这一项，只看报告里的 `NEEDS_HUMAN`。
- 让 agent 用另一个账号开 PR，你来审批。
