#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""质量门禁自动化测试（Python 3.8+ 标准库 unittest）。

运行：python3 -m unittest discover -s tests -v
覆盖：一致性 diff/manifest、交叉校验/语义回溯、语义质量校验、
      schema 执行校验、统一入口、扩展模糊词、golden 回归。
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
EXAMPLES = os.path.join(ROOT, "examples")


def run(script, *args, stdin=None):
    cmd = [sys.executable, os.path.join(SCRIPTS, script)] + list(args)
    return subprocess.run(cmd, input=stdin, text=True, capture_output=True)


VALID_OUTLINE = """# 测试用例-登录

## 登录模块

### TC-LOGIN-001 [P0] 正向-正确账号密码登录
#### 步骤
- 输入手机号与密码，点击登录
#### 预期
- 进入首页，会话建立
"""


def make_map(tmp, covered="TC-LOGIN-001"):
    p = os.path.join(tmp, "map.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write("# 需求追踪基线\n\n"
                "## 需求条目清单（可测颗粒度）\n"
                "| 条目ID | 需求位置 | 条目描述 | 可测性 | 风险等级 |\n"
                "|---|---|---|---|---|\n"
                "| R-001 | 1 | 登录 | 可测 | R1 |\n\n"
                "## 需求条目 ↔ L1 ↔ L2 追踪矩阵\n"
                "| 条目ID | L1 模块 | 覆盖用例ID（L2） | 测试层次 | 覆盖状态 |\n"
                "|---|---|---|---|---|\n"
                f"| R-001 | 登录模块 | {covered} | 系统 | 已覆盖 |\n\n"
                "## 需求澄清清单\n"
                "| 编号 | 类型 | 需求位置 | 问题描述 | 严重度 | 处置 |\n"
                "|---|---|---|---|---|---|\n\n"
                "## 覆盖率\n- 覆盖率：100%\n")
    return p


class ConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.a = os.path.join(self.tmp.name, "a.md")
        self.b = os.path.join(self.tmp.name, "b.md")
        with open(self.a, "w", encoding="utf-8") as f:
            f.write(VALID_OUTLINE)
        with open(self.b, "w", encoding="utf-8") as f:
            f.write(VALID_OUTLINE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_identical_passes(self):
        p = run("check_consistency.py", "diff", self.a, self.b, "--json")
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(d["overall"], 1.0)
        self.assertTrue(d["passed"])

    def test_expected_drift_detected(self):
        s = open(self.b, encoding="utf-8").read().replace("会话建立", "完全失败")
        open(self.b, "w", encoding="utf-8").write(s)
        p = run("check_consistency.py", "diff", self.a, self.b, "--threshold", "0.99", "--json")
        d = json.loads(p.stdout)
        self.assertFalse(d["passed"])
        self.assertTrue(any("预期实质漂移" in x["issue"] for x in d["differences"]))

    def test_manifest_has_input_hash(self):
        mf = os.path.join(self.tmp.name, "m.json")
        p = run("check_consistency.py", "manifest", "--input", self.a, "--outline", self.b,
                "--specs", "general,executable", "--skill-version", "2.2.0", "--out", mf)
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(mf, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual(len(d["input"]["sha256"]), 64)
        self.assertEqual(d["specs"], ["general", "executable"])


class TraceabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, "out.md")
        with open(self.out, "w", encoding="utf-8") as f:
            f.write(VALID_OUTLINE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_matched_passes(self):
        mp = make_map(self.tmp.name)
        p = run("validate_traceability.py", "--outline", self.out, "--map", mp, "--json")
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertTrue(d["passed"])
        self.assertEqual(d["metrics"]["coverage_pct"], 100.0)

    def test_trace_gap_rejected(self):
        mp = make_map(self.tmp.name, covered="TC-OTHER-001")
        p = run("validate_traceability.py", "--outline", self.out, "--map", mp, "--json")
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 1)
        self.assertTrue(any("追踪缺口" in e for e in d["errors"]))

    def test_blocking_clarification_rejected(self):
        mp = make_map(self.tmp.name)
        with open(mp, encoding="utf-8") as f:
            s = f.read()
        s = s.replace("|---|---|---|---|---|---|\n\n## 覆盖率",
                      "|---|---|---|---|---|---|\n| Q-001 | 冲突 | 1 | 时长矛盾 | 阻断 | 待用户澄清 |\n\n## 覆盖率")
        with open(mp, "w", encoding="utf-8") as f:
            f.write(s)
        p = run("validate_traceability.py", "--outline", self.out, "--map", mp, "--json")
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 1)
        self.assertTrue(any("阻断级澄清未闭环" in e for e in d["errors"]))

    def test_coverage_below_100_rejected(self):
        mp = make_map(self.tmp.name, covered="—")
        p = run("validate_traceability.py", "--outline", self.out, "--map", mp, "--json")
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 1)
        self.assertTrue(any("覆盖率实算" in e for e in d["errors"]))


class QualityTests(unittest.TestCase):
    def test_golden_all_pass(self):
        names = ["golden-case-login.outline.md", "golden-case-api-perf.outline.md",
                 "golden-case-regression.outline.md", "golden-case-layered.outline.md"]
        paths = [os.path.join(EXAMPLES, n) for n in names]
        for path in paths:
            r = run("validate_quality.py", path, "--json")
            d = json.loads(r.stdout)
            self.assertTrue(d["passed"], f"{path}: {d['errors']}")

    def test_defects_injected(self):
        bad = ("# 根\n\n## 模块\n\n"
               "### TC-X-001 [P0] 正向-场景A\n#### 步骤\n- 输入正确账号\n#### 预期\n- 表现正常\n\n"
               "### TC-X-001 [P0] 正向-场景B\n#### 步骤\n- 输入有效值\n#### 预期\n- 符合要求\n")
        p = run("validate_quality.py", "-", "--json", stdin=bad)
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 1)
        self.assertTrue(any("Q1" in e for e in d["errors"]))
        self.assertTrue(any("Q10" in e for e in d["errors"]))

    def test_missing_expected_is_error_missing_step_is_warning(self):
        no_exp = "# 根\n\n## 模块\n\n### TC-X-001 [P0] 正向-场景\n#### 步骤\n- 操作\n"
        d = json.loads(run("validate_quality.py", "-", "--json", stdin=no_exp).stdout)
        self.assertTrue(any("缺非空预期" in e for e in d["errors"]))
        no_step = "# 根\n\n## 模块\n\n### TC-X-001 [P0] 正向-场景\n#### 预期\n- 状态变更\n"
        d2 = json.loads(run("validate_quality.py", "-", "--json", stdin=no_step).stdout)
        self.assertTrue(d2["passed"])
        self.assertTrue(any("缺非空步骤" in w for w in d2["warnings"]))


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_and_invalid(self):
        good = os.path.join(self.tmp.name, "good.json")
        with open(good, "w", encoding="utf-8") as f:
            json.dump({"suite": {"name": "s", "source": "r", "version": "v1"},
                       "cases": [{"id": "TC-LOGIN-001", "title": "t", "module": "m",
                                  "type": "正向", "priority": "P0", "precondition": [],
                                  "steps": ["s"], "expected": ["e"],
                                  "requirementId": "R-001", "smoke": True}]}, f, ensure_ascii=False)
        self.assertEqual(run("validate_cases_json.py", good).returncode, 0)
        bad = os.path.join(self.tmp.name, "bad.json")
        with open(bad, "w", encoding="utf-8") as f:
            json.dump({"suite": {}, "cases": [{"id": "bad", "priority": "P9"}]}, f)
        r = run("validate_cases_json.py", bad, "--json")
        d = json.loads(r.stdout)
        self.assertEqual(r.returncode, 1)
        self.assertGreaterEqual(len(d["errors"]), 5)


class UnifiedGateTests(unittest.TestCase):
    def test_golden_unified_pass(self):
        p = run("validate_all.py", "--outline", os.path.join(EXAMPLES, "golden-case-login.outline.md"), "--json")
        d = json.loads(p.stdout)
        self.assertEqual(p.returncode, 0)
        self.assertTrue(d["passed"])
        self.assertIn("structure", d["gates_run"])
        self.assertIn("quality", d["gates_run"])

    def test_vague_word_expanded(self):
        bad = "# 根\n\n## 模块\n\n### TC-X-001 [P0] 正向-场景\n#### 预期\n- 响应迅速\n"
        self.assertEqual(run("validate_outline.py", "-", stdin=bad).returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
