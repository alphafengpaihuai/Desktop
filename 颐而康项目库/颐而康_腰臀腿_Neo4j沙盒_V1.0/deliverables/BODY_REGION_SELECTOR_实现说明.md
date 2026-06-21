# Body Region Selector — 人体选区实现说明

## 概述
将原有的左侧竖排列卡片单一选择方式升级为"SVG 人体热点区域图"作为主入口，保留左侧小卡片作为备选入口，二者双向联动。

## 技术方案

### SVG 构造
- **Pure SVG**，无外部依赖，无需 WebGL
- 双面板：前身视图（肤色 `#f5e6d3`）+ 后身视图（肤色 `#d4c5b0`）
- ViewBox `0 0 200 340`，自适应容器宽度
- 使用 `<rect>` 跟随人体轮廓覆盖的 5 个热点矩形，`rx="8"` 圆角
- 每个热点带 `<title>` 支持 a11y

### 热点区域映射

| SVG hotspot id | 部位 key | 中文标签 |
|----------------|----------|----------|
| `hotspot-headneck` | `head_neck` | 头颈 |
| `hotspot-neckshoulder` | `neck_shoulder_arm` | 颈肩臂 |
| `hotspot-chestback` | `chest_back` | 胸背 |
| `hotspot-lowback` | `low_back_leg` | 腰臀腿 |
| `hotspot-kneeankle` | `knee_ankle_foot` | 膝踝足 |

### 视觉状态
- **默认**：透明度 0.12，填充色 `var(--primary)`
- **Hover**：透明度 0.3
- **Selected**：透明度 0.45，描边 2px，填充色不变

### 函数
- `buildBodySVG(isBack)`：构造 SVG DOM 字符串，根据 `selectedRegion` 全局变量高亮当前区域
- `updateBodySVGs()`：更新正面/背面两个面板
- `clickBodyHotspot(hid)`：点击热点 → 调用 `selectRegion(rk)`
- `selectRegion(rk)`：统一入口，同步更新人体 SVG、小卡片 CSS 类和摘要区文本

### 双向联动
- 点击 SVG 热点 → 小卡片同步高亮
- 点击小卡片 → SVG 同步高亮
- 通过 `selectRegion()` 单一入口保证一致性

## 限制
- 本版为简化人体轮廓（几何路径 + 椭圆），非医学精度解剖图
- 热点为矩形覆盖区域，非精确器官边界
- 如需升级为更精确解剖图，替换 `buildBodySVG` 内 `<path>` 和 `<rect>` 坐标即可
