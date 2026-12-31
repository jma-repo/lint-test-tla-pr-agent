# 这个项目怎么运作

## 全景

```mermaid
flowchart TD
    CSV["data/legacy_invoices.csv<br/>旧账单"] --> STG["stg_invoice<br/>原样存放"]
    TOT["data/control_*.csv<br/>旧系统自己报的总数"] --> CT["control_total<br/>control_account"]
    STG --> CLAIM["loader.claim<br/>领一个批次"]
    CLAIM --> COMMIT["loader.commit_batch<br/>转换并写入，一个事务"]
    COMMIT -->|能转换| INV["invoice"]
    COMMIT -->|不能转换| REJ["rejected_invoice<br/>附上原因"]
    INV --> REC["reconcile<br/>对账"]
    REJ --> REC
    CT --> REC
```

## 跟着一行账单走一遍

原始数据：

```text
B1,1003,00012345,02/01/2026,(45.00),P
```

1. **暂存。** `pipeline.stage` 把它原封不动放进 `stg_invoice`，全部存成文字。先不清洗，出了问题才能回头查原始值。
2. **领取。** worker 调用 `loader.claim`，拿到批次 `B1`，租约 60 秒。
3. **转换。** `transform.convert_row` 逐项处理：
   - 账号 `00012345` 保持文字，前面的零不能丢。
   - 日期变成 `2026-02-01`。
   - 金额 `(45.00)` 是会计写法的负数，变成 `-4500` 分。
   - 状态 `P` 变成 `paid`。
4. **提交。** `loader.commit_batch` 先把批次标成 `done`，再写入这批的所有行，全在一个事务里。如果标记时发现已经是 `done`，就什么都不写。
5. **对账。** `pipeline.reconcile` 按批次、按账户，和旧系统报的总数比较。

换成 `1004` 那行，日期是 `02/30/2026`，第 3 步会抛出 `RejectedRow`，它进入 `rejected_invoice`，写明 `bad date`。对账时被拒收的行也算在内，所以总数仍然是平的，不会有一行说不清去向。

## 几个设计决定

| 决定 | 为什么 |
|---|---|
| 金额存成整数分 | 小数会有误差 |
| 时间由外面传进来 | 测试可以假装过了 60 秒，不用真等 |
| 只有 `loader.py` 写 `invoice` | 防重复的逻辑只有一份 |
| 坏数据拒收，不丢弃也不停机 | 一行坏数据不该挡住整批，也不该消失 |
| 对账总数用单独的代码读取 | 检查不能和被检查的代码一起错 |
| 用 SQLite | 不用装数据库，每个测试都能有一个全新的库 |

## 检查跑在哪里

| 时机 | 跑什么 |
|---|---|
| 你或 agent 改完代码 | `python tools/verify.py --base origin/main` |
| 开 PR | GitHub Actions 跑同一个脚本，另外跑变异测试 |
| 合并到 main | 同上再跑一遍 |

同一个脚本用在所有地方，所以不会出现“我这里是好的”。

## 文件

| 位置 | 内容 |
|---|---|
| `src/conversion/transform.py` | 清洗一行 |
| `src/conversion/loader.py` | 领取和提交批次 |
| `src/conversion/sync.py` | 增量同步 |
| `src/conversion/pipeline.py` | 串起全流程并对账 |
| `src/conversion/unsafe_loaders.py` | 两种有问题的提交方式，只用于第 3 课 |
| `sql/` | 建表和对账的 SQL |
| `spec/` | TLA+ 模型，`spec/cfg/` 是各种设定 |
| `tools/` | 自定义 lint、TLC 封装、一致性检查、变异测试、验收脚本 |
| `bugs/` | 七个练习 bug |
| `.claude/skills/accept-pr/` | 给 agent 的验收步骤 |
