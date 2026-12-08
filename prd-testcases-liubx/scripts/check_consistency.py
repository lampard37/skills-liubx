#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_consistency.py —— 生成结果一致性与可复现性校验。

用途（对应「防幻觉与输出稳定」缺口）：
  1. diff    ：对同一需求两次生成的大纲做规范化比对，输出结构一致率与内容一致率，
               量化「多次执行是否稳定、可复现」；阈值不达标返回退出码 1。
  2. manifest：生成可复现清单（输入哈希 + 规范集 + Skill 版本 + 关键参数），
               用于确认两次生成的前提条件是否一致——前提不同则 diff 无意义。

规范化策略（消除「合理差异」，聚焦「内容漂移」）：
  - 去掉用例ID的版本后缀 @vN（增量更新会产生，不代表内容漂移）；
  - 去掉标题中的策略词前缀差异不处理（策略词属于内容，保留）；
  - 文本做空白折叠、全角/半角括号统一、句末标点统一；
  - 忽略空行与列表符号（- /*）差异，只比较文本内容项；
  - 忽略「待确认清单」L1 的序号差异（按标题文本匹配，不按出现顺序）。

用法：
    python check_consistency.py diff <a.md> <b.md> [--threshold 0.90] [--json]
    python check_consistency.py manifest --input <需求.md> --outline <大纲.md> \
        [--specs general,executable,priority-risk] [--skill-version 2.2.0] [--out <file.json>]

退出码：0 达标/成功；1 diff 不达标；2 用法/文件错误。
依赖：Python 3.8+，仅标准库。
"""

import argparse
import difflib
import hashlib
import json
import os
import re
import sys

CASE_RE = re.compile(r'^(TC-[A-Z0-9]+-\d{3})(?:@v\d+)?\s+\[(P[0-4])\]\s+(.*)$')
HEAD_RE = re.compile(r'^(#{1,4})\s+(.*)$')
BULLET_RE = re.compile(r'^\s*[-*]\s+(.*)$')

DEFAULT_THRESHOLD = 0.90


def _norm_text(s):
    """文本规范化：空白折叠、括号/标点统一，用于稳定比较。"""
    s = s.strip()
    s = s.replace('（', '(').replace('）', ')')
    s = s.replace('「', '"').replace('」', '"')
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[。.;；,，]$', '', s)
    return s


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def parse_outline(path):
    """解析大纲为结构化的 modules/cases，供比对使用。"""
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    modules = []
    cases = []
    cur_l1 = None
    cur_case = None
    cur_node = None
    for raw in lines:
        line = raw.rstrip()
        m = HEAD_RE.match(line)
        if m:
            level, title = len(m.group(1)), m.group(2).strip()
            cur_node = None
            if level == 2:
                cur_l1 = title
                modules.append(title)
            elif level == 3:
                cm = CASE_RE.match(title)
                if cm:
                    base_id, pri, scene = cm.group(1), cm.group(2), cm.group(3)
                else:
                    base_id, pri, scene = '', '', title
                cur_case = {"id": base_id, "priority": pri, "scene": _norm_text(scene),
                            "module": cur_l1 or "", "expected": [], "steps": [], "precondition": []}
                cases.append(cur_case)
            elif level == 4 and cur_case is not None:
                if title.startswith('预期'):
                    cur_node = 'expected'
                elif title.startswith('步骤'):
                    cur_node = 'steps'
                elif title.startswith('前置'):
                    cur_node = 'precondition'
                else:
                    cur_node = None
            continue
        b = BULLET_RE.match(line)
        if b and cur_case is not None and cur_node is not None:
            cur_case[cur_node].append(_norm_text(b.group(1)))
    return {"modules": modules, "cases": cases}


def _jaccard(a, b):
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _seq_ratio(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def diff_outlines(a, b):
    """比对两份大纲，返回结构/内容/综合一致率与差异清单。"""
    da, db = parse_outline(a), parse_outline(b)
    mod_sim = _jaccard(da["modules"], db["modules"])

    map_a = {}
    for c in da["cases"]:
        if c["id"]:
            map_a.setdefault(c["id"], []).append(c)
    map_b = {}
    for c in db["cases"]:
        if c["id"]:
            map_b.setdefault(c["id"], []).append(c)
    id_sim = _jaccard(map_a.keys(), map_b.keys())

    common = sorted(set(map_a) & set(map_b))
    scene_ratios, expected_ratios = [], []
    detail = []
    for cid in common:
        ca, cb = map_a[cid][0], map_b[cid][0]
        sr = _seq_ratio(ca["scene"], cb["scene"])
        er = _seq_ratio(' | '.join(ca["expected"]), ' | '.join(cb["expected"]))
        scene_ratios.append(sr)
        expected_ratios.append(er)
        if ca["priority"] != cb["priority"]:
            detail.append({"id": cid, "issue": "优先级变化",
                           "a": ca["priority"], "b": cb["priority"]})
        if er < 0.85:
            detail.append({"id": cid, "issue": "预期实质漂移",
                           "a": ' | '.join(ca["expected"]), "b": ' | '.join(cb["expected"])})
    only_a = sorted(set(map_a) - set(map_b))
    only_b = sorted(set(map_b) - set(map_a))
    for cid in only_a:
        detail.append({"id": cid, "issue": "仅存在于第一份"})
    for cid in only_b:
        detail.append({"id": cid, "issue": "仅存在于第二份"})

    content_sim = ((sum(scene_ratios) / len(scene_ratios)) if scene_ratios else 0.0,
                   (sum(expected_ratios) / len(expected_ratios)) if expected_ratios else 0.0)
    overall = round(0.30 * mod_sim + 0.20 * id_sim + 0.20 * content_sim[0] + 0.30 * content_sim[1], 4)
    return {
        "structure": {"module_jaccard": round(mod_sim, 4), "id_jaccard": round(id_sim, 4),
                      "cases_a": len(da["cases"]), "cases_b": len(db["cases"])},
        "content": {"scene_similarity": round(content_sim[0], 4),
                    "expected_similarity": round(content_sim[1], 4)},
        "overall": overall,
        "differences": detail,
    }


def make_manifest(args):
    manifest = {
        "skill_version": args.skill_version,
        "input": {"path": os.path.abspath(args.input), "sha256": _sha256(args.input)},
        "outline": {"path": os.path.abspath(args.outline), "sha256": _sha256(args.outline)},
        "specs": [s.strip() for s in args.specs.split(',') if s.strip()] if args.specs else [],
        "params": {"threshold": args.threshold},
        "note": "前提清单：diff 前须确认两次生成的 input sha256 与 specs 一致，否则一致率无意义。",
    }
    return manifest


def main():
    ap = argparse.ArgumentParser(description="生成结果一致性与可复现性校验")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("diff", help="比对两份大纲的一致性")
    d.add_argument("a")
    d.add_argument("b")
    d.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    d.add_argument("--json", action="store_true")

    m = sub.add_parser("manifest", help="生成可复现前提清单")
    m.add_argument("--input", required=True)
    m.add_argument("--outline", required=True)
    m.add_argument("--specs", default="default")
    m.add_argument("--skill-version", default="unknown")
    m.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    m.add_argument("--out")

    args = ap.parse_args()
    try:
        if args.cmd == "diff":
            result = diff_outlines(args.a, args.b)
            passed = result["overall"] >= args.threshold
            result["threshold"] = args.threshold
            result["passed"] = passed
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(f"结构：模块 Jaccard={result['structure']['module_jaccard']}, "
                      f"ID Jaccard={result['structure']['id_jaccard']} "
                      f"({result['structure']['cases_a']} vs {result['structure']['cases_b']} 条)")
                print(f"内容：场景={result['content']['scene_similarity']}, "
                      f"预期={result['content']['expected_similarity']}")
                print(f"综合一致率={result['overall']}（阈值 {args.threshold}）→ "
                      f"{'达标' if passed else '不达标'}")
                for x in result["differences"][:20]:
                    print(f"  - {x['id']}: {x['issue']}")
                if len(result["differences"]) > 20:
                    print(f"  ... 另有 {len(result['differences']) - 20} 处差异（用 --json 查看全部）")
            return 0 if passed else 1
        if args.cmd == "manifest":
            mf = make_manifest(args)
            text = json.dumps(mf, ensure_ascii=False, indent=2)
            if args.out:
                with open(args.out, 'w', encoding='utf-8') as f:
                    f.write(text + '\n')
                print(f"已生成可复现清单：{args.out}")
            else:
                print(text)
            return 0
    except FileNotFoundError as exc:
        print(f"找不到文件：{exc}", file=sys.stderr)
        return 2
    except (UnicodeError, OSError) as exc:
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == '__main__':
    sys.exit(main())
