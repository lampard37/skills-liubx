#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""输入格式扩展自动化测试（Python 3.8+ 标准库 unittest）。

覆盖：声明层与实现层格式清单一致性、魔数识别、伪造扩展名拦截、
      OpenAPI JSON/YAML 解析、图片清单、异常提示、golden 回归。
运行：python3 -m unittest discover -s tests -v
"""

import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
EXAMPLES = os.path.join(ROOT, "examples")
SKILL = os.path.join(ROOT, "SKILL.md")


def run(script, *args):
    cmd = [sys.executable, os.path.join(SCRIPTS, script)] + list(args)
    return subprocess.run(cmd, text=True, capture_output=True)


def load_module(name):
    path = os.path.join(SCRIPTS, name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def declared_formats():
    """从 SKILL.md「支持格式」行提取声明的扩展名，作为一致性断言基准。"""
    with open(SKILL, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"\*\*支持格式\*\*[：:]([^\n]+)", text)
    if not m:
        raise AssertionError("SKILL.md 缺少「支持格式」声明")
    return sorted(set("." + x.lower() for x in re.findall(r"\.([A-Za-z0-9]+)", m.group(1))))


class ParityTests(unittest.TestCase):
    """声明层（SKILL.md）与实现层（inspect_input.py）必须逐项一致。"""

    def test_declared_formats_match_script_whitelist(self):
        inspect = load_module("inspect_input")
        declared = declared_formats()
        self.assertTrue(declared, "声明格式为空")
        self.assertEqual(declared, sorted(set(inspect.SUPPORTED_EXTENSIONS)),
                         "SKILL.md 声明的格式与 inspect_input.py 白名单不一致")

    def test_list_formats_cli(self):
        p = run("inspect_input.py", "--list-formats", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(set(d["all"]), set(declared_formats()))
        self.assertEqual(len(d["documents"]), 4)
        self.assertEqual(len(d["images"]), 5)
        self.assertEqual(len(d["api_specs"]), 3)

    def test_spec_document_exists_and_references_single_source(self):
        spec = os.path.join(ROOT, "references", "input-formats-standard.md")
        self.assertTrue(os.path.isfile(spec))
        with open(spec, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("SKILL.md", text)
        self.assertIn("唯一权威", text)


class FileTypeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def w(self, name, data, mode="wb"):
        p = os.path.join(self.d, name)
        with open(p, mode) as f:
            f.write(data)
        return p

    def make_all_supported(self):
        files = {}
        files["pdf"] = self.w("req.pdf", b"%PDF-1.4\n%%EOF\n")
        files["txt"] = self.w("req.txt", "# 需求\n登录。\n".encode("utf-8"))
        files["md"] = self.w("req.md", "# 需求\n".encode("utf-8"))
        docx = os.path.join(self.d, "req.docx")
        with zipfile.ZipFile(docx, "w") as z:
            z.writestr("word/document.xml", "<w/>")
        files["docx"] = docx
        files["jpg"] = self.w("s.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 40)
        files["jpeg"] = self.w("s.jpeg", b"\xff\xd8\xff\xe0" + b"\x00" * 40)
        files["png"] = self.w("s.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)
        files["gif"] = self.w("s.gif", b"GIF89a" + b"\x00" * 40)
        files["webp"] = self.w("s.webp", b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 40)
        oa = {"openapi": "3.0.0", "info": {"title": "T", "version": "1"}, "paths": {}}
        files["json"] = self.w("api.json", json.dumps(oa).encode("utf-8"))
        files["yaml"] = self.w("api.yaml", b'openapi: 3.0.0\ninfo:\n  title: T\npaths: {}\n')
        files["yml"] = self.w("api.yml", b'openapi: 3.0.0\ninfo:\n  title: T\npaths: {}\n')
        return files

    def test_all_supported_formats_recognized(self):
        files = self.make_all_supported()
        p = run("inspect_input.py", "--json", *files.values())
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertTrue(d["passed"])
        self.assertEqual(len(d["files"]), len(files))

    def test_spoofed_extension_rejected(self):
        p = self.w("fake.png", b"plain text, not an image")
        r = run("inspect_input.py", "--json", p)
        self.assertEqual(r.returncode, 1)
        d = json.loads(r.stdout)
        self.assertFalse(d["files"][0]["passed"])
        self.assertIn("不符", d["files"][0]["errors"][0])

    def test_unsupported_extension_rejected(self):
        p = self.w("s.bmp", b"BM" + b"\x00" * 40)
        r = run("inspect_input.py", "--json", p)
        self.assertEqual(r.returncode, 1)
        d = json.loads(r.stdout)
        self.assertIn("不支持", d["files"][0]["errors"][0])

    def test_non_openapi_json_rejected(self):
        p = self.w("cases.json", b'{"suite":{"name":"x"}}')
        r = run("inspect_input.py", "--json", p)
        self.assertEqual(r.returncode, 1)
        d = json.loads(r.stdout)
        self.assertIn("OpenAPI", d["files"][0]["errors"][0])

    def test_empty_file_rejected(self):
        p = self.w("empty.pdf", b"")
        r = run("inspect_input.py", "--json", p)
        self.assertEqual(r.returncode, 1)
        d = json.loads(r.stdout)
        self.assertIn("为空", d["files"][0]["errors"][0])


OPENAPI_YAML = """openapi: 3.0.3
info:
  title: 会话服务
  version: 1.0.0
paths:
  /sessions:
    post:
      summary: 发起会话
      operationId: createSession
      parameters:
        - name: X-Channel
          in: header
          required: true
          schema:
            type: string
            enum: [online, whatsapp]
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
      responses:
        '201':
          description: 创建成功
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Session'
        '400':
          description: 参数错误
      security:
        - bearerAuth: []
components:
  schemas:
    Session:
      type: object
"""


class OpenApiParseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_yaml_parse_extracts_dimensions(self):
        src = os.path.join(self.d, "api.yaml")
        with open(src, "w", encoding="utf-8") as f:
            f.write(OPENAPI_YAML)
        out = os.path.join(self.d, "out.json")
        md = os.path.join(self.d, "out.md")
        p = run("parse_openapi.py", src, "--out-json", out, "--out-md", md, "--json")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        s = json.loads(p.stdout)
        self.assertEqual(s["format"], "yaml")
        self.assertEqual(s["interfaces"], 1)
        self.assertEqual(s["parameters"], 2)
        self.assertEqual(s["responses"], 2)
        with open(out, encoding="utf-8") as f:
            d = json.load(f)
        iface = d["interfaces"][0]
        self.assertEqual(iface["method"], "POST")
        self.assertEqual(iface["path"], "/sessions")
        params = {x["name"]: x for x in iface["parameters"]}
        self.assertTrue(params["X-Channel"]["required"])
        self.assertEqual(params["X-Channel"]["enum"], ["online", "whatsapp"])
        self.assertEqual(params["limit"]["minimum"], 1)
        self.assertEqual(params["limit"]["maximum"], 100)
        self.assertEqual(iface["responses"][0]["schema"]["ref"], "#/components/schemas/Session")
        self.assertEqual(d["schemas"], ["Session"])
        self.assertTrue(os.path.isfile(md))

    def test_json_parse(self):
        src = os.path.join(self.d, "api.json")
        doc = {"openapi": "3.0.0", "info": {"title": "工单", "version": "1"},
               "paths": {"/tickets/{id}": {"get": {
                   "parameters": [{"name": "id", "in": "path", "required": True,
                                   "schema": {"type": "string"}}],
                   "responses": {"200": {"description": "ok"}, "404": {"description": "nf"}}}}}}
        with open(src, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        p = run("parse_openapi.py", src, "--json")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        s = json.loads(p.stdout)
        self.assertEqual(s["format"], "json")
        self.assertEqual(s["interfaces"], 1)
        self.assertEqual(s["parameters"], 1)
        self.assertEqual(s["responses"], 2)

    def test_non_openapi_rejected(self):
        src = os.path.join(self.d, "bad.json")
        with open(src, "w", encoding="utf-8") as f:
            f.write('{"foo": 1}')
        p = run("parse_openapi.py", src, "--json")
        self.assertEqual(p.returncode, 1)
        self.assertIn("openapi", json.loads(p.stdout)["error"])

    def test_bad_yaml_indent_rejected(self):
        src = os.path.join(self.d, "bad.yaml")
        with open(src, "w", encoding="utf-8") as f:
            f.write('openapi: 3.0.0\n  bad: indent\npaths: {}\n')
        p = run("parse_openapi.py", src, "--json")
        self.assertEqual(p.returncode, 1)


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def w(self, name, data):
        p = os.path.join(self.d, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_manifest_with_sizes(self):
        files = [
            self.w("s.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" +
                   struct.pack(">II", 800, 600) + b"\x00" * 20),
            self.w("s.gif", b"GIF89a" + struct.pack("<HH", 320, 240) + b"\x00" * 20),
            self.w("s.jpg", b"\xff\xd8\xff\xc0" + struct.pack(">H", 17) + b"\x08" +
                   struct.pack(">HH", 600, 800) + b"\x00" * 20),
            self.w("s.webp", b"RIFF" + struct.pack("<I", 40) + b"WEBPVP8X" +
                   struct.pack("<I", 10) + b"\x00" + b"\x00\x00\x00" +
                   (799).to_bytes(3, "little") + (599).to_bytes(3, "little") + b"\x00" * 10),
        ]
        out = os.path.join(self.d, "m.json")
        p = run("prepare_image.py", "--json", "--out", out, *files)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertTrue(d["passed"])
        self.assertEqual(d["count"], 4)
        for r in d["images"]:
            self.assertIsNotNone(r["width"])
            self.assertEqual(len(r["sha256"]), 64)
            self.assertIn("视觉", r["ocr_hint"])
        self.assertTrue(os.path.isfile(out))

    def test_spoofed_image_rejected(self):
        p = self.w("fake.png", b"plain text")
        r = run("prepare_image.py", "--json", p)
        self.assertEqual(r.returncode, 1)
        self.assertIn("不符", json.loads(r.stdout)["images"][0]["errors"][0])

    def test_unsupported_image_rejected(self):
        p = self.w("s.bmp", b"BM" + b"\x00" * 40)
        r = run("prepare_image.py", "--json", p)
        self.assertEqual(r.returncode, 1)
        self.assertIn("不支持", json.loads(r.stdout)["images"][0]["errors"][0])


class RegressionTests(unittest.TestCase):
    def test_golden_outlines_still_valid(self):
        names = ["golden-case-login.outline.md", "golden-case-api-perf.outline.md",
                 "golden-case-regression.outline.md", "golden-case-layered.outline.md"]
        for n in names:
            p = run("validate_outline.py", os.path.join(EXAMPLES, n))
            self.assertEqual(p.returncode, 0, n + "\n" + p.stdout)

    def test_new_scripts_help(self):
        for s in ["inspect_input.py", "parse_openapi.py", "prepare_image.py"]:
            p = run(s, "--help")
            self.assertEqual(p.returncode, 0, s + "\n" + p.stderr)


if __name__ == "__main__":
    unittest.main()
