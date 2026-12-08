#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chunk_requirement.py —— 需求文档分块器（分层生成 A1/A2）。

按量化阈值判定是否需要分块，并按标题章节边界切成受控大小的块，
落盘块文件与 chunk_manifest.json。仅标准库。

用法：
    python scripts/chunk_requirement.py <需求.md|需求.txt> --out-dir <目录>
    python scripts/chunk_requirement.py <需求.md> --out-dir <目录> --max-tokens 4000 --overlap-chars 200
    python scripts/chunk_requirement.py <需求.md> --out-dir <目录> --force   # 强制分块

退出码：0 成功；1 处理失败；2 用法/输入错误。
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

CJK_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]')
HEADING_RE = re.compile(r'^(#{1,6})\s+(.*)$')
NUMBERED_RE = re.compile(r'^\s*(?:第[一二三四五六七八九十百零〇\d]+[章节部分篇]|\d+[\.、）)]\s*[\d\.]*)\s*\S')
DEFAULT_MAX_TOKENS = 4000
DEFAULT_THRESHOLD = 12000
DEFAULT_OVERLAP = 200


def estimate_tokens(text):
    """经验估算：CJK 字符 1 字 ≈ 1 token，其余按 4 字符 ≈ 1 token。"""
    cjk = len(CJK_RE.findall(text))
    other = max(0, len(text) - cjk)
    return cjk + other // 4


def _piece(text, title, start, end, path, tokens=None):
    return {
        "title": title,
        "text": text.rstrip() + "\n",
        "start": start,
        "end": end,
        "path": path,
        "tokens": tokens if tokens is not None else estimate_tokens(text),
    }


def split_oversized(text, title, start, path, max_tokens):
    """把超长章节按段落切分；单段仍超限时按字符硬切。"""
    paragraphs = re.split(r'\n\s*\n', text)
    pieces = []
    buf = []
    buf_start = start
    line_cursor = start
    for para in paragraphs:
        para_tokens = estimate_tokens(para)
        if para_tokens > max_tokens:
            if buf:
                joined = "\n\n".join(buf)
                pieces.append(_piece(joined, title, buf_start, line_cursor - 1, path))
                buf = []
            # CJK 场景下 1 字 ≈ 1 token，按字符硬切即可满足 token 上限
            step = max(1, max_tokens)
            for i in range(0, len(para), step):
                chunk = para[i:i + step]
                pieces.append(_piece(chunk, title, line_cursor, line_cursor, path))
                line_cursor += chunk.count("\n") + 1
            continue
        if buf and estimate_tokens("\n\n".join(buf + [para])) > max_tokens:
            joined = "\n\n".join(buf)
            pieces.append(_piece(joined, title, buf_start, line_cursor - 1, path))
            buf = []
            buf_start = line_cursor
        if not buf:
            buf_start = line_cursor
        buf.append(para)
        line_cursor += para.count("\n") + 1
    if buf:
        pieces.append(_piece("\n\n".join(buf), title, buf_start, line_cursor, path))
    return pieces


def parse_sections(text, is_md):
    """返回 (preamble_lines, sections)；sections 为可切分的章节列表。"""
    lines = text.splitlines()
    if not is_md:
        # 纯文本：优先识别编号标题，否则整篇作为一个章节
        starts = [i for i, ln in enumerate(lines) if NUMBERED_RE.match(ln)]
        if len(starts) < 2:
            return lines[:0], [_piece("\n".join(lines), "正文", 1, len(lines), "正文")]
        sections = []
        head = lines[:starts[0]]
        for idx, s in enumerate(starts):
            e = starts[idx + 1] if idx + 1 < len(starts) else len(lines)
            body = "\n".join(lines[s:e])
            sections.append(_piece(body, lines[s].strip()[:60], s + 1, e, "正文"))
        return head, sections

    headings = [(i, len(m.group(1)), m.group(2).strip())
                for i, ln in enumerate(lines) if (m := HEADING_RE.match(ln))]
    levels = [lv for _, lv, _ in headings]
    target = 2 if 2 in levels else (3 if 3 in levels else 1)
    preamble, sections = [], []
    parents = {}
    cur = None
    for i, ln in enumerate(lines):
        m = HEADING_RE.match(ln)
        if m and len(m.group(1)) <= target and len(m.group(1)) > 1:
            if cur is not None:
                sections.append(_piece("\n".join(cur["lines"]), cur["title"],
                                       cur["start"], i, cur["path"]))
            lv = len(m.group(1))
            title = m.group(2).strip()
            parent_titles = [parents[k] for k in sorted(parents) if k < lv]
            parents[lv] = title
            for k in list(parents):
                if k > lv:
                    del parents[k]
            cur = {"title": title, "path": " > ".join(parent_titles),
                   "start": i + 1, "lines": [ln]}
        elif cur is not None:
            cur["lines"].append(ln)
        else:
            preamble.append(ln)
    if cur is not None:
        sections.append(_piece("\n".join(cur["lines"]), cur["title"],
                               cur["start"], len(lines), cur["path"]))
    if not sections:
        sections = [_piece("\n".join(lines), "正文", 1, len(lines), "正文")]
    return preamble, sections


def build_chunks(preamble, sections, max_tokens, overlap_chars):
    # 为下一块的重叠前缀预留预算，保证「正文 + 重叠」不超过 max_tokens
    effective = max(1, max_tokens - overlap_chars)
    chunks = []
    buf, buf_real, buf_meta = [], [], []
    cur_tokens = 0
    last_tail = ""
    last_path = ""

    def flush():
        nonlocal buf, buf_real, buf_meta, cur_tokens, last_tail, last_path
        if not buf:
            return
        prefix = []
        if last_path:
            prefix.append(f"[重叠上下文] 父章节路径：{last_path}")
        if last_tail:
            prefix.append(last_tail)
        # 只从本块「真实内容」取尾部，避免重叠前缀在块间滚雪球
        content_only = "\n\n".join(buf_real) if buf_real else "\n\n".join(buf)
        body = "\n".join(prefix + ["---"] if prefix else []) + "\n" + content_only
        tokens = estimate_tokens(body)
        path = (buf_meta[0] if len(buf_meta) == 1
                else f"{buf_meta[0]} 等{len(buf_meta)}节") if buf_meta else ""
        chunks.append({
            "id": f"CHK-{len(chunks) + 1:03d}",
            "title_path": path or "正文",
            "content": body.rstrip() + "\n",
            "tokens": tokens,
            "chars": len(body),
            "line_start": buf_meta[0] if buf_meta else 0,
            "source_sections": buf_meta,
            "overlap_from": last_path or None,
        })
        last_tail = content_only[-overlap_chars:] if overlap_chars else ""
        last_path = path
        # 重叠内容进入下一块的预算，避免块大小超出 max_tokens
        if prefix:
            buf = ["\n".join(prefix)]
            buf_real = []
            buf_meta = []
            cur_tokens = estimate_tokens("\n".join(prefix)) + 1
        else:
            buf, buf_real, buf_meta, cur_tokens = [], [], [], 0

    preamble_text = "\n".join(preamble).strip()
    if preamble_text:
        p = _piece(preamble_text, "前言", 1, len(preamble), "根节点")
        buf.append(p["text"].rstrip())
        buf_real.append(p["text"].rstrip())
        buf_meta.append(p["title"])
        cur_tokens += p["tokens"]
        last_path = "根节点"

    for sec in sections:
        pieces = (split_oversized(sec["text"], sec["title"], sec["start"], sec["path"], effective)
                  if sec["tokens"] > effective else [sec])
        for piece in pieces:
            if buf and cur_tokens + piece["tokens"] > effective:
                flush()
            label = piece["title"] + (f"（{piece['path']}）" if piece["path"] else "")
            buf.append(piece["text"].rstrip())
            buf_real.append(piece["text"].rstrip())
            buf_meta.append(label)
            cur_tokens += piece["tokens"]
    flush()
    return chunks


def main():
    ap = argparse.ArgumentParser(description="需求文档分块器（分层生成）")
    ap.add_argument("input", help="需求 .md / .txt 文件路径")
    ap.add_argument("--out-dir", required=True, help="块文件与 manifest 输出目录")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS,
                    help=f"单块 token 上限（默认 {DEFAULT_MAX_TOKENS}）")
    ap.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD,
                    help=f"分块触发阈值（默认 {DEFAULT_THRESHOLD}）")
    ap.add_argument("--overlap-chars", type=int, default=DEFAULT_OVERLAP,
                    help=f"块间重叠字符数（默认 {DEFAULT_OVERLAP}）")
    ap.add_argument("--force", action="store_true", help="低于阈值也强制分块")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        print(f"找不到文件：{args.input}", file=sys.stderr)
        return 2
    if args.max_tokens <= 0 or args.threshold <= 0 or args.overlap_chars < 0:
        print("--max-tokens / --threshold 须为正数，--overlap-chars 须 ≥ 0", file=sys.stderr)
        return 2
    try:
        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        print("文件非 UTF-8 编码，请先转换（见 SKILL.md 输入质量约束）", file=sys.stderr)
        return 2
    if not text.strip():
        print("文件正文为空，请补充内容", file=sys.stderr)
        return 2

    is_md = args.input.lower().endswith(".md")
    preamble, sections = parse_sections(text, is_md)
    total_tokens = estimate_tokens(text)
    triggered = args.force or total_tokens > args.threshold
    chunks = build_chunks(preamble, sections, args.max_tokens, args.overlap_chars)

    try:
        os.makedirs(args.out_dir, exist_ok=True)
        for ch in chunks:
            path = os.path.join(args.out_dir, ch["id"] + ".md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(ch["content"])
            ch["file"] = path
        manifest = {
            "version": 1,
            "source": os.path.abspath(args.input),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "params": {"max_tokens": args.max_tokens, "threshold": args.threshold,
                       "overlap_chars": args.overlap_chars, "force": args.force},
            "metrics": {
                "total_tokens": total_tokens,
                "total_chars": len(text),
                "cjk_chars": len(CJK_RE.findall(text)),
                "section_count": len(sections),
                "manual_triggers": ["可测条目数 > 60", "PDF 页数 > 20（脚本无法测量，需人工判定）"],
            },
            "chunking_triggered": triggered,
            "chunk_count": len(chunks),
            "chunks": [{k: v for k, v in ch.items() if k != "content"} for ch in chunks],
        }
        manifest_path = os.path.join(args.out_dir, "chunk_manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
    except OSError as exc:
        print(f"写入产物失败：{exc}", file=sys.stderr)
        return 1

    print(f"源文件估算 token：{total_tokens}；分块触发：{'是' if triggered else '否'}")
    print(f"生成块数：{len(chunks)}；清单：{manifest_path}")
    for ch in chunks:
        print(f"  {ch['id']}  {ch['title_path'][:50]}  tokens={ch['tokens']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
