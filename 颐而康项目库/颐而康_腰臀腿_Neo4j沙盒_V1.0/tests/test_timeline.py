"""时间图谱 v0.1 单元测试（SQLite，不需要 Neo4j）"""
import os
import pytest
import tempfile
from pathlib import Path
from pydantic import ValidationError
from unittest.mock import patch


# ── 使用临时数据库（隔离测试）────────────────────────────────────────────────
@pytest.fixture(autouse=True)
def tmp_db(tmp_path):
    """将 SQLite 数据库重定向到临时目录"""
    db_path = tmp_path / "test_timeline.db"
    with patch("app.timeline.store._DB_PATH", db_path):
        yield db_path


# ── Schema 验证 ───────────────────────────────────────────────────────────────

def test_session_create_valid():
    from app.timeline.schemas import SessionCreate
    s = SessionCreate(case_id="case-001", pain_score=7, session_type="initial",
                      chief_complaint="腰痛7分")
    assert s.pain_score == 7


def test_session_pain_score_out_of_range():
    from app.timeline.schemas import SessionCreate
    with pytest.raises(ValidationError):
        SessionCreate(case_id="case-001", pain_score=11)


def test_observation_extra_field_rejected():
    from app.timeline.schemas import ObservationCreate
    with pytest.raises(ValidationError):
        ObservationCreate(case_id="c1", cypher="MATCH (n) RETURN n")


def test_decision_snapshot_extra_field_rejected():
    from app.timeline.schemas import DecisionSnapshotCreate
    with pytest.raises(ValidationError):
        DecisionSnapshotCreate(case_id="c1", raw_cypher="MATCH (n)")


# ── append-only 存储 ──────────────────────────────────────────────────────────

def test_insert_session_returns_id(tmp_db):
    from app.timeline.store import insert_session
    data = {"case_id": "case-001", "session_type": "initial",
            "pain_score": 7, "chief_complaint": "腰痛"}
    rec_id = insert_session(data)
    assert rec_id and len(rec_id) > 0


def test_insert_observation_returns_id(tmp_db):
    from app.timeline.store import insert_observation
    data = {"case_id": "case-001", "session_id": "sess-001",
            "observation_type": "symptom", "symptom_name": "腰痛", "severity": 7}
    rec_id = insert_observation(data)
    assert rec_id


def test_get_timeline_returns_sessions(tmp_db):
    from app.timeline.store import insert_session, get_timeline
    data = {"case_id": "case-002", "pain_score": 7, "chief_complaint": "腰痛第一次"}
    insert_session(data)
    data2 = {"case_id": "case-002", "pain_score": 4, "chief_complaint": "腰痛第二次"}
    insert_session(data2)
    tl = get_timeline("case-002")
    assert tl["case_id"] == "case-002"
    assert len(tl["sessions"]) == 2


def test_get_timeline_empty_case(tmp_db):
    from app.timeline.store import get_timeline
    tl = get_timeline("nonexistent-case")
    assert tl["sessions"] == []
    assert tl["summary"]["total_sessions"] == 0


# ── 三次会话验证场景（腰痛 7→4→8 + 新发无力）────────────────────────────────

def test_three_session_scenario(tmp_db):
    """
    第一次：腰痛 7 分
    第二次：降到 4 分
    第三次：升到 8 分并新发无力 → facts_update 触发重新评估
    系统能显示变化时间线，保留三次原始记录，不伪造 FollowupRule
    """
    from app.timeline.store import (
        insert_session, insert_observation, insert_decision_snapshot,
        get_timeline, compare_sessions,
    )

    case_id = "case-three-sessions"

    # 第一次会话
    s1 = insert_session({"case_id": case_id, "session_type": "initial",
                          "session_id": "sess-1", "pain_score": 7,
                          "chief_complaint": "腰痛7分"})
    insert_decision_snapshot({
        "case_id": case_id, "session_id": "sess-1",
        "trigger": "first_assessment",
        "facts_snapshot": {"progressive_weakness": False},
        "store_route": ["常规腰背护理"], "medical_route": [],
        "red_flag_level": "none",
    })

    # 第二次会话
    s2 = insert_session({"case_id": case_id, "session_type": "followup",
                          "session_id": "sess-2", "pain_score": 4,
                          "chief_complaint": "好一些了，4分"})
    insert_decision_snapshot({
        "case_id": case_id, "session_id": "sess-2",
        "trigger": "followup", "facts_snapshot": {},
        "store_route": ["常规腰背护理"], "medical_route": [],
        "red_flag_level": "none",
    })

    # 第三次会话：新发无力，facts_update
    s3 = insert_session({"case_id": case_id, "session_type": "reassessment",
                          "session_id": "sess-3", "pain_score": 8,
                          "chief_complaint": "更痛了，8分，而且腿没劲"})
    insert_observation({
        "case_id": case_id, "session_id": "sess-3",
        "observation_type": "symptom",
        "symptom_name": "进行性无力",
        "severity": 8,
        "new_symptoms": ["进行性无力"],
        "facts_update": {"progressive_weakness": True},
    })
    insert_decision_snapshot({
        "case_id": case_id, "session_id": "sess-3",
        "trigger": "fact_update",
        "facts_snapshot": {"progressive_weakness": True},
        "store_route": [], "medical_route": ["医疗评估（进行性无力/步态不稳）"],
        "red_flag_level": "confirmed",
    })

    # 验证时间线
    tl = get_timeline(case_id)
    assert len(tl["sessions"]) == 3, "必须保留三次原始会话记录"
    assert len(tl["decision_snapshots"]) == 3, "三次判断快照必须全部保留"

    # 验证疼痛轨迹
    pain_scores = tl["summary"]["pain_scores"]
    assert pain_scores == [7, 4, 8], f"疼痛评分应为 [7, 4, 8]，得到 {pain_scores}"
    assert tl["summary"]["pain_trend"] == "上升", "从7→4→8整体趋势应为上升"

    # 验证比较功能
    compare = compare_sessions(case_id, [])
    assert compare["session_count"] == 3
    assert compare["replan_triggered"] is True, "第三次有 facts_update，应触发重评估"

    # 验证路由变化（第三次改了路由）
    assert len(compare["route_changes"]) >= 1, "路由发生变化应被检测到"

    # 验证新症状
    new_syms = [s["symptom"] for s in compare["new_symptoms"]]
    assert "进行性无力" in new_syms, "第三次新出现症状应被记录"


def test_supersedes_marks_old_record(tmp_db):
    """新观察替代旧观察时，旧记录 is_superseded=True，但数据保留"""
    from app.timeline.store import insert_observation, get_timeline
    data1 = {"case_id": "case-sup", "session_id": "s1",
              "observation_type": "symptom", "symptom_name": "腰痛", "severity": 7}
    old_id = insert_observation(data1)

    data2 = {"case_id": "case-sup", "session_id": "s1",
              "observation_type": "symptom", "symptom_name": "腰痛", "severity": 4,
              "supersedes_id": old_id}
    new_id = insert_observation(data2)

    tl = get_timeline("case-sup")
    old_recs = [r for r in tl["observations"] if r["id"] == old_id]
    new_recs = [r for r in tl["observations"] if r["id"] == new_id]

    assert len(old_recs) == 1, "旧记录必须保留（不删除）"
    assert old_recs[0]["is_superseded"] is True, "旧记录应标记 is_superseded"
    assert new_recs[0]["is_superseded"] is False, "新记录应为当前有效"


def test_timeline_does_not_fabricate_followup_rule(tmp_db):
    """时间图谱不伪造 FollowupRule 数据"""
    from app.timeline.store import insert_session, get_timeline
    insert_session({"case_id": "case-no-followup", "pain_score": 5,
                    "chief_complaint": "连续做了几次没有改善"})
    tl = get_timeline("case-no-followup")
    # decision_snapshots 中不应有 followup_rules 字段（那是医学图谱的事）
    for snap in tl["decision_snapshots"]:
        assert "followup_rules" not in snap.get("data", {}), "时间图谱不应伪造 FollowupRule"
