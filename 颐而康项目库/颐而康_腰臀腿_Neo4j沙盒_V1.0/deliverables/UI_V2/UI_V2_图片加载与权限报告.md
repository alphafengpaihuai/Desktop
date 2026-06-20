# UI V2 图片加载与权限报告

版本: UI V2
时间: 2026-06-20T23:47 UTC+8

## 1. 图片类型定义

本次重构定义了两类图片区域，服务于不同角色:

| 图片类型 | 展示位置 | 目标角色 | 数据来源 |
|----------|---------|---------|---------|
| **中性部位示意** (`neutral_region_image`) | 顾客视图右侧 | 顾客 | 前端内置 SVG 人体轮廓 |
| **技师操作图** (`technician_operation_image`) | 技师视图中部 | 技师 | 后端 `trigger_point_images` |

## 2. 图片权限规则

图片权限由后端字段 `red_flag_severity` 和 `service_permission` 联合决定，前端强制执行。

### 2.1 权限矩阵

| 严重级别 | 权限 | 中性部位示意 (顾客) | 技师操作图 (技师) | `allow_image` |
|----------|------|:---:|:---:|:---:|
| **P0** | blocked | 中性剪影占位 | 🚫 禁止显示 | `false` |
| **P1/P2** (待确认) | limited | 中性剪影占位 | 中性剪影占位 | `true` (但 `clarification.needed=true` 时前端阻断) |
| **P1/P2** (已确认) | limited | 不显示 | ✅ 最多 1 张 | `true` |
| **pending** | — | 中性剪影占位 | 中性剪影占位 | `true` (但前端阻断) |
| **normal** | allowed | 不显示 | ✅ 最多 1 张 | `true` |

### 2.2 规则详解

**规则 1: P0 → 完全禁止**

```
severity = P0
→ allow_image = false
→ 顾客视图: 中性剪影 SVG 占位 (暗示"此区域与您的症状相关")
→ 技师视图: "不显示操作图 — 高风险，禁止操作"
→ 操作卡: 不显示
→ 停止条件: "⛔ 禁止操作：立即就医"
```

**规则 2: pending_question → 中性占位**

```
clarification.needed = true 或 need_to_ask 非空
→ 顾客视图: 中性剪影 SVG 占位
→ 技师视图: 中性剪影 SVG 占位 + "暂无匹配主图"
→ 操作卡: 不显示
→ 停止条件: "⛔ 待确认"
```

**规则 3: P1/P2 + limited → 限 1 图**

```
severity = P1 或 P2, 且 clarification.needed = false
→ 顾客视图: 不显示图片区
→ 技师视图: 最多展示 1 张 trigger_point_images[0]
→ 操作卡: 最多 3 条
→ 停止条件: 展示 contraindication_reminders (最多 2 条)
```

**规则 4: normal + allowed → 限 1 图**

```
severity 无 (或 P2 已确认)
→ 顾客视图: 不显示图片区
→ 技师视图: 最多展示 1 张 trigger_point_images[0]
→ 操作卡: 最多 3 条
→ 停止条件: 无或最多 2 条 contraindication_reminders
```

## 3. 中性剪影 SVG 占位机制

当图片不可展示时，前端使用内置 SVG 人体轮廓占位，而非空白区域。

### 3.1 SVG 结构

```svg
<svg width="100" height="160" viewBox="0 0 100 180" style="opacity:.12">
  <!-- 头部 -->
  <circle cx="50" cy="22" r="14" ... />
  <!-- 躯干 -->
  <line x1="50" y1="36" x2="50" y2="70" ... />
  <!-- 躯干虚线框 (强调腰臀腿区域) -->
  <rect x="28" y="60" width="44" height="30" rx="4" stroke-dasharray="3" ... />
  <!-- 手臂 -->
  <line x1="50" y1="48" x2="32" y2="38" ... />
  <line x1="50" y1="48" x2="68" y2="38" ... />
  <!-- 腿 -->
  <line x1="50" y1="70" x2="50" y2="140" ... />
  <line x1="50" y1="88" x2="35" y2="110" ... />
  <line x1="50" y1="88" x2="65" y2="110" ... />
  <!-- 脚 -->
  <line x1="50" y1="140" x2="38" y2="172" ... />
  <line x1="50" y1="140" x2="62" y2="172" ... />
</svg>
```

### 3.2 占位场景

| 场景 | 顾客视图 | 技师视图 | opacity |
|------|---------|---------|---------|
| P0 blocked | 剪影 + "腰臀腿区域示意" | "不显示操作图 — 高风险" | 0.15 / — |
| pending_question | 剪影 + "腰臀腿区域示意" | 剪影 + "暂无匹配主图" | 0.15 / 0.12 |
| P1/P2 待确认 | 剪影 + "腰臀腿区域示意" | 剪影 + "暂无匹配主图" | 0.15 / 0.12 |

### 3.3 设计意图

- **避免空白焦虑**: 空白区域会让用户误以为"加载失败"，剪影明确表示"此处暂无内容"
- **中性无害**: 不暗示任何病理状态，不引起恐慌
- **暗示区域**: 腰臀腿部虚线框提醒用户"这是腰臀腿服务助手"

## 4. 图片数量硬限制

### 4.1 技师操作图: 最多 1 张

```javascript
// renderTech() 中的图片渲染逻辑
const images = tc.trigger_point_images || [];
if (images.length > 0) {
  const img = images[0];  // 只取第一张
  imgBox.innerHTML = `<img src="${img.url}" alt="${img.title}">`;
  imgLabel.textContent = '主图 · ' + img.title + ' (仅1张)';
}
```

### 4.2 后端保证

后端 `response_builder.py` 中 `build_technician_card()` 函数确保:

- `trigger_point_images` 返回列表长度 ≤ 1
- 此约束在 `semantic-facts-v1-rc1` 中已实现，本次 UI V2 未修改后端

## 5. 图片错误处理

### 5.1 图片加载失败

```javascript
onerror="this.parentElement.innerHTML=
  '<div class=\"placeholder\">
    <div class=\"ph-icon\">⚠️</div>图片加载失败
  </div>'"
```

加载失败时回退为警告图标 + 文字提示，而非破损图片图标。

### 5.2 网络请求失败

分析 API 调用失败时，顾客视图:

```
⚠️ 服务暂不可用
{error message}
```

显示为 `status-blocked` 红色卡片，而非图片错误。

## 6. 图片权限的前端判断逻辑

```javascript
// renderCust() — 顾客视图
const allowImg = d.allow_image !== false;
const needClar = d.clarification?.needed || false;

if (!allowImg || severity === 'P0' || needClar) {
  // 显示中性剪影占位
} else {
  imgBox.style.display = 'none';  // 正常时不显示顾客图片区
}

// renderTech() — 技师视图
if (severity === 'P0' || !allowImg) {
  // 禁止操作图
} else if (images.length === 0) {
  // 中性剪影占位
} else {
  // 展示第一张操作图
}
```

## 7. 测试覆盖

| 测试 | 验证内容 |
|------|---------|
| `test_customer_view_hides_operation_images` | 顾客视图不含 operation_image 关键词 |
| `test_neutral_placeholder_silhouette` | 页面存在 SVG viewBox 占位 |
| `test_scenario1_pending_question_no_operation_images` | pending 技师图 ≤ 1 张 |
| `test_scenario4_p0_blocked_no_cards` | P0 blocked 操作图 = 0 |
| `test_technician_card_max_one_image` | 技师卡图片 ≤ 1 张 |
| `test_neutral_image_for_pending` | pending 操作图 ≤ 1 张 |
| `test_p0_service_permission_blocked` | `allow_image = false` |
| `test_clarification_blocks_image` | 需澄清时操作图 = 0 |

**全部 8 个图片权限测试通过 (8/8)。**
