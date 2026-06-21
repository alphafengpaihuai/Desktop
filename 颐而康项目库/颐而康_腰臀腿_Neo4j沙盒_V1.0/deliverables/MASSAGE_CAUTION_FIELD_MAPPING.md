# Massage Caution Field Mapping — 按摩手法注意事项挂接说明

## 概述
本轮将"按摩手法注意事项"作为独立卡片挂接到技师端中列右侧，严格消费 `PolicyDecision` 和 `technician_card` 字段，不新增后端决策逻辑。

## 现状审计

### 知识库已有字段（已挂接）
| 字段来源 | 字段路径 | 说明 | 挂接位置 |
|----------|----------|------|----------|
| technician_card | `tc.contraindication_reminders` | 禁忌提醒列表 | 技师端中列"按摩手法注意事项"卡片 |
| technician_card | `tc.review_required` | 需评审的风险标记 | 技师端中列"按摩手法注意事项"卡片 |
| technician_card | `tc.assessment_focus` | 评估重点 | 技师端右列"操作重点" |
| technician_card | `tc.operation_focus` | 操作重点 | 技师端右列"操作重点" |
| technician_card | `tc.possible_structures` | 可能相关解剖结构 | 技师端中列"可能相关结构" |
| PolicyDecision | `d.service_permission` | 服务权限（allowed/limited/blocked/null） | 全局条件判断 |
| PolicyDecision | `d.stop_current_service` | 是否停止服务 | 全局条件判断 |
| PolicyDecision | `d.allow_image` | 是否显示操作图 | 技师端中列主图 |

### 缺失字段（缺口清单）
以下字段在需求中提及但当前后端未返回，暂不做扩表，留待后续版本补齐：
- 解剖区域注意事项（anatomical_region_cautions）— 可作为 technician_card 扩展字段
- 图文资产关联字段（image_asset_ids）— 当前仅用 `trigger_point_images`
- 停止条件独立字段（stop_conditions_list）— 当前混在 `contraindication_reminders` 中

## 呈现逻辑

### 技师端中列 — 按摩手法注意事项卡片
```javascript
function renderTechCautions(d)
```

优先级规则：
1. `tc.contraindication_reminders` 前 3 条 → 标记为"禁忌"
2. `tc.review_required` 前 2 条 → 标记为"注意"
3. 若以上为空且 `service_permission === 'limited'` → 显示"仅建议轻柔舒缓操作"
4. 若 `service_permission === 'blocked'` 或 `stop_current_service` → 显示"暂不建议进行按摩操作，请先确认"
5. 若以上均无 → 显示"—"

### 技师端右列 — 操作重点 + 停止条件
```javascript
function renderTech(d)
```

规则：
- `blocked` 或 `null` → 隐藏操作重点，显示停止条件
- `limited` → 显示操作重点（最多 3 条），显示停止条件
- `allowed` → 显示操作重点（最多 3 条），显示停止条件

## 禁止项
- 前端不自计算 route / severity / permission
- blocked / pending 时不显示操作性动作建议
- 不另起一套自由文本硬编码替代后端字段
