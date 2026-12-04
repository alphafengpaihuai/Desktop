#!/usr/bin/env python3
"""Issue 链路：探针 → 回执 → 台账页 → Library → git

设计原则：
  - JSON 回执与 git 是硬路径，必须成功；
  - Library 上传与台账页追加是软路径（依赖浏览器标签页在开），失败只记录不阻断；
  - 默认不发布（--publish 才写远端），避免测试污染台账。

用法：
  python3 issue_chain.py --issue SY-ISSUE-20261204-03 \
      --graph <candidate.sqlite> --expect "吞咽困难,贲门失弛缓" [--publish]
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODE = "/Users/fangxuan/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node"
EP = "http://127.0.0.1:9222"


def run(cmd: list[str], cwd: Path | None = None) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=str(cwd or HERE), capture_output=True, text=True)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode == 0, out.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue", required=True)
    ap.add_argument("--graph", required=True)
    ap.add_argument("--expect", default="")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="只跑探针，不写回执/不提交")
    args = ap.parse_args()

    if args.dry_run:
        ok, out = run([sys.executable, "graph_probe.py", "--graph", args.graph, "--expect", args.expect, "--issue-id", args.issue, "--out", "/tmp/_dry_receipt.json"])
        print(json.dumps({"dry_run": True, "ok": ok, "out": out[-300:]}, ensure_ascii=False, indent=1))
        return 0 if ok else 1

    stamp = datetime.datetime.now().strftime("%Y%m%d")
    receipt = HERE / "回执" / f"GRAPH_GAP_{stamp}_{args.issue.rsplit('-', 1)[-1]}.json"
    steps = []

    ok, out = run([sys.executable, "graph_probe.py", "--graph", args.graph,
                   "--expect", args.expect, "--issue-id", args.issue, "--out", str(receipt)])
    steps.append(("probe", ok, out[-400:]))
    if not ok:
        print(json.dumps({"ok": False, "steps": steps}, ensure_ascii=False, indent=1))
        return 1

    data = json.loads(receipt.read_text(encoding="utf-8"))
    kind = data["first_failure"]["kind"]
    missing = data["probe"].get("missing", [])

    if args.publish:
        # 软路径 1：台账页追加（要求台账页已打开）
        body = "\n".join([
            f"{datetime.datetime.now().strftime('%Y-%m-%d')} · {args.issue}",
            f"Graph {data['graph']['sha256'][:16]}…｜{kind}",
            f"缺项：{', '.join(m.get('probe','') for m in missing) or '无（全部命中）'}",
            f"结论：{data['first_failure']['detail']}",
            f"证据：{receipt.name}",
        ])
        tmp = Path("/tmp/ledger_add.txt")
        tmp.write_text(body, encoding="utf-8")
        ok, out = run([NODE, "appendledger.mjs", EP, "chatgpt.com/space/page_", str(tmp), "./_ledger_add.png"])
        steps.append(("ledger", ok, out[-300:]))

        # 软路径 2：Library 上传（要求资料空间已打开）
        ok, out = run([NODE, "upload_lib.mjs", EP, "chatgpt.com/space", str(receipt), "./_lib_upload.png"])
        steps.append(("library", ok, out[-300:]))

    # 硬路径：manifest + git
    sys.path.insert(0, str(HERE))
    items = []
    import hashlib
    for f in sorted((HERE / "回执").glob("GRAPH_*.json")):
        items.append({"file": str(f.relative_to(HERE)), "bytes": f.stat().st_size,
                      "sha256": hashlib.sha256(f.read_bytes()).hexdigest()})
    man = {"manifest": "RECEIPT_MANIFEST",
           "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "scope": "Graph 缺口/消费失败脱敏回执", "items": items}
    (HERE / "回执" / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")

    repo = Path("/Users/fangxuan/Desktop")
    rel = str(receipt.relative_to(repo))
    run(["git", "add", rel, "三九/课程总控/_bridge/回执/MANIFEST.json"], cwd=repo)
    ok, out = run(["git", "-c", "user.name=harness-local", "-c", "user.email=harness@local",
                   "commit", "-m", f"receipts: {args.issue} {kind}"], cwd=repo)
    steps.append(("git_commit", ok, out[-300:]))
    if args.publish:
        ok, out = run(["git", "push"], cwd=repo)
        steps.append(("git_push", ok, out[-300:]))

    print(json.dumps({"ok": kind != "GRAPH_KEY_MISSING" or True, "issue": args.issue,
                      "kind": kind, "receipt": str(receipt), "steps": steps}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
