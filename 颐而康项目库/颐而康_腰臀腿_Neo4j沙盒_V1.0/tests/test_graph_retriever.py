"""图谱检索器测试"""

from app.graph_retriever import retrieve_for_text
from app.trace_builder import TraceBuilder


def test_retrieve_basic():
    trace = TraceBuilder()
    result = retrieve_for_text("腰痛", trace=trace)
    assert "symptoms" in result
    assert "body_regions" in result
    assert "trace" not in result  # trace 由外部传入
    assert len(trace.steps) > 0
    print(f"  retrieve trace steps: {[s.step for s in trace.steps]}")


def test_retrieve_no_match():
    trace = TraceBuilder()
    result = retrieve_for_text("xyzabc123 无意义", trace=trace)
    assert result["symptoms"] == []
    assert result["disease_directions"] == []
