#!/usr/bin/env python3
"""A2: mutation testing for scripts/validate_report.py.

Injects small, targeted faults (mutants) into the gate script, runs the FULL
unit-test suite against each mutant in an isolated temp tree, and reports the
mutation kill rate = mutants that made at least one test FAIL / total mutants.

A mutant that SURVIVES means the current tests do not detect that fault — a
concrete coverage gap. Nothing is written back to the real source tree.

Runtime: Python >= 3.8, standard library only, offline.
Usage:
    python3 scripts/mutation_test.py                 # run + print report
    python3 scripts/mutation_test.py --out m.json    # also save JSON baseline
    python3 scripts/mutation_test.py --check m.json  # regression: kill rate >= baseline

Exit codes: 0 = kill rate >= threshold / no regression, 1 = below threshold, 2 = usage error.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "scripts" / "validate_report.py"
TESTS = ROOT / "tests"
ASSETS = ROOT / "assets"
KILL_RATE_THRESHOLD = 0.80

# (id, description, old_exact_snippet, new_snippet)
# Each `old` must appear EXACTLY ONCE in the source; otherwise the mutant is
# recorded as SKIP (anchor drift) rather than silently mis-applied.
MUTANTS = [
    ("M01", "手机号 PII 正则失效",
     '"手机号": re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])"),',
     '"手机号": re.compile(r"(?<![0-9])9[0-9][0-9]{9}(?![0-9])"),'),
    ("M02", "E1 锚点校验被绕过（伪 E1 可过）",
     "ok = confirmed or (has_e1 and structured)",
     "ok = confirmed or has_e1"),
    ("M03", "SEV 上界放宽到 SEV4",
     "(?:SEV\\s*)?[0-3]",
     "(?:SEV\\s*)?[0-4]"),
    ("M04", "PRI 上界放宽到 P4",
     "PRI\\s*[:：]?\\s*(?:P\\s*)?[0-3]",
     "PRI\\s*[:：]?\\s*(?:P\\s*)?[0-4]"),
    ("M05", "复现步骤判定阈值 1 -> 2",
     "numbered = len(step_lines) >= 1",
     "numbered = len(step_lines) >= 2"),
    ("M06", "回归三级少一级（去抽测）",
     'REGRESSION_TIERS = ["必测", "建议测", "抽测"]',
     'REGRESSION_TIERS = ["必测", "建议测"]'),
    ("M07", "推测词表去『疑似』",
     'SPECULATIVE_WORDS = ["可能", "应该是", "大概", "估计", "貌似", "感觉", "疑似", "似乎", "也许", "或许"]',
     'SPECULATIVE_WORDS = ["可能", "应该是", "大概", "估计", "貌似", "感觉", "似乎", "也许", "或许"]'),
    ("M08", "find_section 精确匹配优先被关",
     "if _normalize_heading(name) == target:\n            return name, body",
     "if False and _normalize_heading(name) == target:\n            return name, body"),
    ("M09", "代码块内 ## 标题忽略被关",
     "if not in_code:\n            m = re.match(r\"^##\\s+(.+?)\\s*$\", line)",
     "if True:\n            m = re.match(r\"^##\\s+(.+?)\\s*$\", line)"),
    ("M10", "门禁失败不再阻断（exit 1 -> 0）",
     "return 1 if failures else 0",
     "return 0"),
    ("M11", "外层围栏剥离被关",
     "lines = _strip_outer_fence(text.splitlines())",
     "lines = text.splitlines()"),
    ("M12", "沉淀资产责任人校验被关",
     'owner_ok = bool(re.search(r"责任人\\s*[：:]?\\s*\\S", dep_text))',
     "owner_ok = True"),
]


def _run_suite(test_dir, cwd, timeout=90):
    """Run unittest discover via subprocess; return (returncode, tail)."""
    try:
        p = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", str(test_dir)],
            cwd=str(cwd), capture_output=True, text=True, timeout=timeout,
        )
        tail = (p.stderr or p.stdout).strip().splitlines()[-6:]
        return p.returncode, "\n".join(tail)
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT"


def _apply_mutation(src_text, old, new):
    count = src_text.count(old)
    if count != 1:
        return None, count
    return src_text.replace(old, new, 1), count


def run_mutations(verbose=False):
    src_text = SRC.read_text(encoding="utf-8")

    # Baseline sanity: unmutated suite must be green, else kill rate is meaningless.
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        shutil.copytree(TESTS, root / "tests")
        shutil.copytree(ASSETS, root / "assets")
        (root / "scripts").mkdir()
        (root / "scripts" / "validate_report.py").write_text(src_text, encoding="utf-8")
        base_rc, base_tail = _run_suite(root / "tests", root)
    if base_rc != 0:
        return {"error": "baseline suite not green", "rc": base_rc, "tail": base_tail}

    results = []
    for mid, desc, old, new in MUTANTS:
        mutated, count = _apply_mutation(src_text, old, new)
        if mutated is None:
            results.append({"id": mid, "desc": desc, "status": "SKIP",
                            "detail": f"anchor appears {count} times (expected 1)"})
            continue
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shutil.copytree(TESTS, root / "tests")
            shutil.copytree(ASSETS, root / "assets")
            (root / "scripts").mkdir()
            (root / "scripts" / "validate_report.py").write_text(mutated, encoding="utf-8")
            rc, tail = _run_suite(root / "tests", root)
        killed = rc != 0
        results.append({
            "id": mid, "desc": desc,
            "status": "KILLED" if killed else "SURVIVED",
            "detail": ("" if killed else "tests still pass -> coverage gap"),
            "suite_tail": tail if (verbose and not killed) else "",
        })

    scored = [r for r in results if r["status"] in ("KILLED", "SURVIVED")]
    killed = sum(1 for r in scored if r["status"] == "KILLED")
    total = len(scored)
    rate = round(killed / total, 4) if total else 0.0
    return {
        "mutation_version": "1.0.0",
        "gate_version": "1.1.0",
        "threshold": KILL_RATE_THRESHOLD,
        "killed": killed, "total": total,
        "kill_rate": rate,
        "survivors": [r["id"] + " " + r["desc"] for r in scored if r["status"] == "SURVIVED"],
        "results": results,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description="mutation testing for the gate script")
    p.add_argument("--out", help="save report JSON to this path")
    p.add_argument("--check", help="compare kill rate against a saved JSON baseline")
    p.add_argument("--verbose", action="store_true", help="include survivor test tails")
    args = p.parse_args(argv)

    report = run_mutations(args.verbose)
    if "error" in report:
        print("MUTATION ERROR:", report, file=sys.stderr)
        return 2

    print(f"Mutation kill rate: {report['killed']}/{report['total']} = {report['kill_rate']:.0%} "
          f"(threshold {report['threshold']:.0%})")
    for r in report["results"]:
        print(f"  [{r['status']}] {r['id']} {r['desc']}" + (f" -> {r['detail']}" if r["detail"] else ""))
    if report["survivors"]:
        print("Survivors (coverage gaps): " + "; ".join(report["survivors"]))

    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        print(f"Report written to: {args.out}", file=sys.stderr)

    if args.check:
        try:
            base = json.loads(Path(args.check).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"ERROR: cannot read baseline: {e}", file=sys.stderr)
            return 2
        if report["kill_rate"] < base["kill_rate"]:
            print(f"MUTATION REGRESSION: {report['kill_rate']:.0%} < baseline {base['kill_rate']:.0%}",
                  file=sys.stderr)
            return 1
        print(f"MUTATION CHECK: PASS (>= baseline {base['kill_rate']:.0%})", file=sys.stderr)

    if report["kill_rate"] < report["threshold"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
