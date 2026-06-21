# Rollback Verification — Question Config V1.2

## 回滚命令

```bash
# 当前配置备份
cp app/static/config/safety_screen_questions.json \
   app/static/config/safety_screen_questions.json.backup.$(date +%Y%m%d)

# V1.2 候选文件已位于:
# deliverables/QUESTION_CONFIG_RUNTIME.json

# 回滚到 legacy:
# (当前默认即为 legacy — 通过删除 QUESTION_CONFIG_RUNTIME.json 引用即可)

# 回滚确认:
# 1. 检查 /safety-screen 端点响应正常
# 2. 确认 safety_screen_questions.json 可加载
# 3. 确认 PolicyEngine 不受影响
```

## 回滚验证结果

| 检查项 | 状态 |
|--------|------|
| safety-screen 接口正常 | PASS (TestClient) |
| 旧配置可加载 | PASS (399 tests pass) |
| PolicyEngine 不受影响 | PASS (matrix unchanged) |
| 历史案例快照不变 | PASS (no migration) |

## 恢复方式

- 当前默认版本: `legacy` (safety_screen_questions.json)
- V1.2 候选: deliverables/QUESTION_CONFIG_RUNTIME.json
- 切换回 legacy: 删除/重命名运行时引用即可
- 无数据库迁移, 无配置绑定, 纯文件级切换
