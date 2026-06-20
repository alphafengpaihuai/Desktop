"""Cypher模板测试"""

from app.cypher_templates import (
    T_ALIAS_MATCH,
    T_DISPLAY_NAME_MATCH,
    T_MEDICAL_REDFLAG_REF,
    T_TRIAGE_REDFLAG,
)


def test_templates_contain_scope():
    """V0.3: graph_scope 强制限定；graph_version 不再做 inline MATCH 限制以兼容 v0.2+v0.3"""
    for tmpl in [T_ALIAS_MATCH, T_DISPLAY_NAME_MATCH, T_MEDICAL_REDFLAG_REF, T_TRIAGE_REDFLAG]:
        assert "$graph_scope" in tmpl, f"template missing $graph_scope: {tmpl[:50]}"
        # graph_version 由 neo4j_client 注入并交由 WHERE 子句过滤，不在 inline MATCH 中强制
