# 回归测试

## 跑

```bash
python3 run_regress.py --only L          # 轻量检索，0 模型调用，秒级
python3 run_regress.py --cases cases_full.jsonl   # 完整回归，约 4 分钟/条，烧 token
```

## 断言类型（只判链路，不判医学对错）

| 断言 | 含义 |
|---|---|
| `mode` | 应该走 lookup 还是 free_case |
| `contains` | 回答必须出现的片段 |
| `no_enum` | 不许泄漏全大写工程枚举 |
| `state_in` | 结束状态属于集合 |
| `max_elapsed` | 超时保护 |

## 加用例

一行一个 JSON：`{"id":"L09","input":"...","assert":{...}}`

## 与 65 例基线的关系

三九那份 65 组「输入—标准答复」拿到后，转成同样格式即可并入；
答复比对不进 `contains`，而是另存 `expect_answer` 供人工对照——**机器只判链路，人判内容**。
