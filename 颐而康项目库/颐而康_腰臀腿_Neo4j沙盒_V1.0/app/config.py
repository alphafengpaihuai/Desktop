"""应用配置 - 所有可变参数集中管理"""

import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "neo4j")
NEO4J_DATABASE: str = os.getenv("NEO4J_DATABASE", "neo4j")

GRAPH_SCOPE: str = "low_back_core"
GRAPH_VERSION: str = "v0.2"
GRAPH_VERSIONS: list[str] = ["v0.2", "v0.3", "v0.4"]

DETERMINISTIC = "deterministic"
SUPPORTED = "supported"
CANDIDATE = "candidate"
EXPERIENTIAL = "experiential"
DEFAULT_POLICY = "default_policy"
READY = "READY"
NEED_REVIEW = "NEED_REVIEW"

DANGEROUS_TECHNIQUES: list[str] = [
    "针刺", "干针", "小针刀", "穴位注射", "放血",
    "正骨强扳", "强牵引", "骨折复位", "脱位整复", "药物处方",
]

NEGATION_PATTERNS: list[str] = [
    "没有", "无", "否认", "未出现", "不伴", "正常",
    "未", "没", "不是", "不",
]

CERTAINTY_SORT: dict[str, int] = {DETERMINISTIC: 0, SUPPORTED: 1, CANDIDATE: 2, EXPERIENTIAL: 3}
REVIEW_SORT: dict[str, int] = {READY: 0, NEED_REVIEW: 1}
