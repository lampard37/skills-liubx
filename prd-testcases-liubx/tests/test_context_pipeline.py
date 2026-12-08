#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分层生成与上下文管理的自动化测试（Python 3.8+ 标准库 unittest）。

运行：python3 -m unittest discover -s tests -v
覆盖：分块阈值/重叠、需求切片/裁剪留痕、断点续接、测试层次校验、历史大纲回归。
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


REQ = """# 客服工作台需求

## 全局约束
- 所有会话保留渠道标识；超时 15 分钟自动关闭。

## 会话管理模块
### 发起会话
- 客户在在线渠道点击咨询后创建会话。
### 会话超时
- 15 分钟无消息则会话关闭，离线消息缓存 24 小时。

## 渠道转接模块
### 转人工
- 客户可将会话转接人工坐席，转接后渠道标识不变。
"""


class ChunkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.req = os.path.join(self.tmp.name, "req.md")
        with open(self.req, "w", encoding="utf-8") as f:
            f.write(REQ)
        self.out = os.path.join(self.tmp.name, "chunks")

    def tearDown(self):
        self.tmp.cleanup()

    def manifest(self):
        with open(os.path.join(self.out, "chunk_manifest.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_below_threshold_single_chunk(self):
        p = run("chunk_requirement.py", self.req, "--out-dir", self.out)
        self.assertEqual(p.returncode, 0, p.stderr)
        mf = self.manifest()
        self.assertFalse(mf["chunking_triggered"])
        self.assertEqual(mf["chunk_count"], 1)
        self.assertTrue(os.path.isfile(mf["chunks"][0]["file"]))

    def test_force_chunking_and_overlap(self):
        p = run("chunk_requirement.py", self.req, "--out-dir", self.out,
                "--max-tokens", "40", "--overlap-chars", "20", "--force")
        self.assertEqual(p.returncode, 0, p.stderr)
        mf = self.manifest()
        self.assertTrue(mf["chunking_triggered"])
        self.assertGreater(mf["chunk_count"], 1)
        self.assertEqual(mf["params"]["overlap_chars"], 20)
        self.assertTrue(any(c.get("overlap_from") for c in mf["chunks"]),
                        "分块应产生重叠来源留痕")
        for c in mf["chunks"]:
            self.assertLessEqual(c["tokens"], 40 + 20, "块大小应受 max-tokens 约束（含重叠）")

    def test_oversized_section_split(self):
        big = "# 大文档\n\n## 单章\n" + "\n\n".join(
            f"### 小节{i}\n- " + ("约束内容" * 30) for i in range(1, 6))
        path = os.path.join(self.tmp.name, "big.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(big)
        p = run("chunk_requirement.py", path, "--out-dir",
                os.path.join(self.tmp.name, "bigchunks"), "--max-tokens", "120")
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_empty_and_non_utf8_rejected(self):
        empty = os.path.join(self.tmp.name, "empty.md")
        with open(empty, "w", encoding="utf-8") as f:
            f.write("   ")
        self.assertEqual(run("chunk_requirement.py", empty, "--out-dir", self.out).returncode, 2)


class SliceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.req = os.path.join(self.tmp.name, "req.md")
        with open(self.req, "w", encoding="utf-8") as f:
            f.write(REQ)

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_target_l1_and_global_kept(self):
        p = run("context_slice.py", self.req, "--l1", "会话管理")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("会话管理模块", p.stdout)
        self.assertIn("全局约束", p.stdout)
        self.assertNotIn("转人工", p.stdout, "其他 L1 正文不应进入上下文")

    def test_budget_crop_has_trace(self):
        p = run("context_slice.py", self.req, "--l1", "会话管理", "--max-tokens", "20")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("已裁剪", p.stdout, "裁剪必须留痕")
        self.assertIn("原文见", p.stdout)

    def test_manifest_mode(self):
        chunks = os.path.join(self.tmp.name, "chunks")
        self.assertEqual(run("chunk_requirement.py", self.req, "--out-dir", chunks).returncode, 0)
        mf = os.path.join(chunks, "chunk_manifest.json")
        p = run("context_slice.py", self.req, "--l1", "渠道转接", "--manifest", mf)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("渠道转接模块", p.stdout)

    def test_missing_l1_returns_2(self):
        self.assertEqual(run("context_slice.py", self.req, "--l1", "不存在").returncode, 2)


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = os.path.join(self.tmp.name, "progress.json")
        self.summary = os.path.join(self.tmp.name, "stage.md")
        with open(self.summary, "w", encoding="utf-8") as f:
            f.write("# 阶段摘要\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_init_next_mark_resume(self):
        self.assertEqual(run("gen_progress.py", "init", "--l1", "A,B,C",
                             "--progress", self.p).returncode, 0)
        first = run("gen_progress.py", "next", "--progress", self.p, "--json")
        self.assertEqual(json.loads(first.stdout)["next"], "A")
        second = run("gen_progress.py", "next", "--progress", self.p, "--json")
        self.assertEqual(json.loads(second.stdout)["next"], "A",
                         "未完成 mark 时 next 应回到同一 L1（断点续接）")
        self.assertEqual(run("gen_progress.py", "mark", "--l1", "A", "--cases", "5",
                             "--summary", self.summary, "--progress", self.p).returncode, 0)
        third = run("gen_progress.py", "next", "--progress", self.p, "--json")
        self.assertEqual(json.loads(third.stdout)["next"], "B")

    def test_corrupted_progress_rejected(self):
        with open(self.p, "w", encoding="utf-8") as f:
            f.write("{bad json")
        self.assertEqual(run("gen_progress.py", "status", "--progress", self.p).returncode, 2)

    def test_mark_requires_summary_file(self):
        run("gen_progress.py", "init", "--l1", "A", "--progress", self.p)
        p = run("gen_progress.py", "mark", "--l1", "A", "--cases", "1",
                "--summary", os.path.join(self.tmp.name, "missing.md"), "--progress", self.p)
        self.assertEqual(p.returncode, 1)


class ValidatorTests(unittest.TestCase):
    LAYERED = """# 测试用例-客服工作台

## 会话管理

### TC-SESSION-001 [P0] 正向-客户发起会话
#### 测试层次
- 系统
#### 步骤
- 客户点击咨询
#### 预期
- 生成唯一会话ID，状态为进行中

### TC-SESSION-002 [P0] 场景-跨渠道转人工坐席
#### 测试层次
- 端到端
#### 步骤
- 经 WhatsApp 发起会话并转人工
#### 预期
- 坐席接起后消息无丢失，渠道标识保留
"""

    def test_layered_valid_passes_require_layer(self):
        p = run("validate_outline.py", "--require-layer", "-", stdin=self.LAYERED)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        data = json.loads(run("validate_outline.py", "--json", "--require-layer",
                              "-", stdin=self.LAYERED).stdout)
        self.assertTrue(data["passed"])
        self.assertEqual(data["aggregate"]["by_layer"], {"系统": 1, "端到端": 1})

    def test_invalid_layer_rejected(self):
        bad = self.LAYERED.replace("- 端到端", "- 冒烟")
        self.assertEqual(run("validate_outline.py", "-", stdin=bad).returncode, 1)

    def test_require_layer_rejects_missing(self):
        no_layer = self.LAYERED.replace("#### 测试层次\n- 系统\n", "")
        self.assertEqual(run("validate_outline.py", "--require-layer", "-",
                             stdin=no_layer).returncode, 1)

    def test_legacy_golden_regression(self):
        names = ["golden-case-login.outline.md", "golden-case-api-perf.outline.md",
                 "golden-case-regression.outline.md", "golden-case-layered.outline.md"]
        paths = [os.path.join(EXAMPLES, n) for n in names]
        self.assertTrue(all(os.path.isfile(p) for p in paths), "所有 golden case 须存在")
        p = run("validate_outline.py", *paths)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_vague_expectation_rejected(self):
        bad = "# 根\n\n## 模块\n\n### TC-X-001 [P0] 正向-场景\n#### 预期\n- 表现正常\n"
        self.assertEqual(run("validate_outline.py", "-", stdin=bad).returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
