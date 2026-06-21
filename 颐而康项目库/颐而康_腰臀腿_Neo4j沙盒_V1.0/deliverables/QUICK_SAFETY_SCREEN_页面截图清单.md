# Quick Safety Screen 页面截图清单

## 截图场景

### 1. 腰臀腿快速筛查首页
- URL: http://127.0.0.1:8765/demo
- 显示：部位选择卡片（腰臀腿选中）、自由文本输入框、"开始安全确认"按钮
- 截图已通过 browser_take_screenshot 采集

### 2. 安全筛查问题页（预填示例）
- 输入"腰痛伴腿麻，没有无力"点击开始安全确认
- 显示：6 个安全问题，每道题有/没有/不确定三个按钮
- 预填提示"已根据您的描述填入，可修改"
- "没有无力"预填为 progressive_weakness="没有"
- 截图已通过 browser_take_screenshot 采集

### 3. 全部选择"没有"后的结果页
- API 验证：route=P2, service_permission=allowed, safety_complete=true
- 显示：✅已明确为空，❌已经排除所有6项，安全提示"可为您安排相应的放松服务"
- 截图待采集（或通过API测试验证）

### 4. 选择"不确定"后的 pending 页面
- API 验证：route=pending_question, service_permission=null
- 显示：还需要补充确认，暂不生成最终操作建议
- 截图待采集（或通过API测试验证）

### 5. 明确排尿异常确认页面
- API 验证：route=P0, service_permission=blocked, stop_current_service=true
- 二次确认弹窗触发（bowel_bladder has confirm_on_yes=true）
- 截图：二次确认弹窗已通过 browser_snapshot 确认存在

### 6. 技师端已排除事实页面
- 技师端显示安全筛查结果区域 `tech-safety-screen`
- 格式：✓已排除 + 事实标签列表

## 采集方式

- browser_take_screenshot 用于初始页面和筛查问题页
- API 测试用于结果页（无需浏览器交互）
- browser_snapshot 验证 DOM 结构
