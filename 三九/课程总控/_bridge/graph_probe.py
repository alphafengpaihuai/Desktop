#!/usr/bin/env python3
"""Graph 缺口/消费失败 · 脱敏回执探针

用途：在本地对冻结 Graph 做键级检查，产出一条可直接交给数据方的脱敏回执。
边界：
  - 只读 Graph，不写、不改、不修复；
  - 不回传病例原文、患者身份、处方内容；
  - 查不到就记 missing，不猜、不补造。

用法：
  python3 graph_probe.py --graph <candidate.sqlite> \
      --expect "吞咽困难,贲门失弛,胃食管反流,食管炎" \
      --issue-id "SY-ISSUE-0001" --out receipt.json
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sqlite3
import sys

# 只记录"检查了什么表/列"，不导出任何记录内容
CHECK_TABLE = "disease"
CHECK_COLUMNS = ["id", "name"]


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe(graph: str, expects: list[str]) -> dict:
    uri = f"file:{graph}?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        cursor = connection.cursor()
        tables = {
            row[0]
            for row in cursor.execute("select name from sqlite_master where type='table'")
        }
        if CHECK_TABLE not in tables:
            return {
                "available": False,
                "reason": f"table {CHECK_TABLE} not found",
                "tables_seen": len(tables),
            }
        columns = [row[1] for row in cursor.execute(f"pragma table_info({CHECK_TABLE})")]
        total = cursor.execute(f"select count(*) from {CHECK_TABLE}").fetchone()[0]
        found, missing, seen = [], [], set()
        for term in expects:
            rows = cursor.execute(
                f"select id, name from {CHECK_TABLE} where name like ? limit 5", (f"%{term}%",)
            ).fetchall()
            if rows:
                for record_id, name in rows:
                    if str(record_id) in seen:
                        continue
                    seen.add(str(record_id))
                    found.append({"probe": term, "id": str(record_id), "name": str(name)})
            else:
                missing.append({"probe": term, "table": CHECK_TABLE, "field": "name"})
        return {
            "available": True,
            "table": CHECK_TABLE,
            "columns": columns,
            "row_count": total,
            "found": found,
            "missing": missing,
        }
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--graph", required=True)
    parser.add_argument("--expect", default="")
    parser.add_argument("--issue-id", default="")
    parser.add_argument("--out", required=True)
    parser.add_argument("--stage", default="graph_key_probe")
    args = parser.parse_args()

    if not os.path.exists(args.graph):
        print(f"graph not found: {args.graph}", file=sys.stderr)
        return 2

    expects = [term.strip() for term in re.split(r"[,，]", args.expect) if term.strip()]
    result = probe(args.graph, expects)
    stat = os.stat(args.graph)

    receipt = {
        "receipt": "GRAPH_GAP_RECEIPT",
        "issue_id": args.issue_id or None,
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "graph": {
            "path": os.path.abspath(args.graph),
            "bytes": stat.st_size,
            "sha256": sha256_file(args.graph),
            "mtime": datetime.datetime.fromtimestamp(stat.st_mtime)
            .astimezone()
            .isoformat(timespec="seconds"),
        },
        "first_failure": {
            "stage": args.stage,
            "kind": "GRAPH_KEY_MISSING" if result.get("missing") else "NONE_REPRODUCED",
            "detail": (
                f"{len(result.get('missing', []))} 个预期病种键在 {CHECK_TABLE}.name 未命中"
                if result.get("missing")
                else "预期键全部命中；若上游仍报缺失，说明上游加载的不是这份 Graph"
            ),
        },
        "probe": result,
        "evidence": {
            "location": os.path.abspath(args.out),
            "method": "read-only sqlite LIKE probe; no clinical text exported",
        },
        "scope_note": (
            "本次仅核 Graph 内 disease 目录表（id/name）。M1/M2 工作簿、病种路由表、"
            "Stage A 消费链是另外的产物；本回执不对它们下结论。"
        ),
        "deidentified": True,
        "not_contained": ["病例原文", "患者身份", "处方/剂量内容"],
        "reported_by": "harness/local-engine",
        "pending_review": "翩翩核对 → 补 Graph 候选 → 本机复验",
    }

    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(receipt, handle, ensure_ascii=False, indent=1)

    print(json.dumps({
        "ok": True,
        "graph_sha256": receipt["graph"]["sha256"],
        "found": len(result.get("found", [])),
        "missing": len(result.get("missing", [])),
        "out": os.path.abspath(args.out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
