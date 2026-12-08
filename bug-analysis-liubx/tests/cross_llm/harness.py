#!/usr/bin/env python3
"""A3: offline cross-LLM consistency harness.

Compares MULTIPLE already-persisted LLM outputs for the same defect input on
5 dimensions (SEV / PRI / evidence level / root category / gate verdict) and
reports agreement. It NEVER calls any LLM and NEVER opens the network — the
actual multi-LLM generation step is a manual, external, network operation.

Usage:
    python3 tests/cross_llm/harness.py --case <case_dir> [--expect expect.json]
    python3 tests/cross_llm/harness.py --demo      # self-contained demo (no case dir)

`--case <dir>` layout:
    <dir>/input.md            the shared defect input (for reference)
    <dir>/outputs/*.md        one generated report per LLM, file stem = LLM name

Exit codes: 0 = consistency computed (or demo), 1 = case has <2 outputs, 2 = usage error.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
_VSCRIPT = _ROOT / "scripts" / "validate_report.py"
_spec = importlib.util.spec_from_file_location("validate_report", _VSCRIPT)
vr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vr)

_a_spec = importlib.util.spec_from_file_location("cross_llm_assertions", _HERE / "assertions.py")
assertions = importlib.util.module_from_spec(_a_spec)
_a_spec.loader.exec_module(assertions)

DIMENSIONS = ["sev", "pri", "evidence_level", "root_category", "gate_verdict"]


def _demo_reports():
    """Two synthetic reports differing only on SEV, to show a detected split."""
    base = ("## 输入摘要与追踪信息\n- traceId: trace-x\n## 问题现象\n- 事实\n"
            "## 复现步骤\n1. A\n## 根因定位\nE1 编码逻辑，traceId trace-x 的堆栈\n"
            "## 影响范围评估\n必测/建议测/抽测\n## 严重级别与优先级\n{sp}\n"
            "## 修复建议\n方向\n## 回归验证方案\n必测项\n"
            "## 问题沉淀\n用例 TC-X-0001，存放用例管理系统，责任人 测试-甲\n## 质量门禁\n机器自检 20/20 通过\n")
    return {
        "llm_A": base.format(sp="SEV: SEV1 / PRI: P0"),
        "llm_B": base.format(sp="SEV: SEV2 / PRI: P0"),
    }


def compare(outputs, expect=None):
    """outputs: {llm_name: report_text}. Returns consistency dict."""
    fields = {name: assertions.extract_fields(text, vr.validate)
              for name, text in outputs.items()}
    per_dim = {}
    for dim in DIMENSIONS:
        values = {name: f[dim] for name, f in fields.items()}
        distinct = {v for v in values.values()}
        per_dim[dim] = {
            "values": values,
            "agreed": len(distinct) == 1,
            "distinct_count": len(distinct),
        }
    agreed_count = sum(1 for d in per_dim.values() if d["agreed"])
    result = {
        "llm_count": len(outputs),
        "dimensions": per_dim,
        "agreement": f"{agreed_count}/{len(DIMENSIONS)}",
        "consistent": agreed_count == len(DIMENSIONS),
    }
    if expect:
        mismatches = []
        for name, f in fields.items():
            for dim, want in expect.items():
                if dim in f and f[dim] != want:
                    mismatches.append(f"{name}.{dim}: got {f[dim]}, want {want}")
        result["expect_mismatches"] = mismatches
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description="offline cross-LLM consistency harness")
    p.add_argument("--case", help="case directory containing outputs/*.md")
    p.add_argument("--expect", help="expect.json with expected field values")
    p.add_argument("--demo", action="store_true", help="run self-contained demo")
    args = p.parse_args(argv)

    if args.demo:
        print("NOTE: demo uses synthetic outputs; no real LLM was called (未实测).",
              file=sys.stderr)
        print(json.dumps(compare(_demo_reports()), ensure_ascii=False, indent=2))
        return 0
    if not args.case:
        print("ERROR: provide --case <dir> or --demo", file=sys.stderr)
        return 2

    case = Path(args.case)
    out_dir = case / "outputs"
    files = sorted(out_dir.glob("*.md")) if out_dir.is_dir() else []
    if len(files) < 2:
        print(f"ERROR: need >=2 outputs/*.md in {out_dir}, found {len(files)}. "
              "Generate real multi-LLM outputs externally (network step, not automated here).",
              file=sys.stderr)
        return 1
    outputs = {f.stem: f.read_text(encoding="utf-8") for f in files}

    expect = None
    if args.expect:
        expect = json.loads(Path(args.expect).read_text(encoding="utf-8"))
    elif (case / "expect.json").is_file():
        expect = json.loads((case / "expect.json").read_text(encoding="utf-8"))

    print(json.dumps(compare(outputs, expect), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
