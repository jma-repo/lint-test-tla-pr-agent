# Lint 规则

规则写在 [`tools/custom_lint.py`](../tools/custom_lint.py)，只检查 `src/`。每条都来自数据迁移里常见的一种事故。

## CONV001

**不准用 `float()`。** 二进制小数存不准十进制金额，`int(0.29 * 100)` 是 28。

```python
int(float("0.29") * 100)      # 不行：28
int(Decimal("0.29") * 100)    # 可以：29
```

## CONV002

**只有 `loader.py` 能写 `invoice` 表。** 防重复的逻辑只在 `commit_batch()` 里。别处直接写，就绕过了它。

```python
db.execute("INSERT INTO invoice ...")   # 不行，除非在 loader.py
loader.commit_batch(db, batch_id)       # 可以
```

## CONV003

**不准把错误吞掉。** 一行转换失败可以拒收，但要留下记录，否则没人知道少了一行。

```python
except RejectedRow:
    continue                  # 不行：这一行消失了

except RejectedRow as error:
    record_rejection(row, error)   # 可以：有据可查
```

## CONV004

**不准在转换代码里读当前时间。** 同一份数据今天跑和明天跑应该一样，测试也才能模拟“60 秒以后”。

```python
now = datetime.now()                  # 不行
def claim(conn, worker, now): ...     # 可以：由调用方传进来
```

## CONV005

**不准用 `INSERT OR IGNORE` 或 `INSERT OR REPLACE`。** 前者会悄悄忽略好几种错误，不只是重复；后者会悄悄覆盖旧数据。如果重复是预期之中的，就写清楚按哪个键判断。

```sql
INSERT OR IGNORE INTO synced_change ...                        -- 不行
INSERT INTO synced_change ... ON CONFLICT (change_id) DO NOTHING   -- 可以
```
