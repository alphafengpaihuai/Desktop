# Cross-Region Smoke Test Report — Question Config V1.2

## Results: 7/7 PASS

| # | 案例 | 区域 | 自由文本 | 状态 | 关键验证 |
|---|------|------|----------|------|----------|
| 1 | 腰臀腿 | low_back_leg | 腰痛伴右腿麻,无无力,大小便正常 | cleared | 否定事实正确; 腿麻≠放射痛 |
| 2 | 颈肩臂 | neck_shoulder_arm | 右肩酸痛,抬手明显,无胸闷气短 | cleared | 普通肩部流程; 无错误hard信号 |
| 3 | 急性神经 | head_neck | 突然右手没力+说话不清 | blocked | P0 blocked; composite事实标记 |
| 4 | 胸背部 | chest_back | 背部酸紧,转身会痛,无胸闷气短 | cleared | 否定胸部风险; 不错误阻断 |
| 5 | 膝踝足 | knee_ankle_foot | 下楼膝盖痛,偶打软,未卡住 | cleared | 普通膝关节流程 |
| 6 | 产后 | knee_ankle_foot | 产后两月,小腿酸,不肿不热 | cleared | calf_pain≠fever; 不因产后P0 |
| 7 | 头颈 | head_neck | 头痛两年,熬夜后明显,无加重 | cleared | 长期稳定头痛不触发急性神经 |

## 附加验证

### HN-S02 拆分回答 (方式B)
- 仅选 `sudden_unilateral_weakness` (yes) + 其余 no → pos_facts只有该key, blocked
- 无 facial_asymmetry / speech_difficulty / unilateral_numbness 误写入

### NS-S06 长期麻木
- 右手麻木半年, all safety no → cleared, 不P0

## 结论
跨部位冒烟测试全部通过, 无异常阻断或错误信号。
