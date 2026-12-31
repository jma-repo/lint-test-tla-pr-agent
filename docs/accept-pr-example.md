# 验收记录：练习 bug 7

这是写教程时按 `accept-pr` 的步骤实际走的一遍。命令和输出都是真的。需要说明的是，bug 是我自己放的，所以这份记录演示的是**方法**，不能证明 agent 独立时也一定能发现。第 6 课的练习 4 就是让你去试这一点。

## 要验收的 PR

> **Support status code R**
>
> The legacy system uses `R` for payments that were returned by the bank, so the customer still owes the money. Rows with `R` were rejected as "unknown status". This change converts them.

改动只有一行：

```diff
-STATUS = {"P": "paid", "O": "open", "V": "void"}
+STATUS = {"P": "paid", "O": "open", "V": "void", "R": "paid"}
```

## 第 1 步：跑脚本

```text
$ python tools/verify.py --base HEAD~1
PASS  (evidence/report.md)
```

没有红灯，也没有动受保护的文件。很多流程到这里就合并了。

## 第 2 步：把说明拆成可以验证的主张

| 说明里的话 | 怎么验证 | 结果 |
|---|---|---|
| 以前 `R` 会被拒收 | 看改动前的 `STATUS` | 属实，表里没有 `R` |
| 现在能转换了 | 跑一行 `R` | 属实 |
| 客户仍然欠钱 | 看转换后的状态 | **不符** |

## 第 3 步：真的跑一遍

```text
$ PYTHONPATH=src python
>>> from conversion.transform import convert_row
>>> row = {"legacy_id": "9", "account_no": "00012345", "invoice_date": "01/15/2026",
...        "amount": "50.00", "status_code": "R"}
>>> convert_row(row)
Invoice(legacy_id='9', account_no='00012345', invoice_date='2026-01-15', amount_cents=5000, status='paid')
>>> convert_row(row | {"status_code": "O"}).status
'open'
```

说明里讲“客户仍然欠钱”，结果却是 `paid`。系统里表示欠款的状态是 `open`。

## 第 4 步：检查为什么没抓到

- 测试数据里没有出现过 `R`：性质测试只从 `P`、`O`、`V`、`X` 里选。
- 对账只比较行数和金额，不看状态。50 元被标成已付，金额照样是平的。

## 结论

**不要合并。**

- **问题：** 状态码 `R` 被转成 `paid`，和 PR 说明相反。退回的付款会从欠款里消失，客户不会再收到账单。
- **证据：** 上面第 3 步的命令。
- **建议：** 改成 `open`，并加一个测试写明 `R` 应该是什么。先请业务方确认：退回的付款是否需要一个单独的状态，而不只是 `open`？
- **没有检查的：** 旧系统里还有没有别的状态码。这份数据里看不出来。
