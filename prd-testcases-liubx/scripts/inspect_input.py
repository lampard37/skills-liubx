#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""输入文件类型识别与校验（Python 3.8+ 标准库）。

职责：在需求文件进入生成流程前，统一做「扩展名白名单 + 内容魔数 + 结构」三重校验，
输出可供 Skill 声明层与生成流程消费的识别报告，防止扩展名伪造与静默误读。

支持格式（顺序与 SKILL.md「输入方式」保持一致）：
  文字文档：.docx .pdf .txt .md
  图片：.jpg .jpeg .png .gif .webp
  OpenAPI：.json .yaml .yml

用法：
  python3 inspect_input.py <文件...> [--json]
  python3 inspect_input.py --list-formats [--json]

退出码：0 全部通过；1 存在校验失败；2 参数错误。
"""

import argparse
import json
import os
import sys
import zipfile

# 支持格式白名单——单一事实源为 SKILL.md「输入方式」，本常量必须与之一致。
DOC_FORMATS = [".docx", ".pdf", ".txt", ".md"]
IMAGE_FORMATS = [".jpg", ".jpeg", ".png", ".gif", ".webp"]
API_FORMATS = [".json", ".yaml", ".yml"]
SUPPORTED_EXTENSIONS = DOC_FORMATS + IMAGE_FORMATS + API_FORMATS

EXT_CATEGORY = {}
for _e in DOC_FORMATS:
    EXT_CATEGORY[_e] = "document"
for _e in IMAGE_FORMATS:
    EXT_CATEGORY[_e] = "image"
for _e in API_FORMATS:
    EXT_CATEGORY[_e] = "api_spec"

PIPELINE = {
    "document": "文本层提取 → 需求可测性评审 → 生成大纲",
    "image": "prepare_image.py 登记 → 视觉/OCR 提取文字 → 需求可测性评审 → 生成大纲",
    "api_spec": "parse_openapi.py → 接口清单 → api 规范 → 生成大纲",
}

MAGIC_SIGNATURES = [
    ("pdf", lambda h: h.startswith(b"%PDF-")),
    ("png", lambda h: h.startswith(b"\x89PNG\r\n\x1a\n")),
    ("jpg", lambda h: h.startswith(b"\xff\xd8\xff")),
    ("gif", lambda h: h.startswith((b"GIF87a", b"GIF89a"))),
    ("webp", lambda h: len(h) >= 12 and h[:4] == b"RIFF" and h[8:12] == b"WEBP"),
]


def _read_head(path, n=64):
    with open(path, "rb") as f:
        return f.read(n)


def _is_docx(path):
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
        return "word/document.xml" in names or "[Content_Types].xml" in names
    except (zipfile.BadZipFile, OSError):
        return False


def _looks_openapi(path):
    """仅识别顶层含 openapi / swagger 字段的 JSON/YAML，避免把普通 JSON 误当接口文档。"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        return False
    if text.lstrip().startswith(("{", "[")):
        try:
            obj = json.loads(text)
            return isinstance(obj, dict) and ("openapi" in obj or "swagger" in obj)
        except json.JSONDecodeError:
            return False
    # YAML：仅做宽松的结构嗅探，完整解析交给 parse_openapi.py
    for line in text.splitlines()[:80]:
        s = line.strip()
        if s.startswith("#") or not s:
            continue
        if s.startswith(("openapi:", '"openapi":', "'openapi':",
                         "swagger:", '"swagger":', "'swagger':")):
            return True
    return False


def detect_magic(path):
    """返回 (detected_type, detail, fatal_error)。detected_type 取值同扩展名去掉点。"""
    try:
        head = _read_head(path)
    except OSError as e:
        return None, "", "无法读取文件：%s" % e
    if not head:
        return None, "", "文件为空"

    for name, test in MAGIC_SIGNATURES:
        if test(head):
            return name, "", None
    if head.startswith(b"PK\x03\x04"):
        if _is_docx(path):
            return "docx", "", None
        return None, "", "ZIP 包内未找到 word/document.xml，非有效 docx"

    # 非二进制签名：按文本处理
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        return None, "", "非 UTF-8 编码，无法作为文本文档读取"

    if text.lstrip().startswith(("{", "[")):
        try:
            json.loads(text)
            return "json", "", None
        except json.JSONDecodeError as e:
            return None, "", "JSON 语法错误：%s" % e
    # YAML / 纯文本 / Markdown 无法仅凭魔数区分，交给扩展名 + 嗅探
    return "text", "", None


def _ext_matches(ext, detected):
    aliases = {".jpg": {"jpg", "jpeg"}, ".jpeg": {"jpg", "jpeg"}}
    if ext in aliases:
        return detected in aliases[ext]
    if ext == ".json":
        return detected == "json"
    if ext in (".yaml", ".yml"):
        return detected in ("text", "yaml")
    if ext in (".txt", ".md"):
        return detected == "text"
    return ext[1:] == detected


def inspect_file(path):
    ext = os.path.splitext(path)[1].lower()
    report = {
        "file": path,
        "ext": ext,
        "declared_category": EXT_CATEGORY.get(ext, "unsupported"),
        "exists": os.path.isfile(path),
        "size_bytes": None,
        "detected_type": None,
        "detected_category": None,
        "ext_matches_content": None,
        "openapi_detected": None,
        "pipeline": None,
        "errors": [],
        "warnings": [],
    }
    if not report["exists"]:
        report["errors"].append("文件不存在或路径不可读：%s" % path)
        report["passed"] = False
        return report
    report["size_bytes"] = os.path.getsize(path)
    if report["size_bytes"] == 0:
        report["errors"].append("文件为空，请补充内容")
        report["passed"] = False
        return report
    if ext not in SUPPORTED_EXTENSIONS:
        report["errors"].append(
            "不支持的格式 %s；支持 .docx/.pdf/.txt/.md/.jpg/.jpeg/.png/.gif/.webp/.json/.yaml/.yml"
            % (ext or "(无扩展名)")
        )
        report["passed"] = False
        return report

    detected, detail, fatal = detect_magic(path)
    if fatal:
        report["errors"].append(fatal)
        report["passed"] = False
        return report
    if detail:
        report["warnings"].append(detail)
    report["detected_type"] = detected
    report["ext_matches_content"] = _ext_matches(ext, detected)
    if not report["ext_matches_content"]:
        report["errors"].append(
            "扩展名 %s 与文件内容（识别为 %s）不符，疑似伪造扩展名或损坏文件"
            % (ext, detected)
        )
        report["passed"] = False
        return report

    if ext in API_FORMATS:
        report["openapi_detected"] = _looks_openapi(path)
        if not report["openapi_detected"]:
            report["errors"].append(
                "JSON/YAML 文件顶层未发现 openapi 或 swagger 字段，"
                "不是 OpenAPI 接口文档；结构化用例 JSON 属于输出产物，不能作为需求输入"
            )
            report["passed"] = False
            return report
        report["detected_category"] = "api_spec"
    else:
        report["detected_category"] = EXT_CATEGORY[ext]

    if ext in IMAGE_FORMATS:
        report["warnings"].append(
            "图片为视觉输入，脚本只做识别与登记；内容提取须由模型视觉能力或 OCR 完成，"
            "不得把图片当文本直接解析"
        )
    report["pipeline"] = PIPELINE[report["detected_category"]]
    report["passed"] = len(report["errors"]) == 0
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="输入文件类型识别与校验")
    ap.add_argument("files", nargs="*", help="待校验文件路径（可多个）")
    ap.add_argument("--json", action="store_true", help="输出 JSON 报告")
    ap.add_argument("--list-formats", action="store_true", help="仅输出支持的格式清单")
    args = ap.parse_args(argv)

    if args.list_formats:
        data = {"documents": DOC_FORMATS, "images": IMAGE_FORMATS,
                "api_specs": API_FORMATS, "all": SUPPORTED_EXTENSIONS}
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            for k, v in data.items():
                print("%s: %s" % (k, " ".join(v)))
        return 0

    if not args.files:
        ap.error("至少提供一个文件路径，或使用 --list-formats")

    reports = [inspect_file(p) for p in args.files]
    passed = all(r["passed"] for r in reports)
    if args.json:
        print(json.dumps({"passed": passed, "files": reports}, ensure_ascii=False, indent=2))
    else:
        for r in reports:
            print("[%s] %s | 扩展名=%s 识别=%s" % (
                "OK" if r["passed"] else "ERR", r["file"], r["ext"], r["detected_type"]))
            for w in r["warnings"]:
                print("  WARN " + w)
            for e in r["errors"]:
                print("  ERR  " + e)
            if r["pipeline"]:
                print("  → " + r["pipeline"])
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
