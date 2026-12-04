#!/usr/bin/env python3
"""42 方名称校验：判断一个输出方名是否在白名单内（新旧名都算通过）。

用法：
  python3 formula_name_check.py "小儿鼻窍通解方"      # 单条
  echo "..." | python3 formula_name_check.py -          # 管道
"""
import json
import re
import sys
from pathlib import Path

WL = json.loads((Path(__file__).parent / "42方白名单.json").read_text(encoding="utf-8"))
NEW = set(WL["recognition_names"])
OLD = dict(WL["compat"]["map"])          # 新名 -> RAG 旧名
PENDING = [p["group"] for p in WL["pending_identity"]]


def norm(name: str) -> str:
    return re.sub(r"\s+", "", name or "").strip("。，,；;")


def classify(name: str) -> dict:
    n = norm(name)
    if n in NEW:
        return {"name": n, "status": "ALLOWED_NEW", "rag_name": OLD.get(n, n)}
    if n in OLD.values():
        return {"name": n, "status": "ALLOWED_OLD", "rag_name": n}
    # 加减/合方后缀：剥离后重判
    base = re.sub(r"(加减|加味)$", "", n)
    if base in NEW:
        return {"name": n, "status": "ALLOWED_NEW_WITH_MODIFIER", "rag_name": OLD.get(base, base)}
    for group in PENDING:
        if n in [x.strip() for x in group.split("/")]:
            return {"name": n, "status": "PENDING_IDENTITY", "rag_name": n, "group": group}
    return {"name": n, "status": "UNKNOWN_NOT_IN_WHITELIST", "rag_name": None}


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "-"]
    names = args if args else [line.strip() for line in sys.stdin if line.strip()]
    out = [classify(n) for n in names]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    bad = [o for o in out if o["status"] == "UNKNOWN_NOT_IN_WHITELIST"]
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
