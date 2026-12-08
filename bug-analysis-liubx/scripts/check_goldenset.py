#!/usr/bin/env python3
"""B3: goldenset checker — evaluates ANALYSIS CORRECTNESS, not just structure.

For each case under tests/goldenset/cases/<case>/:
  - input.md         : the defect input (reference only)
  - golden-report.md : the expected-good analysis report
  - expect.json      : expected field values {sev, pri, evidence_level, root_category, gate_result}

The checker:
  1. runs the REAL gate (validate_report.validate) on golden-report.md -> must have no FAIL
  2. extracts comparable fields via the A3 assertion extractors -> must equal expect.json
Thus it guards both "report passes structure gate" and "analysis reaches the expected
conclusion", forming the "结构门禁 + 正确性评测" dual track.

Runtime: Python >= 3.8, stdlib only, offline.
Usage: python3 scripts/check_goldenset.py [--cases-dir <dir>]
Exit codes: 0 = all cases pass, 1 = one or more cases fail, 2 = usage/error.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "goldenset" / "cases"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_case(case_dir, vr, assertions):
    report_path = case_dir / "golden-report.md"
    expect_path = case_dir / "expect.json"
    issues = []
    if not report_path.is_file():
        return [f"missing golden-report.md"]
    if not expect_path.is_file():
        return [f"missing expect.json"]
    text = report_path.read_text(encoding="utf-8")
    expect = json.loads(expect_path.read_text(encoding="utf-8"))

    # 1. Structure gate must be clean.
    results = vr.validate(text)
    fails = [r["check"] for r in results if r["status"] == "FAIL"]
    if fails:
        issues.append("golden report fails gate: " + "; ".join(fails))

    # 2. Field-level correctness.
    fields = assertions.extract_fields(text, vr.validate)
    for key, want in expect.items():
        if key not in fields:
            issues.append(f"unknown expect key: {key}")
            continue
        if fields[key] != want:
            issues.append(f"{key}: got {fields[key]!r}, expected {want!r}")
    return issues


def main(argv=None):
    p = argparse.ArgumentParser(description="goldenset analysis-correctness checker")
    p.add_argument("--cases-dir", default=str(CASES), help="cases directory")
    args = p.parse_args(argv)

    vr = _load("validate_report", ROOT / "scripts" / "validate_report.py")
    assertions = _load("gse_assertions", ROOT / "tests" / "cross_llm" / "assertions.py")

    cases_dir = Path(args.cases_dir)
    if not cases_dir.is_dir():
        print(f"ERROR: cases dir not found: {cases_dir}", file=sys.stderr)
        return 2
    cases = sorted(c for c in cases_dir.iterdir() if c.is_dir())
    if not cases:
        print("ERROR: no cases found", file=sys.stderr)
        return 2

    total_bad = 0
    for case in cases:
        issues = check_case(case, vr, assertions)
        if issues:
            total_bad += 1
            print(f"[FAIL] {case.name}")
            for i in issues:
                print(f"    - {i}")
        else:
            print(f"[PASS] {case.name}")
    print(f"\nGOLDENSET: {len(cases) - total_bad}/{len(cases)} cases pass")
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())
