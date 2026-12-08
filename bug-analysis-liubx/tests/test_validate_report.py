#!/usr/bin/env python3
"""Unit tests for scripts/validate_report.py (P0-4).

Pure standard library (unittest) — zero third-party dependencies.
Run:  python3 -m unittest discover -s tests -v
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Load the module under test by absolute path (no package required).
_HERE = Path(__file__).resolve().parent
_SCRIPT = _HERE.parent / "scripts" / "validate_report.py"
_spec = importlib.util.spec_from_file_location("validate_report", _SCRIPT)
vr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vr)


def _report(root="根因未确认", fact="可观测事实一条", sevpri="SEV: SEV1 / PRI: P0",
            repro="1. 操作A\n2. 操作B", extra_gate="无"):
    """Build a minimal report skeleton that satisfies all sections."""
    return f"""## 输入摘要与追踪信息
- traceId: trace-9f3a
## 问题现象
- {fact}
## 复现步骤
{repro}
## 根因定位
{root}
## 影响范围评估
必测/建议测/抽测
## 严重级别与优先级
{sevpri}
## 修复建议
修复方向
## 回归验证方案
必测项
## 问题沉淀
回归用例 TC-TEST-0001，存放用例管理系统，责任人 测试-甲
## 质量门禁
{extra_gate}
"""


def _status(results, check_substr):
    for r in results:
        if check_substr in r["check"]:
            return r["status"]
    return None


class TestExtractSections(unittest.TestCase):
    def test_normal_all_sections(self):
        s = vr.extract_sections(_report())
        self.assertIn("问题现象", s)
        self.assertIn("根因定位", s)
        self.assertEqual(len(s), 10)

    def test_boundary_trailing_space_in_heading(self):
        s = vr.extract_sections("## 问题现象  \n- 事实\n## 复现步骤\n1. x")
        self.assertIn("问题现象", s)
        self.assertEqual(s["问题现象"].strip(), "- 事实")

    def test_normal_outer_fence_template_parses(self):
        wrapped = "```markdown\n## 问题现象\n- 事实\n## 复现步骤\n1. x\n```"
        s = vr.extract_sections(wrapped)
        self.assertIn("问题现象", s, "外层围栏包裹的模板应能解析 (P2-3)")
        self.assertIn("复现步骤", s)

    def test_negative_fenced_code_heading_ignored(self):
        text = ("## 问题现象\n正文A\n```markdown\n## 假章节\n伪内容\n```\n正文B\n"
                "## 复现步骤\n1. x")
        s = vr.extract_sections(text)
        self.assertNotIn("假章节", s, "代码块内的 ## 不应被当作章节 (P2-3)")
        self.assertIn("正文B", s.get("问题现象", ""), "伪章节不应截断正文 (P2-3)")


class TestFindSection(unittest.TestCase):
    def test_normal_substring_match(self):
        s = vr.extract_sections(_report())
        name, body = vr.find_section(s, "问题现象")
        self.assertIsNotNone(name)
        self.assertIn("事实", body)

    def test_boundary_empty_dict(self):
        self.assertEqual(vr.find_section({}, "问题现象"), (None, None))

    def test_negative_nonstandard_section(self):
        s = {"问题现象补充说明": "干扰", "1. 问题现象（事实锁定）": "真实事实"}
        name, body = vr.find_section(s, "问题现象")
        self.assertIn("真实事实", body, "应命中标准章节而非先出现的相似章节 (P2-3)")


class TestValidate(unittest.TestCase):
    def test_normal_sample_all_pass(self):
        sample = _HERE.parent / "assets" / "examples" / "customer-service-sample-report.md"
        text = sample.read_text(encoding="utf-8")
        rs = vr.validate(text)
        self.assertTrue(all(r["status"] != "FAIL" for r in rs),
                        f"样例应无 FAIL, 实际: {[r for r in rs if r['status']=='FAIL']}")

    def test_normal_non_cs_sample_all_pass(self):
        sample = _HERE.parent / "assets" / "examples" / "payment-service-sample-report.md"
        text = sample.read_text(encoding="utf-8")
        rs = vr.validate(text)
        self.assertTrue(all(r["status"] != "FAIL" for r in rs),
                        f"非客服域样例应无 FAIL, 实际: {[r for r in rs if r['status']=='FAIL']}")

    def test_boundary_empty_text_no_crash(self):
        rs = vr.validate("")
        self.assertTrue(len(rs) > 0)
        self.assertTrue(all(r["status"] in ("PASS", "FAIL", "SKIP") for r in rs))

    def test_negative_fake_e1_fails(self):
        rs = vr.validate(_report(root="根因是缓存问题。证据 E1（经验判断，无 traceId）"))
        self.assertEqual(_status(rs, "根因结论证据支撑"), "FAIL", "伪 E1 应 FAIL (P0-2)")

    def test_negative_real_e1_passes(self):
        rs = vr.validate(_report(root="根因是空字段未兜底。证据 E1：trace-9f3a 的 NPE 堆栈"))
        self.assertEqual(_status(rs, "根因结论证据支撑"), "PASS", "真实 E1 应 PASS (P0-2)")

    def test_negative_speculative_word_s疑似_fails(self):
        rs = vr.validate(_report(fact="疑似网络抖动导致超时"))
        self.assertEqual(_status(rs, "现象区无推测性词汇"), "FAIL", "'疑似'应被拦截 (P1-1)")

    def test_negative_plain_pii_fails(self):
        rs = vr.validate(_report(fact="客户手机号 13800138000 反馈问题"))
        self.assertEqual(_status(rs, "敏感信息已脱敏"), "FAIL", "明文手机号应 FAIL (P0-1)")

    def test_normal_masked_tail_passes(self):
        rs = vr.validate(_report(fact="客户尾号 8821 通过 trace-9f3a 反馈"))
        self.assertEqual(_status(rs, "敏感信息已脱敏"), "PASS", "尾号+traceId 应 PASS (P0-1)")

    def test_negative_sev4_fails(self):
        rs = vr.validate(_report(sevpri="SEV: SEV4 / PRI: P5"))
        self.assertEqual(_status(rs, "SEV 级别已给出"), "FAIL", "越界 SEV4 应 FAIL (P0-3)")

    def test_normal_sev_variants_pass(self):
        for sp in ["SEV: SEV1 / PRI: P0", "SEV1 P1", "严重级别为 SEV2，优先级为 P2", "SEV: 1 / P: 1"]:
            with self.subTest(sp=sp):
                rs = vr.validate(_report(sevpri=sp))
                self.assertEqual(_status(rs, "SEV 级别已给出"), "PASS")
                self.assertEqual(_status(rs, "PRI 优先级已给出"), "PASS")

    def test_negative_sev_scoped_to_section(self):
        rs = vr.validate(_report(sevpri="（空）", extra_gate="SEV: SEV1 / PRI: P0"))
        self.assertEqual(_status(rs, "SEV 级别已给出"), "FAIL", "目标章空时其它章写SEV不算 (P0-3)")

    def test_negative_number_line_not_repro_step(self):
        rs = vr.validate(_report(repro="37 条消息未生成会话\n另有 5 个请求超时"))
        self.assertEqual(_status(rs, "复现步骤含编号操作"), "FAIL",
                         "数量行不应被当作编号步骤 (P2-4)")

    def test_normal_varied_repro_numbering(self):
        for repro in ["1. 操作A\n2. 操作B", "1）操作A", "(1) 操作A", "步骤1 操作A"]:
            with self.subTest(repro=repro):
                rs = vr.validate(_report(repro=repro))
                self.assertEqual(_status(rs, "复现步骤含编号操作"), "PASS")

    def test_negative_all_existing_checks_present(self):
        rs = vr.validate(_report())
        self.assertGreaterEqual(len(rs), 20, "门禁检查项应 >= 20 (P0-1 后)")

    def test_negative_hollow_deposition_fails(self):
        hollow = _report().replace("回归用例 TC-TEST-0001，存放用例管理系统，责任人 测试-甲", "用例一条")
        rs = vr.validate(hollow)
        self.assertEqual(_status(rs, "沉淀资产结构化"), "FAIL", "空壳沉淀应 FAIL (P1-3)")

    def test_normal_structured_deposition_passes(self):
        rs = vr.validate(_report())
        self.assertEqual(_status(rs, "沉淀资产结构化"), "PASS", "结构化沉淀应 PASS (P1-3)")

    # --- A2 mutation-driven coverage gaps (M04/M06/M12) ---
    def test_negative_pri4_out_of_range_fails(self):
        rs = vr.validate(_report(sevpri="SEV: SEV1 / PRI: P4"))
        self.assertEqual(_status(rs, "PRI 优先级已给出"), "FAIL",
                         "越界 P4 应 FAIL (mutation M04)")

    def test_negative_missing_regression_tier_fails(self):
        rpt = _report().replace("必测/建议测/抽测", "必测/建议测")
        rs = vr.validate(rpt)
        self.assertEqual(_status(rs, "回归范围三级分层齐全"), "FAIL",
                         "缺抽测层级应 FAIL (mutation M06)")

    def test_negative_deposition_missing_owner_fails(self):
        rpt = _report().replace("回归用例 TC-TEST-0001，存放用例管理系统，责任人 测试-甲",
                                "回归用例 TC-TEST-0001，存放用例管理系统")
        rs = vr.validate(rpt)
        self.assertEqual(_status(rs, "沉淀资产结构化"), "FAIL",
                         "有编号+位置但缺责任人应 FAIL (mutation M12)")


class TestMain(unittest.TestCase):
    def test_normal_exit0_on_sample(self):
        sample = _HERE.parent / "assets" / "examples" / "customer-service-sample-report.md"
        p = subprocess.run([sys.executable, str(_SCRIPT), str(sample)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, "样例应 exit 0")

    def test_normal_json_parseable(self):
        sample = _HERE.parent / "assets" / "examples" / "customer-service-sample-report.md"
        p = subprocess.run([sys.executable, str(_SCRIPT), str(sample), "--json"],
                           capture_output=True, text=True)
        data = json.loads(p.stdout)
        for key in ("total", "passed", "failed", "skipped", "results"):
            self.assertIn(key, data)

    def test_boundary_missing_file_exit2(self):
        p = subprocess.run([sys.executable, str(_SCRIPT), "/nonexistent/report.md"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("ERROR", p.stderr)

    def test_normal_write_back_idempotent(self):
        with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False, encoding="utf-8") as f:
            f.write(_report())
            path = f.name
        try:
            for _ in range(2):
                p = subprocess.run([sys.executable, str(_SCRIPT), path, "--write-back"],
                                   capture_output=True, text=True)
                self.assertIn(p.returncode, (0, 1))
            content = Path(path).read_text(encoding="utf-8")
            self.assertEqual(content.count("GATE-RECORD:START"), 1, "写回应幂等 (P1-5)")
            self.assertIn("门禁脚本版本", content)
            self.assertIn("机器自检执行时间", content)
        finally:
            Path(path).unlink(missing_ok=True)

    def test_negative_gbk_file_exit2_no_traceback(self):
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as f:
            f.write("## 问题现象\n中文GBK内容".encode("gbk"))
            path = f.name
        try:
            p = subprocess.run([sys.executable, str(_SCRIPT), path],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 2, "非UTF-8应 exit 2 (P2-2)")
            self.assertNotIn("Traceback", p.stderr, "不应泄漏堆栈 (P2-2)")
        finally:
            Path(path).unlink(missing_ok=True)

    def test_negative_failing_report_exit1(self):
        with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False, encoding="utf-8") as f:
            f.write(_report(sevpri="（空）"))  # SEV/PRI missing -> FAIL
            path = f.name
        try:
            p = subprocess.run([sys.executable, str(_SCRIPT), path],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 1, "门禁 FAIL 应 exit 1 阻断交付 (mutation M10)")
        finally:
            Path(path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
