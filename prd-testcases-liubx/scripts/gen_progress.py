#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_progress.py —— 逐 L1 分层生成进度管理（断点续接）。

用 .gen_progress.json 记录每个 L1 的状态；next 优先返回 in_progress 模块，
再返回首个 pending 模块，使中断后可从断点恢复而不重复生成。仅标准库。

用法：
    python scripts/gen_progress.py init --l1 "会话管理,渠道转接" --outline out.md --progress .gen_progress.json
    python scripts/gen_progress.py status [--progress .gen_progress.json]
    python scripts/gen_progress.py next  [--progress .gen_progress.json] [--json]
    python scripts/gen_progress.py mark --l1 "会话管理" --cases 12 --summary .stage_summary.md [--progress .gen_progress.json]

退出码：0 成功；1 状态冲突/写入失败；2 用法/文件错误。
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

DEFAULT_PROGRESS = ".gen_progress.json"
VALID_STATUS = {"pending", "in_progress", "done"}


def now():
    return datetime.now(timezone.utc).isoformat()


def load(path):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"找不到进度文件：{path}")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"进度文件损坏：{exc}") from exc
    if data.get("version") != 1 or not isinstance(data.get("modules"), list):
        raise ValueError("进度文件格式不符合 version=1 规范，需从阶段摘要与大纲重建")
    seen = set()
    for m in data["modules"]:
        if m.get("status") not in VALID_STATUS:
            raise ValueError(f"非法状态：{m.get('status')}")
        if m["l1"] in seen:
            raise ValueError(f"重复 L1：{m['l1']}")
        seen.add(m["l1"])
    return data


def save(path, data):
    data["updated_at"] = now()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as exc:
        raise OSError(f"写入进度文件失败：{exc}") from exc


def cmd_init(args):
    names = [n.strip() for n in args.l1.split(",") if n.strip()]
    if not names:
        print("--l1 至少需要一个模块名", file=sys.stderr)
        return 2
    if os.path.exists(args.progress) and not args.overwrite:
        print(f"进度文件已存在：{args.progress}（如需重建请加 --overwrite）", file=sys.stderr)
        return 1
    data = {
        "version": 1,
        "outline": args.outline,
        "chunk_manifest": args.manifest,
        "modules": [{"l1": n, "status": "pending", "case_count": 0,
                     "summary": None, "updated_at": None} for n in names],
        "overrides": {},
        "created_at": now(),
        "updated_at": now(),
    }
    if args.max_tokens:
        data["overrides"]["context_max_tokens"] = args.max_tokens
    save(args.progress, data)
    print(f"已初始化进度：{args.progress}（{len(names)} 个 L1）")
    return 0


def cmd_status(args):
    try:
        data = load(args.progress)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    counts = {s: 0 for s in VALID_STATUS}
    for m in data["modules"]:
        counts[m["status"]] += 1
    print(f"进度文件：{args.progress}；大纲：{data.get('outline') or '未指定'}")
    print(f"总计 {len(data['modules'])} 个 L1："
          f"pending={counts['pending']} in_progress={counts['in_progress']} done={counts['done']}")
    for m in data["modules"]:
        print(f"  [{m['status']:<11}] {m['l1']}"
              f"  用例={m.get('case_count', 0)}"
              f"  摘要={m.get('summary') or '—'}")
    return 0


def cmd_next(args):
    try:
        data = load(args.progress)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    target = next((m for m in data["modules"] if m["status"] == "in_progress"), None)
    if target is None:
        target = next((m for m in data["modules"] if m["status"] == "pending"), None)
    if target is None:
        print(json.dumps({"next": None, "message": "全部 L1 已完成"}, ensure_ascii=False)
              if args.json else "全部 L1 已完成")
        return 0
    if target["status"] == "pending":
        target["status"] = "in_progress"
        target["updated_at"] = now()
        save(args.progress, data)
    payload = {"next": target["l1"], "status": target["status"],
               "outline": data.get("outline"),
               "chunk_manifest": data.get("chunk_manifest"),
               "max_tokens": data.get("overrides", {}).get("context_max_tokens"),
               "hint": "先按用例ID检查大纲中该 L1 已有内容，避免重复生成；完成后用 mark 登记并写阶段摘要"}
    print(json.dumps(payload, ensure_ascii=False) if args.json
          else f"下一 L1：{target['l1']}（{target['status']}）\n提示：{payload['hint']}")
    return 0


def cmd_mark(args):
    try:
        data = load(args.progress)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.cases < 0:
        print("--cases 不能为负数", file=sys.stderr)
        return 2
    if args.summary and not os.path.isfile(args.summary):
        print(f"阶段摘要不存在：{args.summary}（须先落盘 .stage_summary.md）", file=sys.stderr)
        return 1
    target = next((m for m in data["modules"] if m["l1"] == args.l1), None)
    if target is None:
        print(f"未登记 L1：{args.l1}", file=sys.stderr)
        return 1
    target.update({"status": "done", "case_count": args.cases,
                   "summary": args.summary, "updated_at": now()})
    save(args.progress, data)
    remaining = sum(1 for m in data["modules"] if m["status"] != "done")
    print(f"已标记完成：{args.l1}（{args.cases} 条用例）；剩余 {remaining} 个 L1")
    return 0


def main():
    ap = argparse.ArgumentParser(description="逐 L1 分层生成进度管理（断点续接）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="初始化进度")
    p.add_argument("--l1", required=True, help="逗号分隔的 L1 列表")
    p.add_argument("--outline", help="大纲文件路径")
    p.add_argument("--manifest", help="chunk_manifest.json 路径")
    p.add_argument("--progress", default=DEFAULT_PROGRESS)
    p.add_argument("--max-tokens", type=int, help="覆盖的上下文预算")
    p.add_argument("--overwrite", action="store_true", help="覆盖已有进度文件")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("status", help="查看进度")
    p.add_argument("--progress", default=DEFAULT_PROGRESS)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("next", help="取下一待处理 L1")
    p.add_argument("--progress", default=DEFAULT_PROGRESS)
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_next)

    p = sub.add_parser("mark", help="标记某 L1 完成")
    p.add_argument("--l1", required=True)
    p.add_argument("--cases", type=int, required=True)
    p.add_argument("--summary", help="阶段摘要 .stage_summary.md 路径")
    p.add_argument("--progress", default=DEFAULT_PROGRESS)
    p.set_defaults(func=cmd_mark)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
