#!/usr/bin/env python3
"""P1-1: consistency check for the four converged single-source-of-truth items.

Verifies that:
  1. Speculative word list in validate_report.py contains "疑似" (matches the iron rule).
  2. C-level input disposition is defined only once (input-contract.md) and others reference it.
  3. SEV/PRI writing style is defined only once (severity-priority-matrix.md).
  4. State machine is 6 states everywhere (5-state string must not appear).

Usage: python3 scripts/check_consistency.py
Exit:  0 = consistent, 1 = inconsistency found, 2 = file error
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    p = ROOT / rel
    try:
        return p.read_text(encoding="utf-8")
    except OSError as e:
        print(f"ERROR: cannot read {rel}: {e}", file=sys.stderr)
        return None


def main():
    issues = []

    # 1. Speculative words must include 疑似 (iron rule SKILL.md:79).
    v = read("scripts/validate_report.py")
    if v is None:
        return 2
    m = re.search(r"SPECULATIVE_WORDS\s*=\s*\[([^\]]*)\]", v)
    if not m or "疑似" not in m.group(1):
        issues.append("推测词表未含'疑似'，与 SKILL.md 铁律不一致")

    # 2. C-level input: only input-contract.md holds the authoritative disposition.
    skill = read("SKILL.md")
    wf = read("references/analysis-workflow.md")
    contract = read("references/input-contract.md")
    if None in (skill, wf, contract):
        return 2
    if not re.search(r"只输出追问清单[^。]*不做定级与根因结论", contract):
        issues.append("input-contract.md 缺少 C 级唯一动作定义")
    if "input-contract.md" not in skill or "input-contract.md" not in wf:
        issues.append("SKILL.md/analysis-workflow.md 未引用 input-contract.md 作为权威口径")

    # 3. SEV/PRI style defined only in matrix; template must reference it.
    matrix = read("references/severity-priority-matrix.md")
    template = read("assets/templates/bug-analysis-report-template.md")
    if None in (matrix, template):
        return 2
    if "唯一权威口径" not in matrix:
        issues.append("severity-priority-matrix.md 缺少级别写法唯一权威声明")
    if "severity-priority-matrix.md" not in template:
        issues.append("报告模板未引用 SEV/PRI 写法权威口径")

    # 4. State machine: 6 states; no 5-state string anywhere.
    dep = read("references/problem-deposition.md")
    if dep is None:
        return 2
    dep_states = "新建 → 定位中 → 待修复 → 已修复 → 待验证 → 关闭"
    if dep_states not in dep:
        issues.append("problem-deposition.md 缺少 6 态权威定义")
    five_state = "新建 → 定位中 → 待修复 → 待验证 → 关闭"
    for rel in ("assets/templates/bug-analysis-report-template.md",
                "assets/examples/customer-service-sample-report.md",
                "assets/examples/payment-service-sample-report.md"):
        content = read(rel)
        if content is None:
            return 2
        if five_state in content:
            issues.append(f"{rel} 仍含 5 态状态流转（缺'已修复'）")

    # 5. (B1) sql-snippets.md exists and carries read-only + desensitization notice.
    sql = read("references/sql-snippets.md")
    if sql is None:
        return 2
    if "只读" not in sql or "脱敏" not in sql:
        issues.append("sql-snippets.md 缺少只读/脱敏声明")
    if "SELECT" not in sql.upper():
        issues.append("sql-snippets.md 未含可执行 SELECT")

    # 6. (B5) domain-mapping-template has 现象→模块速查表 slot; guide references it.
    dmt = read("assets/templates/domain-mapping-template.md")
    guide = read("references/domain-mapping-guide.md")
    if None in (dmt, guide):
        return 2
    if "现象→模块速查表" not in dmt:
        issues.append("领域映射模板缺少现象→模块速查表槽位")
    if "现象→模块速查表" not in guide:
        issues.append("领域映射指南未登记现象→模块速查表契约")

    # 7. (A3) cross-LLM harness declares 未实测 and uses no network client.
    harness = read("tests/cross_llm/harness.py")
    cross_readme = read("tests/cross_llm/README.md")
    if None in (harness, cross_readme):
        return 2
    for net in ("import requests", "import urllib", "http.client"):
        if net in harness:
            issues.append(f"cross_llm harness 含网络调用：{net}")
    if "未实测" not in cross_readme:
        issues.append("cross_llm README 未声明真实多 LLM 未实测")

    # 8. (B4) problem-deposition 量化相似度表 present with L1/L2/L3 scoring.
    dep2 = read("references/problem-deposition.md")
    if dep2 is None:
        return 2
    if "量化相似度对照表" not in dep2 or "L1" not in dep2 or "L3" not in dep2:
        issues.append("problem-deposition.md 缺少量化相似度表(L1/L2/L3)")

    # 9. (rename sync) SKILL.md frontmatter name must equal the folder name.
    skill3 = read("SKILL.md")
    if skill3 is None:
        return 2
    m_name = re.search(r"^name:\s*(\S+)", skill3, re.MULTILINE)
    folder_name = ROOT.name
    if not m_name:
        issues.append("SKILL.md 缺少 frontmatter name 字段")
    elif m_name.group(1) != folder_name:
        issues.append(f"SKILL.md name={m_name.group(1)} 与目录名={folder_name} 不一致（改名未同步）")

    if issues:
        print("CONSISTENCY CHECK: FAILED")
        for i in issues:
            print(f"  - {i}")
        return 1
    print("CONSISTENCY CHECK: PASS (9/9 checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
