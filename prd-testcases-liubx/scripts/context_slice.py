#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""context_slice.py —— 按 L1 模块裁剪需求正文（上下文管理按需加载 / 裁剪）。

只输出目标 L1 章节 + 根节点 + 全局约束章节，其他 L1 原文不进入上下文；
超预算时按段落裁剪并留可回溯标记。仅标准库。

用法：
    python scripts/context_slice.py <需求.md> --l1 "会话管理"
    python scripts/context_slice.py <需求.md> --l1 "会话管理" --manifest <dir>/chunk_manifest.json --max-tokens 3000 --out slice.md

退出码：0 成功；1 处理失败；2 用法/输入错误（含未找到 L1）。
"""

import argparse
import json
import os
import re
import sys

CJK_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]')
HEADING_RE = re.compile(r'^(#{1,6})\s+(.*)$')
GLOBAL_KEYS = ("全局约束", "通用规则", "总体要求", "公共约束", "全局规则", "通用约束", "总则")


def estimate_tokens(text):
    cjk = len(CJK_RE.findall(text))
    return cjk + max(0, len(text) - cjk) // 4


def read_source(path, manifest, needle):
    """返回 (lines, source_desc)。有 manifest 时只读匹配 L1 的块。"""
    if manifest:
        with open(manifest, "r", encoding="utf-8") as f:
            mf = json.load(f)
        base = os.path.dirname(os.path.abspath(manifest))
        all_chunks = mf.get("chunks", [])
        # 先按 title_path 匹配；无命中时回退到全部块（块本身已是受控大小）
        hits = [c for c in all_chunks if _needle_in(c.get("title_path", ""), needle)]
        selected = hits or all_chunks
        if not selected:
            raise ValueError("manifest 中无块")
        lines, descs = [], []
        for c in selected:
            p = c.get("file") or os.path.join(base, c["id"] + ".md")
            with open(p, "r", encoding="utf-8") as f:
                lines.extend(f.read().splitlines())
            descs.append(f"{c['id']}({os.path.basename(p)})")
        return lines, "块 " + ", ".join(descs)
    with open(path, "r", encoding="utf-8") as f:
        return f.read().splitlines(), os.path.basename(path)


def _needle_in(hay, needle):
    return needle and needle.lower() in hay.lower()


def find_target(lines, needle):
    heads = []
    for i, ln in enumerate(lines):
        m = HEADING_RE.match(ln)
        if m:
            heads.append((i, len(m.group(1)), m.group(2).strip()))
    cands = [(i, lv, t) for i, lv, t in heads if _needle_in(t, needle)]
    if not cands:
        available = [t for _, lv, t in heads if lv == 2] or [t for _, _, t in heads]
        raise LookupError("未找到 L1：「" + needle + "」；可用章节：" + "、".join(available[:20]))
    cands.sort(key=lambda x: (x[1], x[0]))
    idx, lv, title = cands[0]
    end = len(lines)
    for i, l, t in heads:
        if i > idx and l <= lv:
            end = i
            break
    return idx, end, lv, title, heads


def global_blocks(lines, heads, target_idx):
    """全局约束章节可位于目标 L1 之前或之后，均须保留。"""
    blocks = []
    for idx, lv, title in heads:
        if idx == target_idx or lv > 2:
            continue
        if not any(k in title for k in GLOBAL_KEYS):
            continue
        end = len(lines)
        for i, l, _ in heads:
            if i > idx and l <= lv:
                end = i
                break
        blocks.append((idx + 1, lines[idx:end]))
    return blocks


def split_paragraphs(pairs):
    groups, cur = [], []
    for lineno, text in pairs:
        if not text.strip():
            if cur:
                groups.append(cur)
                cur = []
            continue
        cur.append((lineno, text))
    if cur:
        groups.append(cur)
    return groups


def main():
    ap = argparse.ArgumentParser(description="按 L1 裁剪需求正文")
    ap.add_argument("input", help="需求 .md / .txt 路径")
    ap.add_argument("--l1", required=True, help="目标 L1 章节名（模糊匹配）")
    ap.add_argument("--manifest", help="chunk_manifest.json，存在时从块中读取")
    ap.add_argument("--max-tokens", type=int, default=3000, help="输出 token 上限（默认 3000）")
    ap.add_argument("--out", help="写入文件；缺省输出到 stdout")
    args = ap.parse_args()

    if args.max_tokens <= 0:
        print("--max-tokens 须为正数", file=sys.stderr)
        return 2
    if args.manifest and not os.path.isfile(args.manifest):
        print(f"找不到 manifest：{args.manifest}", file=sys.stderr)
        return 2
    if not args.manifest and not os.path.isfile(args.input):
        print(f"找不到文件：{args.input}", file=sys.stderr)
        return 2

    try:
        lines, src_desc = read_source(args.input, args.manifest, args.l1)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"读取来源失败：{exc}", file=sys.stderr)
        return 2
    if not any(ln.strip() for ln in lines):
        print("来源正文为空", file=sys.stderr)
        return 2

    try:
        idx, end, lv, title, heads = find_target(lines, args.l1)
    except LookupError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    root = next((lines[i] for i, l, _ in heads if l == 1), "")
    globals_ = [[lineno, list(block)] for lineno, block in global_blocks(lines, heads, idx)]
    target_pairs = [(i + 1, lines[i]) for i in range(idx, end)]
    groups = split_paragraphs(target_pairs)
    crop_notes = []
    kept = list(groups)

    def build(kept_groups):
        parts = []
        if root:
            parts.append(root)
        for lineno, block in globals_:
            if block:
                parts.append(f"[全局约束 · 原文 L{lineno}]\n" + "\n".join(block))
        body = "\n".join(text for g in kept_groups for _, text in g)
        parts.append(f"[目标 L1：{title} · 原文 L{idx + 1}–L{end}]\n" + body)
        return "\n\n".join(parts).strip() + "\n"

    out = build(kept)
    # 1) 先裁目标 L1 的段落，允许裁到 0 段
    while estimate_tokens(out) > args.max_tokens and kept:
        removed = kept.pop()
        removed_chars = sum(len(t) for _, t in removed)
        start_line = removed[0][0]
        crop_notes.append(f"[已裁剪 {removed_chars} 字，原文见 {src_desc}:L{start_line}]")
        out = build(kept)
    # 2) 仍超预算时从尾部裁剪全局约束（逐行），同样留痕
    while estimate_tokens(out) > args.max_tokens and any(g[1] for g in globals_):
        g = next(g for g in reversed(globals_) if g[1])
        removed_line = g[1].pop()
        crop_notes.append(f"[已裁剪全局约束 {len(removed_line)} 字，原文见 {src_desc}:L{g[0]}]")
        out = build(kept)
    # 3) 极端情况下根节点本身仍超预算：保留根但显式标记预算未达标
    if estimate_tokens(out) > args.max_tokens:
        crop_notes.append(f"[警告：根节点与标题已超 token 上限 {args.max_tokens}]")

    header = (f"# 需求切片-{title}\n\n"
              f"> 源文件：{src_desc}\n"
              f"> 来源范围：L{idx + 1}–L{end}（层级 {lv}）\n"
              f"> token 上限：{args.max_tokens}；估算：{estimate_tokens(out)}\n"
              f"> 裁剪记录：{'；'.join(crop_notes) if crop_notes else '无'}\n\n---\n\n")
    result = header + out + ("\n" + "\n".join(crop_notes) + "\n" if crop_notes else "")

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(result)
        except OSError as exc:
            print(f"写入失败：{exc}", file=sys.stderr)
            return 1
        print(f"已输出切片：{args.out}（token≈{estimate_tokens(out)}，裁剪 {len(crop_notes)} 段）")
    else:
        print(result, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
