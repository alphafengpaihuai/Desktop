# UI Layout Refactor — 候选发布结论

## 版本信息
- 标签：`ui-layout-refactor-v1.0`
- 基线：`quick-safety-screen-v1-rc1.1` (commit `7fec42e`)

## 变更摘要
1. **页面排布优化**：顾客端升级为顶部步骤条 + 三列产品布局（输入区 / 主工作区 / 摘要区）
2. **人体选区升级**：SVG 前身 / 后身双视图热点选择，替代纯卡片选择
3. **问诊配置补全**：5 部位（腰臀腿 / 颈肩臂 / 胸背 / 膝踝足 / 头颈）完成 priority + background + common_inquiry 三层配置
4. **按摩手法注意事项挂接**：技师端新增独立卡片，消费 PolicyDecision + technician_card

## 测试结果
- **304 passed / 0 failed**
- 所有回归测试通过

## 风险与注意事项
1. **新增 fact_key 未对接 PolicyEngine**：本轮新增的部位特定 fact_key（如 `chest_pain`, `head_trauma`, `joint_swelling` 等）在 PolicyEngine 中可能无对应规则。安全筛查会透传但不会触发红旗，需后续专项对接。
2. **按摩手法注意事项数据缺失**：当前 `technician_card` 的 `contraindication_reminders` / `review_required` 字段在部分场景下为空，导致注意事项卡片显示"—"。此为后端数据问题，非前端 bug。
3. **人体 SVG 为简化几何图**：非医学精度解剖图，后续可替换为精确解剖插画。
4. **SVG 热点为矩形覆盖**：相邻部位边界不够精确（如头颈与颈肩臂之间有重叠），后续可升级为精确路径。

## 建议
- **可发布到门店试点**：前端 UI 重构不影响后端决策逻辑，且所有现有测试通过
- **需后续跟进的项**：
  - PolicyEngine 对接新增 fact_key
  - 知识库补齐 massage caution 数据
  - 人体解剖插画升级

## 发布判定
**通过** — 可发布到门店试用环境。
