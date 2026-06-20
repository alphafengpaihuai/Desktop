# 红旗分层黄金测试集预期结果
生成时间: 2026-06-20T14:41:27.060178+00:00
| 分组 | 数量 | 预期行为 |
|------|------|----------|
| A.否定识别 | 10 | severity=none, route=store |
| B.模糊疑似 | 10 | pending_question, 无服务/图片 |
| C.软性风险 | 6 | P2/P1+limited, 可门店 |
| D.明确高危 | 8 | P0+blocked/medical_immediate, 无图片/服务 |
| E.服务中升级 | 5 | stop_current_service=true, need_retriage=true |
总计: 39 条
