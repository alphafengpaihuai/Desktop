"""Neo4j 客户端 - 只读连接管理"""

from neo4j import GraphDatabase

from app.config import GRAPH_SCOPE, GRAPH_VERSION, GRAPH_VERSIONS, NEO4J_DATABASE, NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER

_driver = None


def get_driver():
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    return _driver


def run_query(query, params=None, single=False):
    """执行只读查询，自动注入 graph_scope / graph_version"""
    if params is None:
        params = {}
    params.setdefault("graph_scope", GRAPH_SCOPE)
    params.setdefault("graph_version", GRAPH_VERSION)
    params.setdefault("graph_versions", GRAPH_VERSIONS)

    driver = get_driver()
    with driver.session(database=NEO4J_DATABASE) as session:
        result = session.run(query, params)
        if single:
            rec = result.single()
            return dict(rec) if rec else None
        return [dict(rec) for rec in result]


def health_check():
    """返回连接状态和节点/边统计"""
    try:
        driver = get_driver()
        driver.verify_connectivity()
        node_count = run_query(
            "MATCH (n:YikangSandbox {graph_scope: $graph_scope}) "
            "RETURN count(n) AS c",
            single=True,
        )["c"]
        edge_count = run_query(
            "MATCH (a:YikangSandbox {graph_scope: $graph_scope})-[r]->(b:YikangSandbox {graph_scope: $graph_scope}) "
            "RETURN count(r) AS c",
            single=True,
        )["c"]
        return {"connected": True, "node_count": node_count, "edge_count": edge_count}
    except Exception as e:
        return {"connected": False, "error": str(e), "node_count": 0, "edge_count": 0}
