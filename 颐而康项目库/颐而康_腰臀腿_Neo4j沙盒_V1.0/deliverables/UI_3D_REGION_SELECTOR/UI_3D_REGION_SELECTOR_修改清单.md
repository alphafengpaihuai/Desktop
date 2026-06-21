# UI 3D Region Selector 修改清单

## 修改文件

| 文件 | 修改类型 | 说明 |
|------|----------|------|
| `app/static/index.html` | 重写 | 首页布局 + 3D人体选区 + 全新CSS |

## CSS 新增

- `body-3d-container` / `body-3d-panel` — 3D人体容器
- `body-hotspot` — 热点区域样式 (hover/selected/blocked)
- `body-region-label` — 区域标签浮动提示
- `view-toggle` / `view-toggle-btn` — 前/背面切换按钮
- `landing-hero` / `landing-steps` — 首页英雄区标题和步骤
- `region-info-card` — 选中区域信息面板
- `quick-region-card` / `quick-region-grid` — 快捷部位卡片
- `structure-preview` — 局部结构预览区（占位）

## JS 新增

- `BODY_HOTSPOT_CONFIG` — 人体热点配置数组 (hotspot_id, path_front, path_back, label, region, order)
- `HOTSPOT_TO_REGION` — 热点ID到region_key的映射字典
- `REGION_DISPLAY` — region_key到显示名称的映射
- `REGION_SUBAREAS` — 每个区域的子区域列表
- `REGION_ICONS` — 区域图标映射
- `buildBody3DSVG(viewFront)` — 构建3D人体SVG (含渐变、阴影、解剖轮廓、热点路径)
- `updateBodySVGs()` — 更新所有SVG面板
- `toggleBodyView(front)` — 切换正面/背面视图
- `showHotspotLabel` / `hideHotspotLabel` — 悬停提示
- `selectRegion(rk)` — 选中区域（更新人体图、卡片、信息面板、结构预览）
- `getRegionDescription(rk)` — 获取区域描述
- `updateStructurePreview(rk)` — 更新局部结构预览

## 未修改

- PolicyEngine 决策逻辑
- safety-screen 端点
- Neo4j 图谱逻辑
- 问诊配置核心契约
- 技师端和研发端布局结构
