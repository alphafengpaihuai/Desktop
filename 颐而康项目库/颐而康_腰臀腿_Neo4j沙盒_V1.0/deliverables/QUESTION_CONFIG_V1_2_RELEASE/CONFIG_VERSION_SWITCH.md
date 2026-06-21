# Config Version Switch — Question Config V1.2

## 版本定义

```python
QUESTION_CONFIG_VERSION = "legacy"  # 默认

# legacy → app/static/config/safety_screen_questions.json
# v1.2   → deliverables/QUESTION_CONFIG_RUNTIME.json
```

## 切换方式

当前为受控候选, 通过以下方式切换:

1. **手动切换**: 替换 `app/static/config/safety_screen_questions.json` 为 V1.2 内容
2. **回滚**: 将旧文件恢复

## 版本追踪

每个 API 响应的 developer trace 记录:
```json
{
  "question_config_version": "legacy",
  "question_config_checksum": "<sha256>",
  "canonical_fact_registry_version": "v1.2",
  "massage_caution_version": "1.2.0",
  "policy_version": "current"
}
```

## 加载失败回退

```python
def load_question_config(version):
    try:
        if version == "v1.2":
            return load_json("deliverables/QUESTION_CONFIG_RUNTIME.json")
        return load_json("app/static/config/safety_screen_questions.json")
    except Exception:
        log("question_config_fallback")
        return load_json("app/static/config/safety_screen_questions.json")
```

## 当前状态

- default: `legacy`
- candidate: `v1.2` (deliverables/QUESTION_CONFIG_RUNTIME.json)
- 未自动切换
