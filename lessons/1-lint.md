# 第 1 课：Lint，把 review 意见变成规则

Lint 不运行代码，只看写法。它快、便宜，而且每次结论都一样。

## 看一看

```bash
ruff check .
sqlfluff lint sql
python tools/custom_lint.py
```

前两个是现成工具，分别管 Python 和 SQL。第三个是这个项目自己的规则，全部逻辑在 [`tools/custom_lint.py`](../tools/custom_lint.py)：

- `CONV001`：不准用 `float()`，因为它可能丢掉一分钱。
- `CONV002`：只有 `loader.py` 能写 `invoice` 表。

丢一分钱是怎么发生的：

```bash
python -c "print(0.29 * 100, int(0.29 * 100))"
```

结果是 `28.999999999999996 28`。0.29 元变成了 28 分。

## 弄坏它

```bash
python tools/try_bug.py 1
```

这个 bug 用了 `round(float(...) * 100)`，测试范围内的金额全都算对了，所以**测试全绿，只有 lint 报错**。那为什么还要禁？因为下一个人（或下一个 agent）照抄时，很可能漏掉 `round`。Lint 禁的不是这一次的错误，而是这条容易出错的路。

再看报错的写法：它不只说“错了”，还说了该怎么改。Agent 读到就能自己修好，不用等人。

## 练习

加一条 `CONV003`：禁止 `except Exception: pass` 这种把错误吞掉的写法。迁移里吞掉一个错误，就等于悄悄丢了一行数据。

先在 `tests/test_custom_lint.py` 里写一个会失败的测试，再写规则。

<details><summary>提示</summary>

`ast.ExceptHandler` 有一个 `body` 列表。只有一个元素、并且是 `ast.Pass`，就是要抓的写法。放在 `check_source` 的循环里：

```python
if isinstance(node, ast.ExceptHandler) and len(node.body) == 1:
    if isinstance(node.body[0], ast.Pass):
        found.append((node.lineno, "CONV003 this hides a failed row. Record it as rejected."))
```

</details>

## 带走一句话

同一条 review 意见写到第二次，就该把它变成规则。
