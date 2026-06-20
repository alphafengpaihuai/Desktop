# UI_V2 图片加载与权限报告

## 图片组件架构

前端采用统一的图片占位机制：

### AnatomyReferenceCard（前端实现）
```
输入参数:
- severity (来自 API response.red_flag_severity)
- allow_image (来自 API response.allow_image)
- trigger_point_images (来自 technician_card.trigger_point_images)
- need_clarification (来自 API response.clarification.needed)
```

### 图片类型
| 类型 | 说明 | 顾客端 | 技师端 |
|------|------|--------|--------|
| neutral_region_image | 中性部位示意 | 可显示 | 可显示 |
| technician_operation_image | 技师操作图 | 禁止 | 按权限显示 |

## 权限规则

| 状态 | 操作图显示 | 中性图显示 | 最大数量 |
|------|-----------|-----------|---------|
| P0 + blocked | ❌ 禁止 | ✅ SVG 轮廓 | 0 |
| pending_question | ❌ 禁止 | ✅ SVG 轮廓 | 0 |
| P1 + limited | ⚠️ 仅低风险 | ✅ SVG 轮廓 | 1 |
| P2 + allowed | ✅ | 不显示（已有主图） | 1 |

## 占位图机制

### 中性人体轮廓 SVG
当无权显示操作图时，显示内联 SVG 人体轮廓：
- 简单线条轮廓（头、躯干、四肢）
- 虚线矩形框标记腰臀腿区域
- 透明度 15% 以示次要

### 加载失败处理
- `<img onerror>` 降级到占位 div
- 显示 ⚠️ 图标 + "图片加载失败" 文字
- 不显示浏览器默认破损图片图标

### 无匹配主图
- 显示 SVG 人体轮廓 + "暂无匹配主图"

## 图片清单

### image_manifest.csv
- 路径: `data/anatomy_images/image_manifest.csv`
- 记录数: 84 行
- 包含字段: image_id, trigger_point_id, file_name, relative_path, audit_status, is_primary, allowed_port

### runtime 目录
- 路径: `data/anatomy_images/runtime/`
- 静态挂载: `/static/images/` → `data/anatomy_images/runtime/`

## 前端 URL 拼接
```javascript
// 技师操作图 URL 来自 API 响应的 technician_card.trigger_point_images[0].url
// 格式: /static/images/YEK-IMG-xxxx_xxx.png
```

## 日志机制
图片缺失时前端静默降级，不在 UI 显示错误详情，不暴露文件路径。
