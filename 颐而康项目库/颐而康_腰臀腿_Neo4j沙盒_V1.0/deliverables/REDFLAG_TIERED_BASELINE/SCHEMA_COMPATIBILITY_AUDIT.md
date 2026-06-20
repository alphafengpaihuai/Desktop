# Schema兼容性审计
生成时间: 2026-06-20T14:41:27.060178+00:00
## 拟新增字段
| 字段 | 存在 | 状态 |
|------|------|------|
| red_flag_severity | NO | 需在AgentAssistResponse新增 |
| service_permission | NO | 需从allowed_services列表升级 |
| referral_timing | NO | 新字段 |
| allowed_service_ids | PARTIAL | 与allowed_services(display_name)共存 |
| blocked_service_ids | PARTIAL | blocked_services已在RetrievalOutput |
| stop_conditions | NO | 新字段 |
| follow_up_required | PARTIAL | need_clarification(bool)升级 |
| stop_current_service | NO | 新字段 |
| need_retriage | NO | 新字段 |
## 同义字段
- red_flag_severity ↔ has_confirmed_red_flag(bool)
- service_permission ↔ allowed_services(list)
- referral_timing ↔ medical_routes(list)
- allow_image ↔ (不存在)
## 建议新增Schema (向前兼容)
```python
red_flag_severity: str = ""          # P0|P1|P2|""
service_permission: str = ""        # allow|limited|blocked
referral_timing: str = ""           # immediate|within_24h|schedule
allow_image: bool = True            # P0->False
stop_current_service: bool = False
need_retriage: bool = False
```
