#!/usr/bin/env python3
"""批次验收壳：把数据方交来的包，机械地分成「可入库 / 需退修 / 冲突」三类。

设计约束：
  - 只读，不改包、不写 Graph；
  - 不判断医学对错，只判断"能不能进入人工复核"；
  - 任何一项缺失都记到具体条目，不整包一句话否决。

用法：
  python3 batch_verify.py --zip <包.zip> [--sample 0.1] [--out 报告.json]
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
import zipfile
from collections import defaultdict

FORMULA_SUFFIX = ("汤", "丸", "散", "饮", "丹", "膏", "煎", "方", "颗粒", "胶囊", "口服液")
NON_FORMULA_HINTS = ("等为", "选项", "分列", "备选例", "之类")
REQUIRED_ROOT = ("workorder", "disease_ref", "sources")


def normalize_formula(name: str) -> str:
    return re.sub(r"(加减|加味|合方|或.*|方)$", "", (name or "").strip()).strip()


def looks_like_formula(name: str) -> bool:
    if not name or len(name) > 30:
        return False
    if any(h in name for h in NON_FORMULA_HINTS):
        return False
    return name.endswith(FORMULA_SUFFIX) or "合" in name


def file_sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(root: str) -> dict:
    path = os.path.join(root, "MANIFEST.sha256")
    if not os.path.exists(path):
        return {"ok": False, "reason": "MANIFEST.sha256 missing"}
    bad, checked = [], 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            want, name = parts[0], parts[-1].lstrip("*")
            full = os.path.join(root, name)
            if not os.path.exists(full):
                bad.append({"file": name, "issue": "MISSING"})
                continue
            checked += 1
            if file_sha(full) != want:
                bad.append({"file": name, "issue": "SHA_MISMATCH"})
    return {"ok": not bad, "checked": checked, "bad": bad}


def check_disease(doc: dict) -> list:
    """返回该病的问题列表；空列表 = 可进入人工复核。"""
    issues = []

    for key in ("workorder",):
        if not doc.get(key):
            issues.append({"level": "FATAL", "code": "MISSING_FIELD", "field": key})

    # 两种 schema 都接受：V2 的 disease.prefix / V1 的 disease_ref
    disease = doc.get("disease") or doc.get("disease_ref") or {}
    if isinstance(disease, dict):
        name = (disease.get("western_name") or disease.get("canonical_name")
                or disease.get("name"))
        did = (disease.get("graph_disease_id") or disease.get("canonical_id")
               or disease.get("disease_id"))
        if not name:
            issues.append({"level": "FATAL", "code": "UNRESOLVED_DISEASE_NAME",
                           "field": "western_name|canonical_name"})
        if not did:
            issues.append({"level": "FATAL", "code": "UNRESOLVED_GRAPH_ID",
                           "field": "graph_disease_id|canonical_id"})
    else:
        issues.append({"level": "FATAL", "code": "BAD_SHAPE", "field": "disease"})

    prefix = doc.get("prefix") or {}
    if prefix:
        if not prefix.get("quote"):
            issues.append({"level": "MAJOR", "code": "MISSING_QUOTE"})
        if not prefix.get("section"):
            issues.append({"level": "MAJOR", "code": "MISSING_SECTION"})
        if prefix.get("evidence_grade") not in (
            "A_CONSENSUS", "B_TEXTBOOK", "C_LITERATURE_DISTRIBUTION", "D_SINGLE_STUDY", "E_UNRESOLVED"):
            issues.append({"level": "MAJOR", "code": "BAD_EVIDENCE_GRADE",
                           "value": prefix.get("evidence_grade")})

    # 上游自查（V2 硬要求）
    selfcheck = doc.get("graph_existing_ids")
    if not isinstance(selfcheck, dict):
        issues.append({"level": "FATAL", "code": "NO_GRAPH_SELFCHECK"})
    else:
        if selfcheck.get("checked") is not True:
            issues.append({"level": "FATAL", "code": "GRAPH_NOT_CHECKED"})
        if not selfcheck.get("graph_sha256"):
            issues.append({"level": "MAJOR", "code": "SELFCHECK_NO_GRAPH_SHA"})
        if selfcheck.get("status") not in ("FOUND", "NOT_FOUND"):
            issues.append({"level": "MAJOR", "code": "SELFCHECK_BAD_STATUS"})

    # 方剂表：过滤非方剂条目
    refs = doc.get("zh_formula_module_refs") or doc.get("zh_refs") or []
    names, non_formula = [], []
    for ref in refs:
        if not isinstance(ref, dict):
            continue
        name = ref.get("intervention_name") or ref.get("formula") or ""
        if not name:
            issues.append({"level": "MAJOR", "code": "EMPTY_FORMULA_NAME"})
            continue
        if looks_like_formula(name):
            names.append(normalize_formula(name))
        else:
            non_formula.append(name)
    if non_formula:
        issues.append({"level": "MAJOR", "code": "NON_FORMULA_IN_TABLE", "items": non_formula})

    # 7.3 验收：主方版本 / 差分记录 / 加味数量
    version = (doc.get("formula_version") or
               (doc.get("main_formula") or {}).get("version") if isinstance(doc.get("main_formula"), dict) else None)
    if not version:
        issues.append({"level": "MAJOR", "code": "NO_FORMULA_VERSION"})
    if not (doc.get("modification_diff") or doc.get("modifications")):
        issues.append({"level": "MINOR", "code": "NO_MODIFICATION_DIFF"})
    added = doc.get("added_herbs") or []
    if isinstance(added, list) and len(added) > 5:
        issues.append({"level": "MAJOR", "code": "TOO_MANY_ADDITIONS", "count": len(added)})

    dupes = []  # filled below
    counts = defaultdict(int)
    for n in names:
        counts[n] += 1
    dupes = [n for n, c in counts.items() if c > 1]
    if dupes:
        issues.append({"level": "MINOR", "code": "DUPLICATE_FORMULA", "items": dupes})

    return issues


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--sample", type=float, default=0.1)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    root = os.path.splitext(args.zip)[0] + "_unzipped"
    os.makedirs(root, exist_ok=True)
    with zipfile.ZipFile(args.zip) as z:
        z.extractall(root)

    manifest = verify_manifest(root)
    docs, broken = [], []
    for name in sorted(os.listdir(root)):
        if not name.startswith("DISEASE_") or not name.endswith(".json"):
            continue
        try:
            doc = json.load(open(os.path.join(root, name), encoding="utf-8"))
        except Exception as error:  # noqa: BLE001
            broken.append({"file": name, "error": str(error)[:120]})
            continue
        issues = check_disease(doc)
        docs.append({"file": name, "issues": issues,
                     "disease": (doc.get("disease") or doc.get("disease_ref") or {}).get("western_name")
                     or (doc.get("disease_ref") or {}).get("name"),
                     "window_id": doc.get("window_id") or (doc.get("disease_ref") or {}).get("window_id"),
                     "formulas": [r.get("intervention_name") for r in (doc.get("zh_formula_module_refs") or [])]})

    fatal = [d for d in docs if any(i["level"] == "FATAL" for i in d["issues"])]
    fix = [d for d in docs if d["issues"] and d not in fatal]
    ok = [d for d in docs if not d["issues"]]

    # 跨窗口冲突：同病两窗口给出不同方剂集合
    by_disease = defaultdict(list)
    for d in docs:
        if d["disease"]:
            by_disease[d["disease"]].append(d)
    conflicts = []
    for name, group in by_disease.items():
        if len(group) < 2:
            continue
        sets = {frozenset(normalize_formula(x) for x in (g["formulas"] or []) if x) for g in group}
        if len(sets) > 1:
            conflicts.append({"disease": name, "windows": [g.get("window_id") or g["file"] for g in group]})

    sample = random.sample(ok, max(1, int(len(ok) * args.sample))) if ok else []
    report = {
        "zip": os.path.abspath(args.zip),
        "zip_sha256": file_sha(args.zip),
        "manifest": manifest,
        "counts": {"diseases": len(docs), "ok": len(ok), "need_fix": len(fix), "fatal": len(fatal),
                   "conflicts": len(conflicts), "broken_json": len(broken)},
        "ok": [d["file"] for d in ok],
        "need_fix": fix,
        "fatal": fatal,
        "conflicts": conflicts,
        "broken": broken,
        "sample_for_source_check": [d["file"] for d in sample],
    }
    out = args.out or os.path.splitext(args.zip)[0] + "_verify.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: report[k] for k in ("counts", "manifest")}, ensure_ascii=False, indent=1))
    print("report:", os.path.abspath(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
