#!/usr/bin/env python3
"""回归测试：拿固定用例打桥接，逐条断言，出可存档的报告。

只读断言，不判医学对错：查的是"链路有没有坏"，不是"答案对不对"。
"""
import argparse
import datetime
import json
import re
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BRIDGE = "http://127.0.0.1:9034/query"
ENUM_RE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}\b")


def ask(text: str, timeout: int = 600) -> dict:
    body = json.dumps({"query": text, "mode": "smolagents"}).encode()
    req = urllib.request.Request(
        BRIDGE, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/x-ndjson",
                 "Origin": "http://127.0.0.1:8099"},
    )
    t0 = time.time()
    result = None
    error = None
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for line in resp:
            event = json.loads(line)
            if event.get("kind") == "completed":
                result = event.get("result") or {}
            elif event.get("kind") == "run_error":
                error = event.get("message")
    return {"result": result, "error": error, "elapsed": round(time.time() - t0, 1)}


def check(case: dict, got: dict) -> list:
    fails = []
    res = got["result"] or {}
    answer = res.get("answer") or ""
    mode = res.get("mode") or res.get("query_mode")
    a = case.get("assert") or {}

    if got["error"] and "mode" not in a:
        fails.append(f"run_error: {got['error']}")
    if a.get("mode") and mode != a["mode"]:
        fails.append(f"mode={mode} 期望 {a['mode']}")
    for token in a.get("contains") or []:
        if token not in answer:
            fails.append(f"缺少片段：{token}")
    if a.get("no_enum"):
        leaked = sorted(set(ENUM_RE.findall(answer)))
        if leaked:
            fails.append("枚举泄漏：" + "、".join(leaked[:5]))
    if not answer.strip():
        fails.append("回答为空")
    return fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(HERE / "cases.jsonl"))
    ap.add_argument("--only", default="", help="只跑指定前缀，如 L 表示轻量检索")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    cases = [json.loads(line) for line in Path(args.cases).read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.only:
        cases = [c for c in cases if c["id"].startswith(args.only)]

    rows, failed = [], 0
    for case in cases:
        try:
            got = ask(case["input"])
        except Exception as error:  # noqa: BLE001
            got = {"result": None, "error": repr(error)[:120], "elapsed": 0}
        fails = check(case, got)
        if fails:
            failed += 1
        rows.append({"id": case["id"], "input": case["input"], "elapsed": got["elapsed"],
                     "ok": not fails, "fails": fails})

    report = {
        "report": "REGRESSION", "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "total": len(rows), "failed": failed, "rows": rows,
    }
    out = args.out or str(HERE / f"report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    for row in rows:
        mark = "PASS" if row["ok"] else "FAIL"
        print(f"{mark} {row['id']:4} {row['elapsed']:>6}s  {row['input'][:24]}"
              + ("" if row["ok"] else "  ← " + "；".join(row["fails"])))
    print(f"\n{len(rows) - failed}/{len(rows)} 通过 · 报告 {out}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
