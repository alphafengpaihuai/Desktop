# UI_V2 回滚说明

## 回滚范围

UI V2 重构仅修改前端页面和前台测试断言，**未修改任何后端逻辑**。回滚操作仅限于：

1. 恢复 `app/static/index.html` 到 `semantic-facts-v1-rc1` 版本
2. 恢复 `tests/test_demo_page.py` 的 3 处断言
3. 移除新增的 2 个测试文件

## 回滚步骤

### 方法一：Git checkout（推荐）

```bash
# 回到项目根目录
cd "/Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0"

# 恢复 index.html 到冻结基线版本
git checkout semantic-facts-v1-rc1 -- app/static/index.html

# 恢复测试文件
git checkout semantic-facts-v1-rc1 -- tests/test_demo_page.py

# 移除新增测试文件
rm tests/test_ui_v2_modes.py
rm tests/test_ui_v2_scenarios.py

# 验证
python3 -m pytest tests/ -k "not neo4j" -q
```

### 方法二：Reset 到 rc1 标签

```bash
git checkout semantic-facts-v1-rc1
# 注意：这会丢弃所有 UI V2 修改，包括 commit
```

## 回滚影响

回滚后：
- `/demo` 页面恢复到原来单模式布局
- 研发图谱重新占据中央位置
- 研发字段（Neo4j、Planner、Session）重新在主界面显示
- 图片权限在 UI 层失去前端 enforcement（后端权限仍保留）
- 新增的 25 个 UI V2 测试将失效（可同时移除）

## 不需要回滚的部分

以下内容完全不受影响，无需回滚：
- `app/agent/planner.py` - 语义分类
- `app/agent/response_builder.py` - 卡片构建
- `app/agent/image_retriever.py` - 图片检索
- `app/agent/schemas.py` - 数据模型
- `app/main.py` - API 入口
- 所有 109 项既有测试
- 烟雾测试脚本

## Git 标签参考

| 标签 | Commit | 说明 |
|------|--------|------|
| `semantic-facts-v1-rc1` | `4e0b7c7` | 回滚目标 |
| `ui-v2-rc2` | `3a4a3f2` | 当前 UI V2 版本 |
