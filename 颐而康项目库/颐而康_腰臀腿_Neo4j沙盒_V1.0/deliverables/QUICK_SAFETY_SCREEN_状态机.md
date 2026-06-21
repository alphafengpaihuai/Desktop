# Quick Safety Screen 状态机

## 状态定义

```
SELECT_REGION → QUICK_SAFETY_SCREEN → SAFETY_RESULT → (DETAIL_INPUT)
```

### 1. SELECT_REGION
- 选择身体部位（腰臀腿/颈肩臂/胸背/膝踝足/头颈）
- 输入自由文本描述
- 点击"开始安全确认"

### 2. QUICK_SAFETY_SCREEN
- 加载 config 中的优先级问题
- 自由文本预填（否定表达 → "没有"，明确阳性 → "有"）
- 每道题 3 个按钮：有 / 没有 / 不确定
- hard 问题选"有" → 弹出二次确认弹窗

### 3. SAFETY_RESULT
- 提交至 POST /safety-screen（不经过 LLM）
- PolicyEngine 返回 route / permission / safety_complete
- 顾客端显示结果：
  - ✅已明确（阳性事实）
  - ❌已经排除（阴性事实）
  - 安全提示（blocked/limited/pending/allowed）
- 技师端异步调用 /agent/assist 生成操作卡

## 状态转换规则

| 当前状态 | 触发 | 下一状态 | 条件 |
|----------|------|----------|------|
| SELECT_REGION | 点击"开始安全确认" | QUICK_SAFETY_SCREEN | 有自由文本 |
| QUICK_SAFETY_SCREEN | 点击"提交安全筛查" | SAFETY_RESULT | 所有问题已回答 |
| QUICK_SAFETY_SCREEN | 点击"返回修改描述" | SELECT_REGION | — |
| SAFETY_RESULT | 结果中 block | 结束 | 不进入详细操作 |
| SAFETY_RESULT | 结果中 allowed | 结束 | 显示顺利进入服务 |

## 未完成不进入建议

- 安全问题未答完 → 不提交
- 存在 uncertain → pending_question
- 明确 hard → 显示停止服务文案
- 全部关键项明确为 no → safety_complete=true
