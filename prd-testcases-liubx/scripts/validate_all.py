#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_all.py —— 生成结果合理性统一校验入口。

用途：把分散的校验器编排为一次调用，覆盖「明显错误 + 逻辑完整性 + 可执行性
+ 与需求匹配 + 语义回溯 + 结构化断言」全维度，输出统一门禁报告，供 CI 消费。

编排：
  1. validate_outline.py       结构/明显错误/模糊词/层次
  2. validate_quality.py       逻辑完整性与可执行性语义校验
  3. validate_traceability.py  需求↔用例交叉校验与语义回溯（需 --map）
  4. validate_cases_json.py    结构化用例 schema 校验（需 --cases）

用法：
    python validate_all.py --outline <大纲.md> [--map <.requirement_map.md>]
        [--source <需求.md>] [--cases <cases.json>] [--schema <cases.schema.json>]
        [--strict] [--json]

退出码：0 全部通过；1 任一门禁失败；2 用法/文件错误。
依赖：Python 3.8+，仅标准库。
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _run(script, args):
    cmd = [sys.executable, os.path.join(HERE, script)] + args
    p = subprocess.run(cmd, text=True, capture_output=True)
    return p


def main():
    ap = argparse.ArgumentParser(description="生成结果合理性统一校验入口")
    ap.add_argument("--outline", required=True)
    ap.add_argument("--map")
    ap.add_argument("--source")
    ap.add_argument("--strict-source", action="store_true")
    ap.add_argument("--cases")
    ap.add_argument("--schema", default="references/cases.schema.json")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not os.path.isfile(args.outline):
        print(f"找不到大纲文件：{args.outline}", file=sys.stderr)
        return 2

    checks = []
    # 1 结构
    p = _run("validate_outline.py", ["--json", args.outline])
    try:
        d = json.loads(p.stdout)
        checks.append({"gate": "structure", "passed": d.get("passed", False),
                       "detail": d.get("files", [{}])[0]})
    except (ValueError, IndexError):
        checks.append({"gate": "structure", "passed": False, "detail": {"raw": p.stdout, "err": p.stderr}})

    # 2 语义质量
    qa = ["--json", args.outline] + (["--strict"] if args.strict else [])
    p = _run("validate_quality.py", qa)
    try:
        checks.append({"gate": "quality", "passed": p.returncode == 0, "detail": json.loads(p.stdout)})
    except ValueError:
        checks.append({"gate": "quality", "passed": False, "detail": {"raw": p.stdout, "err": p.stderr}})

    # 3 交叉校验/语义回溯
    if args.map:
        ta = ["--json", "--outline", args.outline, "--map", args.map]
        if args.source:
            ta += ["--source", args.source]
        if args.strict_source:
            ta += ["--strict-source"]
        p = _run("validate_traceability.py", ta)
        try:
            checks.append({"gate": "traceability", "passed": p.returncode == 0, "detail": json.loads(p.stdout)})
        except ValueError:
            checks.append({"gate": "traceability", "passed": False, "detail": {"raw": p.stdout, "err": p.stderr}})
    else:
        checks.append({"gate": "traceability", "passed": None,
                       "detail": {"skipped": "未提供 --map"}})

    # 4 schema
    if args.cases:
        ca = ["--json", args.cases, "--schema", args.schema, "--outline", args.outline]
        p = _run("validate_cases_json.py", ca)
        try:
            checks.append({"gate": "schema", "passed": p.returncode == 0, "detail": json.loads(p.stdout)})
        except ValueError:
            checks.append({"gate": "schema", "passed": False, "detail": {"raw": p.stdout, "err": p.stderr}})
    else:
        checks.append({"gate": "schema", "passed": None,
                       "detail": {"skipped": "未提供 --cases"}})

    applied = [c for c in checks if c["passed"] is not None]
    failed = [c["gate"] for c in applied if not c["passed"]]
    passed = not failed
    report = {"passed": passed, "gates_run": [c["gate"] for c in applied],
              "failed_gates": failed, "checks": checks}

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for c in checks:
            if c["passed"] is None:
                print(f"SKIP {c['gate']}: {c['detail'].get('skipped', '')}")
            elif c["passed"]:
                print(f"PASS {c['gate']}")
            else:
                print(f"FAIL {c['gate']}")
                det = c["detail"]
                for e in det.get("errors", [])[:5]:
                    print("     - " + (e if isinstance(e, str) else json.dumps(e, ensure_ascii=False)))
        print("\n统一校验通过" if passed else f"\n统一校验未通过：{failed}")
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
