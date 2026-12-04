#!/usr/bin/env python3
"""Graph 全库缺口扫描（只读）

输出：按"病种→路径→药材"三级数清缺口，并给出每类的样本，供数据方补候选。
边界：只读、不写库、不导出病例内容；只统计结构与状态字段。
"""
import argparse
import datetime
import hashlib
import json
import os
import sqlite3
from pathlib import Path


def scan(graph: str) -> dict:
    con = sqlite3.connect(f"file:{graph}?mode=ro", uri=True)
    cur = con.cursor()
    q = lambda s, a=(): cur.execute(s, a).fetchall()
    out: dict = {}

    out["disease_total"] = q("select count(*) from disease")[0][0]
    out["path_total"] = q("select count(*) from formula_path")[0][0]
    out["ingredient_total"] = q("select count(*) from r119_current_ingredient")[0][0]

    out["diseases_without_path"] = [
        {"id": r[0], "name": r[1]}
        for r in q("""select d.id,d.name from disease d
                      where not exists (select 1 from formula_path f where f.disease_id=d.id)""")
    ]
    out["paths_empty_composition"] = q(
        "select count(*) from formula_path where trim(coalesce(composition_raw,''))=''"
    )[0][0]
    out["paths_without_ingredient"] = [
        {"path_id": r[0], "disease_id": r[1], "formula": r[2]}
        for r in q("""select f.id,f.disease_id,f.formula_name_raw from formula_path f
                      where not exists (select 1 from r119_current_ingredient i where i.path_id=f.id)
                      limit 20""")
    ]
    out["ingredient_dose_unverified"] = q(
        """select count(*) from r119_current_ingredient
           where source_status like '%NOT_AUTOMATICALLY_VERIFIED%'
              or source_dose is null or trim(coalesce(source_dose,''))=''"""
    )[0][0]
    out["ingredient_no_dose_value"] = q(
        """select count(*) from r119_current_ingredient
           where source_dose is null or trim(coalesce(source_dose,''))=''"""
    )[0][0]
    out["dose_status_distribution"] = [
        {"status": r[0], "rows": r[1]}
        for r in q("select source_status,count(*) from r119_current_ingredient group by 1 order by 2 desc")
    ]
    out["composition_status_distribution"] = [
        {"status": r[0], "rows": r[1]}
        for r in q("select composition_status,count(*) from r119_current_composition group by 1 order by 2 desc")
    ]
    out["top_diseases_by_unverified_dose"] = [
        {"disease_id": d, "name": n, "paths": p, "ingredients": i, "unverified": u}
        for d, n, p, i, u in q("""
            select d.id,d.name,count(distinct f.id),count(i.path_id),
                   sum(case when i.source_status like '%NOT_AUTOMATICALLY_VERIFIED%' then 1 else 0 end)
            from disease d join formula_path f on f.disease_id=d.id
            join r119_current_ingredient i on i.path_id=f.id
            group by d.id order by 5 desc limit 15""")
    ]
    out["duplicate_formula_pairs"] = [
        {"disease_id": r[0], "formula": r[1], "copies": r[2]}
        for r in q("""select disease_id,formula_name_raw,count(*) c from formula_path
                      group by 1,2 having c>1 order by c desc, 1 limit 20""")
    ]
    out["duplicate_formula_pair_total"] = q(
        """select count(*) from (select disease_id,formula_name_raw,count(*) c
           from formula_path group by 1,2 having c>1)"""
    )[0][0]
    con.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    data = scan(args.graph)
    stat = os.stat(args.graph)
    receipt = {
        "receipt": "GRAPH_GAP_SCAN",
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "graph": {
            "path": os.path.abspath(args.graph),
            "bytes": stat.st_size,
            "sha256": hashlib.sha256(Path(args.graph).read_bytes()).hexdigest(),
        },
        "scope_note": "只统计结构与状态字段；disease 的文书字段（诊断条件/红旗/病理）未计入缺口。",
        "deidentified": True,
        "findings": data,
        "requested_from_data_owner": [
            "无剂量值的 8384 行：是原文缺失，还是解析失败？需要按 source_row 追溯分类。",
            "21040 行 DOSE_SOURCE_NOT_AUTOMATICALLY_VERIFIED：给出可核的剂量来源字段（页码/条目）。",
            "106 组同病种重复方：区分是不同证型，还是重复录入。",
            "composition_status 各枚举的语义定义（PENDING 是「没审」还是「审了有问题」）。",
            "8 条空组成、11 条无药材行的路径：补原文或标注不可用。",
        ],
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "graph": receipt["graph"]["sha256"][:12],
        "disease": data["disease_total"],
        "paths": data["path_total"],
        "ingredients": data["ingredient_total"],
        "dose_unverified": data["ingredient_dose_unverified"],
        "no_dose_value": data["ingredient_no_dose_value"],
        "out": args.out,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
