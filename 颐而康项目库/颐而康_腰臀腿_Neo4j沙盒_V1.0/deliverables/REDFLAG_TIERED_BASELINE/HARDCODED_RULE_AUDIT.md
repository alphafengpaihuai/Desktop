# 硬编码与旧逻辑审计
生成时间: 2026-06-20T14:41:27.060178+00:00
## 全局搜索结论
- **positive==P0/positive->blocked**: 未发现
- **P1->blocked/P1->refuse**: 未发现(P1仅出现在customer_forbidden过滤列表)
- **pending_question->service/image**: 未发现直接硬编码，但存在隐式风险
- **P0->image/P0->service**: 未发现直接硬编码，但_get_trigger_point_images()无红旗检查(HIGH risk)
- **red_flag_suspect->positive**: 未发现(字段不存在)
- **中文旧话术**: "必须就医/不能服务/拒绝服务/建议门诊/高风险/立即转诊": 均未硬编码
- **P3/P4枚举**: 仅出现在_CUSTOMER_FORBIDDEN列表(防术语泄漏，非业务规则)
## 重点发现
1. 无positive=blocked硬编码 ✓
2. 图片权限未分层 — P0场景也可能加载操作图片 (HIGH)
3. need_clarification无状态追踪 — 追问后无法判断是否收到回答
4. has_confirmed_red_flag是bool — 无法区分P0/P1/P2
5. DANGEROUS_TECHNIQUES在config.py:26-29 ✓
