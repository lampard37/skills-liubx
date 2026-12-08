#!/usr/bin/env python3
"""A3 harness unit tests — verify the offline consistency comparator itself.

These test the harness/assertion logic only. They do NOT constitute a real
cross-LLM measurement (no LLM is called anywhere here).
"""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CROSS = _HERE / "cross_llm"
_ROOT = _HERE.parent

_spec = importlib.util.spec_from_file_location("cross_llm_harness", _CROSS / "harness.py")
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)


class TestAssertions(unittest.TestCase):
    def _report(self, sev="SEV1", pri="P0", root="E1 编码逻辑，traceId trace-x 的堆栈"):
        return (f"## 输入摘要与追踪信息\n- traceId: trace-x\n## 问题现象\n- 事实\n"
                f"## 复现步骤\n1. A\n## 根因定位\n{root}\n"
                f"## 影响范围评估\n必测/建议测/抽测\n"
                f"## 严重级别与优先级\nSEV: {sev} / PRI: {pri}\n"
                f"## 修复建议\n方向\n## 回归验证方案\n必测项\n"
                f"## 问题沉淀\n用例 TC-X-0001，存放用例管理系统，责任人 测试-甲\n## 质量门禁\n机器自检 20/20 通过\n")

    def test_extract_fields_full(self):
        f = harness.assertions.extract_fields(self._report(), harness.vr.validate)
        self.assertEqual(f["sev"], "SEV1")
        self.assertEqual(f["pri"], "P0")
        self.assertEqual(f["evidence_level"], "E1")
        self.assertEqual(f["root_category"], "编码逻辑")
        self.assertEqual(f["gate_verdict"], "PASS")


class TestHarness(unittest.TestCase):
    def test_detect_sev_drift(self):
        a = ("## 输入摘要与追踪信息\n- traceId: trace-x\n## 问题现象\n- 事实\n"
             "## 复现步骤\n1. A\n## 根因定位\nE1 编码逻辑 traceId trace-x\n"
             "## 影响范围评估\n必测/建议测/抽测\n## 严重级别与优先级\n{sp}\n"
             "## 修复建议\n方向\n## 回归验证方案\n必测项\n"
             "## 问题沉淀\n用例 TC-X-0001，存放用例管理系统，责任人 测试-甲\n## 质量门禁\n机器自检 20/20 通过\n")
        r = harness.compare({
            "llm_A": a.format(sp="SEV: SEV1 / PRI: P0"),
            "llm_B": a.format(sp="SEV: SEV2 / PRI: P0"),
        })
        self.assertFalse(r["dimensions"]["sev"]["agreed"], "SEV 漂移应被检出")
        self.assertTrue(r["dimensions"]["pri"]["agreed"], "PRI 一致应通过")
        self.assertEqual(r["agreement"], "4/5")

    def test_expect_mismatch_reported(self):
        report = ("## 输入摘要与追踪信息\n- traceId: trace-x\n## 问题现象\n- 事实\n"
                  "## 复现步骤\n1. A\n## 根因定位\nE1 编码逻辑 traceId trace-x\n"
                  "## 影响范围评估\n必测/建议测/抽测\n## 严重级别与优先级\nSEV: SEV2 / PRI: P0\n"
                  "## 修复建议\n方向\n## 回归验证方案\n必测项\n"
                  "## 问题沉淀\n用例 TC-X-0001，存放用例管理系统，责任人 测试-甲\n## 质量门禁\n机器自检 20/20 通过\n")
        r = harness.compare({"llm_A": report}, expect={"sev": "SEV1"})
        self.assertTrue(any("sev" in m for m in r["expect_mismatches"]))

    def test_harness_never_imports_network(self):
        src = (_CROSS / "harness.py").read_text(encoding="utf-8")
        self.assertNotIn("requests", src)
        self.assertNotIn("urllib", src)
        self.assertNotIn("http.client", src)


class TestHarnessCLI(unittest.TestCase):
    def test_demo_exit0_no_case_needed(self):
        p = subprocess.run([sys.executable, str(_CROSS / "harness.py"), "--demo"],
                           capture_output=True, text=True, cwd=str(_ROOT))
        self.assertEqual(p.returncode, 0)
        data = json.loads(p.stdout)
        self.assertIn("agreement", data)
        self.assertIn("未实测", p.stderr + p.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
