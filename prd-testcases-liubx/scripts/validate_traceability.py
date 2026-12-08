#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_traceability.py —— 需求↔用例交叉校验与语义回溯。

用途（对应此前评估「与需求匹配（弱）」与「语义回溯原文校验（无）」缺口）：
  既有校验器只读大纲、不看需求原文，追踪矩阵是模型自填自审。本脚本读取
  .requirement_map.md 基线与需求原文做交叉验证，把「自填自审」变成「双向核对」。

检查项：
  1. ID 双向一致：矩阵覆盖用例ID ↔ 大纲实际 L2 ID（幽灵引用 / 追踪缺口）；
  2. 覆盖率实算：已覆盖可测条目 / 可测条目总数，目标 100%；
  3. 澄清闭环：严重度=阻断且处置=待用户澄清 → 错误，阻断交付；
  4. 语义回溯：预期/步骤中的关键 token（数字/错误码/引号文案/枚举值）须能在
     需求原文找到依据（--strict-source 时升级为错误）；
  5. 编号规范：大纲 L2 ID 格式合法、全局唯一。

用法：
    python validate_traceability.py --outline <大纲.md> --map <.requirement_map.md> \
        [--source <需求.md>] [--strict-source] [--json]

退出码：0 通过；1 校验错误；2 用法/文件错误。
依赖：Python 3.8+，仅标准库。
"""

import argparse
import json
import re
import sys

CASE_RE = re.compile(r'^(TC-[A-Z0-9]+-\d{3})(?:@v\d+)?\s+\[(P[0-4])\]\s+(.*)$')
HEAD_RE = re.compile(r'^(#{1,6})\s+(.*)$')
TABLE_ROW_RE = re.compile(r'^\|(.+)\|$')


def _cells(line):
    m = TABLE_ROW_RE.match(line.strip())
    if not m:
        return None
    return [c.strip() for c in m.group(1).split('|')]


def parse_outline(path):
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    ids, bodies = [], []
    cur = None
    cur_node = None
    for raw in lines:
        line = raw.rstrip()
        m = HEAD_RE.match(line)
        if m:
            level, title = len(m.group(1)), m.group(2).strip()
            cur_node = None
            if level == 3:
                cm = CASE_RE.match(title)
                if cm:
                    cur = {"id": cm.group(1), "priority": cm.group(2),
                           "scene": cm.group(3), "text": ""}
                    ids.append(cm.group(1))
                    bodies.append(cur)
                else:
                    cur = None
            elif level < 3:
                cur = None
            continue
        if cur is not None:
            cur["text"] += '\n' + line
    return {"ids": ids, "bodies": bodies}


def parse_map(path):
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    result = {"items": {}, "matrix": [], "clarifications": [], "coverage_declared": None}
    section = None
    header = None
    for raw in lines:
        line = raw.strip()
        h = HEAD_RE.match(line)
        if h:
            t = h.group(2)
            if '需求条目清单' in t:
                section = 'items'
            elif '追踪矩阵' in t:
                section = 'matrix'
            elif '澄清清单' in t:
                section = 'clarifications'
            elif '覆盖率' in t:
                section = 'coverage'
            else:
                section = None
            header = None
            continue
        if line.startswith('覆盖率：') or line.startswith('- 覆盖率：'):
            mm = re.search(r'(\d+(?:\.\d+)?)\s*%', line)
            if mm:
                result["coverage_declared"] = float(mm.group(1))
            continue
        cells = _cells(line)
        if cells is None:
            continue
        if set(cells[0]) <= set('-: '):
            header = cells
            continue
        if section == 'items' and header and len(cells) >= 2:
            result["items"][cells[0]] = {"desc": cells[2] if len(cells) > 2 else "",
                                          "testable": cells[3] if len(cells) > 3 else "",
                                          "risk": cells[4] if len(cells) > 4 else ""}
        elif section == 'matrix' and header and len(cells) >= 3:
            rid = cells[0]
            covered = [c.strip() for c in re.findall(r'TC-[A-Z0-9]+-\d{3}(?:@v\d+)?', cells[2])]
            result["matrix"].append({"id": rid, "module": cells[1],
                                     "covered": covered, "status": cells[-1]})
        elif section == 'clarifications' and header and len(cells) >= 5:
            result["clarifications"].append({"id": cells[0], "type": cells[1],
                                             "severity": cells[4], "disposition": cells[5] if len(cells) > 5 else ""})
    return result


def extract_tokens(text):
    """抽取需原文回溯的关键 token：错误码、数字量、带引号文案、枚举大写值。"""
    toks = set()
    for m in re.findall(r'[A-Z]{2,}_\d+|[A-Z]{3,}\d*|\b[Ee]\d{3,}\b', text):
        toks.add(m)
    for m in re.findall(r'\d+(?:\.\d+)?\s*(?:位|分钟|秒|小时|天|次|元|%|KB|MB|GB)?', text):
        if m.strip():
            toks.add(m.strip())
    for m in re.findall(r'[""\u201c\u201d「」\']([^"\u201c\u201d「」\']{2,20})[""\u201c\u201d「」\']', text):
        toks.add(m)
    return toks


def validate(outline_path, map_path, source_path=None, strict_source=False):
    errors, warnings = [], []
    ol = parse_outline(outline_path)
    mp = parse_map(map_path)

    # 5. 编号合法与唯一
    if len(ol["ids"]) != len(set(ol["ids"])):
        dup = {x for x in ol["ids"] if ol["ids"].count(x) > 1}
        errors.append(f"大纲用例ID重复：{sorted(dup)}")
    outline_ids = set(ol["ids"])

    # 1. ID 双向一致
    matrix_ids = set()
    for row in mp["matrix"]:
        for cid in row["covered"]:
            matrix_ids.add(re.sub(r'@v\d+$', '', cid))
    ghost = sorted(matrix_ids - outline_ids)
    gap = sorted(outline_ids - matrix_ids)
    if ghost:
        errors.append(f"追踪矩阵引用了大纲中不存在的用例ID（幽灵引用）：{ghost}")
    if gap:
        errors.append(f"大纲用例未在追踪矩阵登记（追踪缺口）：{gap[:20]}")

    # 2. 覆盖率实算
    testable = {rid for rid, meta in mp["items"].items() if '可测' in meta.get("testable", "")}
    if not testable:
        testable = set(mp["items"].keys())
    covered_items = set()
    for row in mp["matrix"]:
        if row["id"] in testable and row["covered"] and '未覆盖' not in row["status"]:
            covered_items.add(row["id"])
    uncovered = sorted(testable - covered_items)
    no_reason = [r["id"] for r in mp["matrix"]
                 if r["id"] in uncovered and '原因' not in r["status"]]
    coverage = round(100.0 * len(covered_items) / len(testable), 2) if testable else 0.0
    if coverage < 100.0:
        errors.append(f"需求覆盖率实算 {coverage}%（{len(covered_items)}/{len(testable)}），"
                      f"未覆盖：{uncovered}")
    if no_reason:
        errors.append(f"未覆盖条目未标注原因：{no_reason}")
    if mp["coverage_declared"] is not None and abs(mp["coverage_declared"] - coverage) > 0.5:
        warnings.append(f"声明覆盖率 {mp['coverage_declared']}% 与实算 {coverage}% 不一致")

    # 3. 澄清闭环
    for c in mp["clarifications"]:
        if '阻断' in c["severity"] and ('待' in c["disposition"] or not c["disposition"]):
            errors.append(f"阻断级澄清未闭环：{c['id']}（{c['type']}），处置={c['disposition'] or '空'}")

    # 4. 语义回溯
    source_text = ""
    if source_path:
        with open(source_path, 'r', encoding='utf-8') as f:
            source_text = f.read()
        source_norm = re.sub(r'\s+', '', source_text)
        unsourced = []
        for body in ol["bodies"]:
            toks = extract_tokens(body["text"])
            if not toks:
                continue
            missing = [t for t in toks if re.sub(r'\s+', '', t) not in source_norm]
            if missing:
                unsourced.append({"id": body["id"], "tokens": sorted(missing)})
        if unsourced:
            msg = f"{len(unsourced)} 条用例含无原文依据的关键 token（如 {unsourced[0]['tokens'][:3]}）"
            if strict_source:
                errors.append("语义回溯失败：" + msg)
            else:
                warnings.append("语义回溯告警：" + msg + "（--strict-source 可升级为错误）")

    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "outline_cases": len(ol["ids"]),
            "testable_items": len(testable),
            "coverage_pct": coverage,
            "ghost_refs": ghost,
            "trace_gaps": gap,
            "open_blockers": [c["id"] for c in mp["clarifications"]
                              if '阻断' in c["severity"] and ('待' in c["disposition"] or not c["disposition"])],
        },
    }


def main():
    ap = argparse.ArgumentParser(description="需求↔用例交叉校验与语义回溯")
    ap.add_argument("--outline", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--source")
    ap.add_argument("--strict-source", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        r = validate(args.outline, args.map, args.source, args.strict_source)
    except FileNotFoundError as exc:
        print(f"找不到文件：{exc}", file=sys.stderr)
        return 2
    except (UnicodeError, OSError) as exc:
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        m = r["metrics"]
        print(f"用例 {m['outline_cases']} 条 / 可测条目 {m['testable_items']} 项；"
              f"覆盖率 {m['coverage_pct']}%")
        for w in r["warnings"]:
            print("WARN " + w)
        for e in r["errors"]:
            print("ERR  " + e)
        print("\n交叉校验通过" if r["passed"] else f"\n交叉校验未通过：{len(r['errors'])} 处错误")
    return 0 if r["passed"] else 1


if __name__ == '__main__':
    sys.exit(main())
