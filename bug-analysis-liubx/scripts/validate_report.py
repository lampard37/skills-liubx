#!/usr/bin/env python3
"""Validate a bug-analysis report against the enterprise quality gate.

Usage:
    python3 validate_report.py <report.md>
    python3 validate_report.py <report.md> --json
    python3 validate_report.py <report.md> --write-back

Runtime: Python >= 3.8, standard library only (no third-party deps).
Reports must be UTF-8 encoded.

Exit codes:
    0 = pass (no blocking failures)
    1 = blocking failure(s) — do NOT deliver
    2 = file/usage error (missing / unreadable / not UTF-8)
"""
import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED_SECTIONS = [
    "输入摘要与追踪信息",
    "问题现象",
    "复现步骤",
    "根因定位",
    "影响范围评估",
    "严重级别与优先级",
    "修复建议",
    "回归验证方案",
    "问题沉淀",
    "质量门禁",
]

# P1-1 single source of truth: speculative words forbidden in the fact section.
# Aligned with SKILL.md:79 and analysis-workflow.md:17 (includes "疑似").
SPECULATIVE_WORDS = ["可能", "应该是", "大概", "估计", "貌似", "感觉", "疑似", "似乎", "也许", "或许"]
# Negated forms are legitimate facts, not speculation (avoids false positives).
SPECULATIVE_WHITELIST = ["不可能", "不排除可能", "不太可能", "无可能"]

FACT_SECTION = "问题现象"
ROOT_SECTION = "根因定位"
REGRESSION_TIERS = ["必测", "建议测", "抽测"]
# P0-3: accept semantic equivalents, not just the literal "SEV: SEV1" spelling.
# Matches: "SEV: SEV1", "SEV1", "SEV: 1", "严重级别为 SEV1".
SEV_PATTERN = re.compile(
    r"(?:SEV\s*[:：]?\s*(?:SEV\s*)?[0-3]|严重级别[^。\n]{0,12}SEV\s*[0-3])",
    re.IGNORECASE,
)
# Matches: "PRI: P0", "PRI0", "P0", "P: 1", "优先级为 P0".
# (?<![A-Za-z]) prevents matching the P in words like "HTTP1".
PRI_PATTERN = re.compile(
    r"(?:PRI\s*[:：]?\s*(?:P\s*)?[0-3]|优先级[^。\n]{0,12}P\s*[0-3]|"
    r"(?<![A-Za-z])P\s*[:：]?\s*[0-3])",
    re.IGNORECASE,
)
E1_PATTERN = re.compile(r"E1", re.IGNORECASE)

# P0-2: E1 evidence must co-occur with a traceable anchor within a short window.
# A bare "E1" token (e.g. "证据 E1（经验判断，无 traceId）") must NOT pass.
E1_EVIDENCE_ANCHOR = re.compile(
    r"trace-?id|trace[=:：]?\s*\w|堆栈|stack|NPE|Exception|日志行|ERROR|"
    r"数据查询|SQL|接口响应|原始响应|复现实验|可稳定复现|代码行",
    re.IGNORECASE,
)
# Negations must be stripped before anchor search, otherwise "无 traceId"
# would falsely satisfy the "traceId" anchor.
NEGATIVE_EVIDENCE = re.compile(
    r"无\s*trace\s*-?\s*id|没有\s*trace\s*-?\s*id|无\s*堆栈|没有\s*堆栈|"
    r"无\s*日志|无\s*查询|无\s*实验|经验判断|经验推断|仅凭经验|推测|猜测|疑似",
    re.IGNORECASE,
)
UNCONFIRMED_MARK = "根因未确认"

# P0-1: PII / desensitization gate. Only FULL, unmasked identifiers are flagged.
# Masked tails (e.g. "尾号 8821"), traceIds and error codes are not matched because
# they are either too short or contain non-digit separators.
PII_PATTERNS = {
    "手机号": re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])"),
    "身份证": re.compile(r"(?<![0-9])[0-9]{17}[0-9Xx](?![0-9])"),
    "银行卡/账号": re.compile(r"(?<![0-9])[0-9]{16,19}(?![0-9])"),
    "邮箱": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}"),
}


def _mask_pii(value):
    """Mask a matched value for safe detail output (never echo raw PII)."""
    v = str(value)
    if len(v) <= 4:
        return "*" * len(v)
    if len(v) <= 7:
        return v[:2] + "*" * (len(v) - 4) + v[-2:]
    return v[:3] + "*" * (len(v) - 7) + v[-4:]


def _has_structured_e1(root):
    """P0-2: True only if an E1 token has a real traceable anchor nearby.
    Negations (e.g. '无 traceId', '经验判断') are stripped first so that a
    bare '证据 E1（经验判断，无 traceId）' does NOT pass."""
    for m in E1_PATTERN.finditer(root):
        window = root[m.end(): m.end() + 80]
        cleaned = NEGATIVE_EVIDENCE.sub("", window)
        if E1_EVIDENCE_ANCHOR.search(cleaned):
            return True
    return False


# P2-1: placeholder vocabulary for section non-empty checks.
PLACEHOLDER_WORDS = {
    "无", "待补充", "待填写", "待定", "略", "暂无", "tbd", "n", "a", "na",
    "无待补充",  # "无 / 待补充" and "无/待补充" normalize to this
}
_PLACEHOLDER_RE = re.compile(r"[\s\-*>#`（）()\[\]：:、.,，。/]+")


def _is_placeholder_body(body):
    """P2-1: True if a section body carries no substantive content."""
    if body is None:
        return True
    for line in body.splitlines():
        # normalize: strip list markers/punctuation/whitespace, lowercase
        normalized = _PLACEHOLDER_RE.sub("", line).lower()
        if not normalized:
            continue
        if normalized in PLACEHOLDER_WORDS:
            continue
        # a real line has at least a few substantive chars
        if len(normalized) >= 2:
            return False
    return True


def _normalize_heading(name):
    """P2-3: normalize a heading for robust matching.
    Strips leading numeric prefixes and parenthetical suffixes, e.g.
    '1. 问题现象（事实锁定）' -> '问题现象'."""
    s = re.sub(r"^\s*\d+[\.、)]\s*", "", name)
    s = re.sub(r"[（(][^）)]*[）)]", "", s)
    s = re.sub(r"\s+", "", s)
    return s.strip()


def _strip_outer_fence(lines):
    """P2-3: if the whole document body is wrapped in one ``` fence (common for
    templates copied as a code block), drop that outer pair so headings parse.
    Only strips when the fence encloses >=2 level-2 headings."""
    fence_idx = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("```")]
    if len(fence_idx) == 2:
        first, last = fence_idx
        inner = lines[first + 1:last]
        h2_count = sum(1 for ln in inner if re.match(r"^##\s+", ln))
        if h2_count >= 2:
            return lines[:first] + inner + lines[last + 1:]
    return lines


def extract_sections(text):
    """Return dict of level-2 heading -> body text.
    P2-3: ignores '##' inside fenced code blocks so they neither create fake
    sections nor truncate the preceding section's body. Wrapped templates are
    handled by stripping the single outer fence first."""
    lines = _strip_outer_fence(text.splitlines())
    sections = {}
    current = None
    buf = []
    in_code = False
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code = not in_code
            if current is not None:
                buf.append(line)
            continue
        if not in_code:
            m = re.match(r"^##\s+(.+?)\s*$", line)
            if m:
                if current is not None:
                    sections[current] = "\n".join(buf)
                current = m.group(1).strip()
                buf = []
                continue
        if current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf)
    return sections


def find_section(sections, keyword):
    """P2-3: prefer normalized exact match, then fall back to substring.
    Prevents a similar non-standard heading (e.g. '问题现象补充说明') from
    being chosen over the real '1. 问题现象（事实锁定）'."""
    target = _normalize_heading(keyword)
    for name, body in sections.items():
        if _normalize_heading(name) == target:
            return name, body
    for name, body in sections.items():
        if keyword in name:
            return name, body
    return None, None


def validate(text):
    results = []
    sections = extract_sections(text)

    # 1. Required sections present (P2-1: reject placeholder-only bodies).
    for Sec in REQUIRED_SECTIONS:
        _, body = find_section(sections, Sec)
        ok = not _is_placeholder_body(body)
        results.append({
            "check": f"章节存在且非空：{Sec}",
            "status": "PASS" if ok else "FAIL",
            "detail": "" if ok else "章节缺失或仅有占位内容（无/待补充/TBD 等）",
        })

    # 2. No speculative words in fact-locking section.
    fact_name, fact_body = find_section(sections, FACT_SECTION)
    if fact_body is None:
        results.append({"check": "现象区无推测性词汇", "status": "SKIP", "detail": "未找到现象章节"})
    else:
        cleaned_fact = fact_body
        for w in SPECULATIVE_WHITELIST:
            cleaned_fact = cleaned_fact.replace(w, "")
        hits = [w for w in SPECULATIVE_WORDS if w in cleaned_fact]
        results.append({
            "check": "现象区无推测性词汇",
            "status": "PASS" if not hits else "FAIL",
            "detail": "" if not hits else f"发现推测词：{', '.join(hits)}",
        })

    # 3. Repro steps have numbered steps (P2-4: reject quantity lines like "37 条消息").
    _, repro = find_section(sections, "复现步骤")
    numbered = False
    if repro:
        step_lines = re.findall(
            r"^\s*(?:\d+[\.、\)）]\s*|\(\d+\)|第\d+步|步骤\s*\d+)",
            repro, re.MULTILINE,
        )
        numbered = len(step_lines) >= 1
    results.append({
        "check": "复现步骤含编号操作",
        "status": "PASS" if numbered else "FAIL",
        "detail": "" if numbered else "未发现 1. / 1） / (1) / 步骤1 形式的编号步骤",
    })

    # 4. Root cause evidence (P0-2): E1 must co-occur with a traceable anchor.
    _, root = find_section(sections, ROOT_SECTION)
    if root is None:
        results.append({"check": "根因结论证据支撑", "status": "SKIP", "detail": "未找到根因章节"})
    else:
        confirmed = UNCONFIRMED_MARK in root
        has_e1 = E1_PATTERN.search(root) is not None
        structured = _has_structured_e1(root)
        # A bare E1 token without a traceable anchor is a false-evidence bypass.
        e1_claim_without_anchor = has_e1 and not structured
        ok = confirmed or (has_e1 and structured)
        if ok:
            detail = ""
        elif e1_claim_without_anchor:
            detail = "出现 E1 但未关联可追踪证据（traceId/堆栈/日志/查询/复现），疑似伪证据"
        else:
            detail = "根因章节既未挂 E1 证据，也未标注根因未确认"
        results.append({
            "check": "根因结论证据支撑（E1+可追踪锚点 或 标注未确认）",
            "status": "PASS" if ok else "FAIL",
            "detail": detail,
        })

    # 5. SEV and PRI independently stated (P0-3: scoped to their own section).
    full = text
    _, sevpri_body = find_section(sections, "严重级别与优先级")
    sev_scope = sevpri_body if sevpri_body is not None else ""
    sev_ok = bool(SEV_PATTERN.search(sev_scope))
    pri_ok = bool(PRI_PATTERN.search(sev_scope))
    results.append({
        "check": "SEV 级别已给出",
        "status": "PASS" if sev_ok else "FAIL",
        "detail": "" if sev_ok else "严重级别章节内未找到 SEV0-SEV3 判定",
    })
    results.append({
        "check": "PRI 优先级已给出",
        "status": "PASS" if pri_ok else "FAIL",
        "detail": "" if pri_ok else "严重级别章节内未找到 P0-P3 判定",
    })

    # 6. Regression tiers scoped to the regression-related sections (P1-5).
    # Regression scope is defined in ch.4 (影响范围评估) and validated in ch.7
    # (回归验证方案); check the union of both, not the whole document.
    _, impact_body = find_section(sections, "影响范围评估")
    _, regplan_body = find_section(sections, "回归验证方案")
    reg_scope = (impact_body or "") + "\n" + (regplan_body or "")
    missing_tiers = [t for t in REGRESSION_TIERS if t not in reg_scope]
    results.append({
        "check": "回归范围三级分层齐全",
        "status": "PASS" if not missing_tiers else "FAIL",
        "detail": "" if not missing_tiers else f"回归相关章节内缺失层级：{', '.join(missing_tiers)}",
    })

    # 7. Deposition asset produced (P1-3): require ID + location + owner, not just a keyword.
    _, dep = find_section(sections, "问题沉淀")
    dep_text = dep or ""
    kw_ok = any(k in dep_text for k in ["用例", "检查项", "知识库", "监控", "缺陷库", "流程改进"])
    id_ok = bool(re.search(r"\b(?:TC|CHK|BUG)-[A-Za-z0-9]+-\d+", dep_text))
    location_ok = any(k in dep_text for k in ["存放", "用例管理", "知识库", "监控平台", "检查项库", "历史缺陷库"])
    owner_ok = bool(re.search(r"责任人\s*[：:]?\s*\S", dep_text))
    dep_ok = kw_ok and id_ok and location_ok and owner_ok
    dep_missing = [n for n, ok in [("编号/ID", id_ok), ("存放位置", location_ok), ("责任人", owner_ok)] if not ok]
    results.append({
        "check": "沉淀资产结构化（编号+存放位置+责任人）",
        "status": "PASS" if dep_ok else "FAIL",
        "detail": "" if dep_ok else ("未发现沉淀资产" if not kw_ok else "沉淀资产缺：" + "/".join(dep_missing)),
    })

    # 8. Placeholder TODO left behind.
    todo_hits = re.findall(r"\[TODO|TODO:|XXX|待填写", full)
    results.append({
        "check": "无遗留 TODO 占位",
        "status": "PASS" if not todo_hits else "FAIL",
        "detail": "" if not todo_hits else f"发现 {len(todo_hits)} 处占位符",
    })

    # 9. Vague regression wording (P1-5): scoped to regression sections.
    vague = [w for w in ["相关功能", "全面回归"] if w in reg_scope]
    results.append({
        "check": "无模糊回归表述",
        "status": "PASS" if not vague else "FAIL",
        "detail": "" if not vague else f"回归相关章节发现模糊表述：{', '.join(vague)}",
    })

    # 10. PII / desensitization (P0-1). Flags full, unmasked identifiers only.
    pii_hits = []
    seen = set()
    for label, pattern in PII_PATTERNS.items():
        for m in pattern.finditer(full):
            raw = m.group(0)
            key = (label, raw)
            if key in seen:
                continue
            seen.add(key)
            pii_hits.append(f"{label}[{_mask_pii(raw)}]")
    results.append({
        "check": "敏感信息已脱敏（无明文手机号/身份证/银行卡/邮箱）",
        "status": "PASS" if not pii_hits else "FAIL",
        "detail": "" if not pii_hits else f"发现 {len(pii_hits)} 处疑似明文敏感信息：" + ", ".join(pii_hits),
    })

    return results


GATE_VERSION = "1.1.0"

# P2-6: FAIL hints point to the reference chapter that defines the rule.
FAIL_HINT_MAP = [
    ("推测性词汇", "SKILL.md 铁律1 / analysis-workflow.md Step1（现象区只写可观测事实）"),
    ("根因结论证据支撑", "root-cause-taxonomy.md 第一节 / analysis-workflow.md Step3（E1 需挂 traceId/堆栈/日志）"),
    ("SEV 级别", "severity-priority-matrix.md 第一节（SEV0-3 判定标准）"),
    ("PRI 优先级", "severity-priority-matrix.md 第二节（P0-3 判定因子）"),
    ("回归范围三级", "impact-assessment.md 第三节（必测/建议测/抽测分层）"),
    ("沉淀资产结构化", "problem-deposition.md（资产类型与编号规则）"),
    ("TODO 占位", "analysis-workflow.md Step9（交付前清除占位符）"),
    ("模糊回归表述", "impact-assessment.md 第三节（禁止'相关功能/全面回归'）"),
    ("敏感信息已脱敏", "input-contract.md 第五节 / SKILL.md 铁律8（脱敏规则与红线）"),
    ("章节存在且非空", "bug-analysis-report-template.md（10 章骨架，无内容写'无 / 待补充'）"),
    ("复现步骤含编号", "repro-and-fix.md 第一节（AAA 结构与编号步骤）"),
]


def _annotate_hints(results):
    """P2-6: attach a repair hint to each FAIL result."""
    for r in results:
        if r["status"] != "FAIL":
            continue
        for key, hint in FAIL_HINT_MAP:
            if key in r["check"]:
                r["hint"] = hint
                break
    return results


def _write_back(path, text, results, passed, failures, skipped):
    """P1-5: append a machine gate execution record into the 质量门禁 section.
    Idempotent: replaces any prior auto-generated block between markers."""
    start_marker = "<!-- GATE-RECORD:START -->"
    end_marker = "<!-- GATE-RECORD:END -->"
    from datetime import datetime
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [start_marker,
             f"- 机器自检执行时间：{stamp}",
             f"- 门禁脚本版本：{GATE_VERSION}",
             f"- 结果：{passed}/{len(results)} 通过，{len(failures)} 失败，{skipped} 跳过",
             "- 明细："]
    for r in results:
        mark = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}[r["status"]]
        line = f"  - {mark} {r['check']}"
        if r["detail"]:
            line += f" -> {r['detail']}"
        lines.append(line)
    lines.append(end_marker)
    block = "\n".join(lines)

    # Remove any prior auto-generated block (idempotent).
    if start_marker in text and end_marker in text:
        pre = text.split(start_marker)[0]
        post = text.split(end_marker)[1]
        new_text = pre + block + post
    else:
        new_text = text.rstrip() + "\n\n" + block + "\n"
    path.write_text(new_text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Validate a bug-analysis report.")
    parser.add_argument("report", help="Path to the report markdown file")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--write-back", action="store_true",
                        help="P1-5: write gate execution record into the report's 质量门禁 section")
    args = parser.parse_args()

    path = Path(args.report)
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 2
    # P2-2: catch read/encoding errors -> exit 2 (file/usage error), no traceback.
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        print(f"ERROR: file is not valid UTF-8, please save as UTF-8: {path}", file=sys.stderr)
        return 2
    except (OSError, PermissionError) as e:
        print(f"ERROR: cannot read file: {e}", file=sys.stderr)
        return 2

    results = _annotate_hints(validate(text))
    failures = [r for r in results if r["status"] == "FAIL"]
    skipped = len([r for r in results if r["status"] == "SKIP"])
    passed = len(results) - len(failures) - skipped

    if args.json:
        print(json.dumps({
            "total": len(results),
            "passed": passed,
            "failed": len(failures),
            "skipped": skipped,
            "results": results,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"Bug Analysis Report Quality Gate — {path.name}")
        print("=" * 60)
        for r in results:
            mark = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}[r["status"]]
            line = f"{mark} {r['check']}"
            if r["detail"]:
                line += f"  -> {r['detail']}"
            if r.get("hint"):
                line += f"\n      修复指引: {r['hint']}"
            print(line)
        print("=" * 60)
        print(f"Result: {passed}/{len(results)} passed, {len(failures)} failed, {skipped} skipped")

    if args.write_back:
        _write_back(path, text, results, passed, failures, skipped)
        print(f"Gate record written back to: {path}")

    # exit != 0 blocks delivery (P1-5): 1 = gate failures, 2 = file error.
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
