# Composite Fact Attribution Fix — Question Config V1.2

## 问题

Question Config V1.2 中 27 道安全题为组合式设计 (fact_keys > 1)。
原代码仅处理单值 `fact_key` (string)，不支持列表格式。

## 修复

`app/main.py` safety-screen 端点:
1. 检测 `fact_key` 为 list → 逐条处理每个 fact_key
2. 复合题回答 "yes" → 每个 fact_key 分别加入 `positive_facts`
3. `composite_question_facts` 字段记录归属关系
4. HARD_FACT_KEYS 检查针对每个独立的 fact_key

## V1.3 计划

未来版本将实现多选二次确认 UI (方式A):
- 回答 "yes" → 弹出多选 "具体是哪一种？"
- 只把勾选项写入 positive_facts
- "说不清" → pending_question

## 当前受控状态

- 复合题 yes → 所有 fact_keys 进入 positive_facts
- `composite_question_facts` 字段提供透明度
- 不影响 PolicyEngine safety_screen_status 判断
