# 局部结构展示链路预留方案

## 当前状态

首页通过 `updateStructurePreview(rk)` 在底部显示占位卡片，展示5-6个可能的局部结构名称。

## 预留的展示区域

```
首页底部: structure-preview (占位卡片)
技师端:   tech-struct (可能相关结构)
技师端:   tech-cautions (按摩手法注意事项)
技师端:   tech-img (操作主图)
```

## 数据链路

```
顾客点击人体 → hotspot_id
  → HOTSPOT_TO_REGION → runtime_region_key
  → REGION_TO_GRAPH_MAPPING → graph_region_key
  → Neo4j 检索:
    1. MATCH (s:Symptom)-[:RELATES_TO]->(st:Structure) WHERE st.region = $graph_key
    2. MATCH (tp:TriggerPoint)-[:LOCATED_IN]->(st) WHERE tp.region = $graph_key
    3. MATCH (caution:MassageCaution) WHERE caustion.primary_body_region = $runtime_key
  → 前端渲染:
    1. tech-struct: 可能相关结构列表
    2. tech-cautions: 按摩手法注意事项
    3. tech-img: 相关示意图/操作图片
```

## 待接入接口

- `/api/structures?region=<graph_region_key>` — 返回候选结构
- `/api/cautions?region=<runtime_region_key>` — 返回按摩注意事项
- `/api/images?region=<graph_region_key>` — 返回相关示意图

## 当前占位数据

| runtime_region_key | 占位结构 |
|-------------------|---------|
| head_neck | 枕下肌群, 斜方肌上束, 胸锁乳突肌, 颈夹肌 |
| neck_shoulder_arm | 斜方肌, 肩胛提肌, 三角肌, 冈上肌, 肱二头肌 |
| chest_back | 竖脊肌, 斜方肌中下束, 菱形肌, 前锯肌, 肋间肌 |
| low_back_leg | 腰方肌, 竖脊肌, 臀中肌, 梨状肌, 多裂肌 |
| knee_ankle_foot | 股四头肌, 腘绳肌, 腓肠肌, 跟腱, 足底筋膜 |
