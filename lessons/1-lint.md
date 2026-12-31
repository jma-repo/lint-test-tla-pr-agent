# 第 1 课：Lint，把 review 意见变成规则

Lint 不运行代码，只看写法。它快、便宜，而且每次结论都一样。

## 看一看

```bash
ruff check .
sqlfluff lint sql
python tools/custom_lint.py
```

前两个是现成工具，分别管 Python 和 SQL。第三个是这个项目自己的五条规则：

| 规则 | 不准 | 为什么 |
|---|---|---|
| `CONV001` | 用 `float()` | 可能丢一分钱 |
| `CONV002` | 在 `loader.py` 以外写 `invoice` 表 | 绕过它就绕过了防重复 |
| `CONV003` | `except ...: pass` | 悄悄丢掉一行数据 |
| `CONV004` | 在转换里读当前时间 | 重跑一次结果就变了 |
| `CONV005` | `INSERT OR IGNORE` | 把重复数据藏起来 |

每条的反例和正确写法在 [Lint 规则](../docs/lint-rules.md)。

丢一分钱是怎么发生的：

```bash
python -c "print(0.29 * 100, int(0.29 * 100))"
```

结果是 `28.999999999999996 28`。0.29 元变成了 28 分。

## 它是怎么看懂代码的

普通的文本搜索会把 `my_float(x)` 或注释里的 `float` 也当成违规。[`custom_lint.py`](../tools/custom_lint.py) 先把代码变成一棵**语法树**，再看树上的节点：

```text
x = float("1.10")

Assign              赋值
├── Name x          左边是 x
└── Call            右边是一次函数调用
    ├── Name float      被调用的是 float   <-- CONV001 看这里
    └── Constant "1.10"
```

所以规则可以说得很准：“一次函数调用，并且被调用的名字叫 `float`”。

## 弄坏它

```bash
python tools/try_bug.py 1
```

这个 bug 用了 `round(float(...) * 100)`，测试过的金额全都算对了，所以**测试全绿，只有 lint 报错**。

那为什么还要禁？因为下一个人（或下一个 agent）照抄时，很可能漏掉 `round`。Lint 禁的不是这一次的错误，而是这条容易出错的路。

再看报错的写法：

```text
CONV001 float() can lose a cent. Use Decimal, then store integer cents.
```

它说了错在哪、为什么、该怎么改。Agent 读到就能自己修好，不用等人。**报错信息就是写给 agent 的提示词**，而且只在它犯错的那一刻出现。

## 检查员自己也要被检查

一条从不报警的规则，比没有规则更糟，因为你会以为有人在看。所以 [`test_custom_lint.py`](../tests/test_custom_lint.py) 要求每条规则：

- 必须对反例报警
- 不能误伤正常代码
- 必须在文档里有说明

少一样，测试就红。

## 练习：加一条 CONV006

禁止在 Python 里写 `SELECT *`。旧系统加一列，`SELECT *` 的结果就悄悄变了。

1. 先在 `tests/test_custom_lint.py` 的 `BAD` 里加一个反例。
2. 在 `RULES` 里加上说明，在 `violations()` 里加上判断。
3. 运行 `pytest tests/test_custom_lint.py`，看它还要求你做什么。
4. 运行 `python tools/custom_lint.py`。它会抓到这个项目里真实的两处，把它们改好。

<details><summary>答案</summary>

```python
# tests/test_custom_lint.py，加进 BAD
"CONV006": 'db.execute("SELECT * FROM account")',

# tools/custom_lint.py，加进 RULES
"CONV006": "SELECT * changes when the table does. Name the columns.",

# tools/custom_lint.py，放在 CONV005 那个 if 后面，缩进相同
if re.search(r"\bselect\s+\*", node.value, re.I):
    yield "CONV006"
```

测试会提醒你在 `docs/lint-rules.md` 里补一节 `## CONV006`。被抓到的有两处。`loader.py` 里读取 `stg_invoice` 的那句改成：

```sql
SELECT legacy_id, account_no, invoice_date, amount, status_code
FROM stg_invoice WHERE batch_id = ?
```

`__main__.py` 里显示拒收记录的那句，写明 `batch_id, legacy_id, reason` 三列就行。

</details>

## 带走一句话

同一条 review 意见写到第二次，就该把它变成规则。
