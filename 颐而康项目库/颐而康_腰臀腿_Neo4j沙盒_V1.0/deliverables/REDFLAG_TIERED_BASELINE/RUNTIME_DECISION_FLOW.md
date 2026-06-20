# 运行时决策流转链
生成时间: 2026-06-20T14:41:27.060178+00:00
## 顶层入口: app/main.py -> _agent_assist_inner()
```
输入文本
├─ ① Planner (app/agent/planner.py)
│    ├─ classify_terms() -> NormalizedInput (pos/neg/ambiguous)
│    ├─ _has_suspicion_in_text() -> need_clarification=True
│    └─ generate_plan() -> QueryPlan
├─ ② Agent Executor (app/agent/executor.py)
│    └─ MATCH_ALIASES/GET_SYMPTOM_CONTEXT/GET_SUSPICION_QUESTIONS...
├─ ③ 规则引擎 retrieve_for_text() (app/graph_retriever.py)
│    ├─ 别名匹配 -> symptoms/body_regions/disease_directions
│    ├─ 步骤6: TriageRule (仅facts为真时)
│    ├─ 步骤7: Triage -> confirmed_red_flag_rules
│    └─ 步骤9: RedFlag -> Routes
├─ ④ 安全验证 validate_retrieval_output()
├─ ⑤ 路由决策 build_route_summary()
│    ├─ store_routes/medical_routes/allowed_services
│    ├─ 危险服务双重过滤(facts阻断)
│    └─ facts阻断(bowel_bladder/major_trauma/progressive_weakness)
├─ ⑥ 顾客卡 build_customer_card()
└─ ⑦ 技师卡 build_technician_card() (含图片)
```
## 关键答案
1. 最终路由: build_route_summary() in response_builder.py
2. 最终服务权限: build_route_summary() + dangerous过滤
3. 最终图片加载: _get_trigger_point_images() (无redflag检查)
4. pending_question结束: planner.generate_plan() need_clarification(无状态追踪)
5. 覆盖冲突: engine_result和agent_results合并(node_id去重)
