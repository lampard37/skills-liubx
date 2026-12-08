#!/usr/bin/env python3
"""A1: performance baseline for scripts/validate_report.py.

Synthesizes reports at KB->MB scale and measures validate() wall time and
peak memory (tracemalloc), producing a reproducible JSON baseline.

Runtime: Python >= 3.8, standard library only (no third-party deps).
Offline by design — no network, no subprocess of external tools.

Usage:
    python3 scripts/bench_gate.py                 # default sizes, JSON to stdout
    python3 scripts/bench_gate.py --repeat 5      # repeat count per size
    python3 scripts/bench_gate.py --out base.json # also write baseline file
    python3 scripts/bench_gate.py --check base.json  # regression check vs baseline

Thresholds (regression guard, deliberately loose to avoid CI flakiness):
    - 1MB report: median validate() < 2.0s
    - peak memory growth for 1MB report < 120MB
Exit codes: 0 = pass/no regression, 1 = threshold regression, 2 = usage error.
"""
import argparse
import importlib.util
import json
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_SCRIPT = _HERE / "validate_report.py"
_spec = importlib.util.spec_from_file_location("validate_report", _SCRIPT)
vr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vr)

# Target sizes in KB. Filler is neutral text with no speculative/PII tokens so
# that section parsing and content checks all do comparable work.
DEFAULT_SIZES_KB = [10, 100, 1024]
FILLER = "链路状态稳定，观测数据记录正常，服务端返回符合预期，无需人工干预。"
THRESHOLDS = {
    "max_median_seconds_at_1mb": 2.0,
    "max_peak_mem_mb_at_1mb": 120.0,
}


def _synthesize(target_kb):
    """Build a section-complete report padded to roughly target_kb KB."""
    skeleton = (
        "## 输入摘要与追踪信息\n- traceId: trace-bench-001\n"
        "## 问题现象\n- 可观测事实一条\n"
        "## 复现步骤\n1. 操作A\n2. 操作B\n"
        "## 根因定位\n根因未确认\n"
        "## 影响范围评估\n必测/建议测/抽测\n"
        "## 严重级别与优先级\nSEV: SEV1 / PRI: P0\n"
        "## 修复建议\n修复方向\n"
        "## 回归验证方案\n必测项\n"
        "## 问题沉淀\n回归用例 TC-BEN-0001，存放用例管理系统，责任人 测试-甲\n"
        "## 质量门禁\n"
    )
    target_bytes = target_kb * 1024
    # Pad the 质量门禁 body (last section) so all 10 sections stay present.
    fill_len = max(0, target_bytes - len(skeleton.encode("utf-8")))
    pad = (FILLER * ((fill_len // len(FILLER)) + 1))[:fill_len]
    return skeleton + pad


def _measure(text, repeat):
    """Return median/min/max seconds over `repeat` runs (no tracemalloc)."""
    times = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        vr.validate(text)
        times.append(time.perf_counter() - t0)
    return {
        "runs": repeat,
        "median_s": round(statistics.median(times), 6),
        "min_s": round(min(times), 6),
        "max_s": round(max(times), 6),
    }


def _measure_peak_mem(text):
    """Return peak allocated MiB for one validate() call."""
    tracemalloc.start()
    vr.validate(text)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return round(peak / (1024 * 1024), 3)


def run_baseline(sizes_kb, repeat):
    import platform
    rows = []
    for kb in sizes_kb:
        text = _synthesize(kb)
        timing = _measure(text, repeat)
        peak_mb = _measure_peak_mem(text)
        rows.append({
            "size_kb": kb,
            "actual_bytes": len(text.encode("utf-8")),
            "peak_mem_mb": peak_mb,
            **timing,
        })
    return {
        "bench_version": "1.0.0",
        "gate_version": vr.GATE_VERSION,
        "python": platform.python_version(),
        "repeat": repeat,
        "thresholds": THRESHOLDS,
        "results": rows,
    }


def check_baseline(baseline, current):
    """Return list of regression messages on threshold breach."""
    issues = []
    cur_1mb = next((r for r in current["results"] if r["size_kb"] == 1024), None)
    if not cur_1mb:
        return ["基线缺少 1024KB 档，无法做阈值回归检查"]
    if cur_1mb["median_s"] >= THRESHOLDS["max_median_seconds_at_1mb"]:
        issues.append(
            f"1MB 报告中位耗时 {cur_1mb['median_s']}s >= 阈值 "
            f"{THRESHOLDS['max_median_seconds_at_1mb']}s"
        )
    if cur_1mb["peak_mem_mb"] >= THRESHOLDS["max_peak_mem_mb_at_1mb"]:
        issues.append(
            f"1MB 报告内存峰值 {cur_1mb['peak_mem_mb']}MB >= 阈值 "
            f"{THRESHOLDS['max_peak_mem_mb_at_1mb']}MB"
        )
    return issues


def main(argv=None):
    p = argparse.ArgumentParser(description="validate_report.py performance baseline")
    p.add_argument("--sizes", default=",".join(str(s) for s in DEFAULT_SIZES_KB),
                   help="comma-separated KB sizes (default: 10,100,1024)")
    p.add_argument("--repeat", type=int, default=3, help="runs per size (default: 3)")
    p.add_argument("--out", help="write baseline JSON to this path")
    p.add_argument("--check", help="compare a fresh run against a baseline JSON file")
    args = p.parse_args(argv)
    if args.repeat < 1:
        print("ERROR: --repeat must be >= 1", file=sys.stderr)
        return 2
    try:
        sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    except ValueError:
        print("ERROR: --sizes must be comma-separated integers", file=sys.stderr)
        return 2

    current = run_baseline(sizes, args.repeat)
    payload = json.dumps(current, ensure_ascii=False, indent=2)
    print(payload)

    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        print(f"\nBaseline written to: {args.out}", file=sys.stderr)

    if args.check:
        try:
            base = json.loads(Path(args.check).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"ERROR: cannot read baseline: {e}", file=sys.stderr)
            return 2
        issues = check_baseline(base, current)
        if issues:
            print("\nPERF REGRESSION:", file=sys.stderr)
            for i in issues:
                print(f"  - {i}", file=sys.stderr)
            return 1
        print("\nPERF CHECK: PASS", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
