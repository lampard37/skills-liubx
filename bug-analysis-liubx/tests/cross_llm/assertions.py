#!/usr/bin/env python3
"""A3: field extractors for cross-LLM consistency comparison (offline).

Each function extracts one comparable field from a generated bug-analysis
report so outputs from different LLMs can be diffed on the same dimensions.
Pure stdlib, no network, no LLM calls — operates on already-persisted text.
"""
import re

SEV_RE = re.compile(r"\bSEV[:\s]*([0-3])\b", re.IGNORECASE)
PRI_RE = re.compile(r"(?:\bPRI[:\s]*|\bP[:：]?\s*)([0-3])\b", re.IGNORECASE)
E_RE = re.compile(r"\b(E[123])\b")
ROOT_KW = ["编码逻辑", "配置环境", "性能资源", "性能/资源", "依赖第三方", "依赖/第三方",
           "流程设计", "数据问题", "并发时序", "安全权限", "架构设计"]


def _section(text, name):
    """Return the body of a '## name' section (naive, consistent with gate)."""
    m = re.search(r"^##\s+" + re.escape(name) + r"[^\n]*\n(.*?)(?=^##\s|\Z)",
                  text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def extract_sev(text):
    body = _section(text, "严重级别与优先级")
    m = SEV_RE.search(body or text)
    return "SEV" + m.group(1) if m else None


def extract_pri(text):
    body = _section(text, "严重级别与优先级")
    m = PRI_RE.search(body or text)
    return "P" + m.group(1) if m else None


def extract_evidence_level(text):
    """Highest evidence level claimed in the 根因定位 section (E1>E2>E3)."""
    body = _section(text, "根因定位") or text
    levels = set(E_RE.findall(body))
    for lv in ("E1", "E2", "E3"):
        if lv in levels:
            return lv
    return None


def extract_root_category(text):
    """First controlled root-cause keyword found in 根因定位, else None."""
    body = _section(text, "根因定位") or text
    for kw in ROOT_KW:
        if kw in body:
            return kw
    return None


def gate_verdict(text, validate_fn):
    """Run the real gate's validate(); return PASS/FAIL based on FAIL count."""
    results = validate_fn(text)
    return "FAIL" if any(r["status"] == "FAIL" for r in results) else "PASS"


FIELDS = {
    "sev": extract_sev,
    "pri": extract_pri,
    "evidence_level": extract_evidence_level,
    "root_category": extract_root_category,
}


def extract_fields(text, validate_fn):
    out = {name: fn(text) for name, fn in FIELDS.items()}
    out["gate_verdict"] = gate_verdict(text, validate_fn)
    return out
