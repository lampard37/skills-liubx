#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图片需求附件预处理（Python 3.8+ 标准库）。

职责：对 JPG/JPEG/PNG/GIF/WebP 需求截图做「格式识别 + 尺寸解析 + 清单登记」，
并明确分工：本脚本只负责接收、识别、登记与异常提示；图片内容的理解必须由
模型视觉能力或 OCR 完成，不得把图片当文本直接解析。

用法：
  python3 prepare_image.py <图片...> [--out manifest.json] [--json]

退出码：0 全部通过；1 存在失败；2 参数错误。
"""

import argparse
import hashlib
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inspect_input import IMAGE_FORMATS, detect_magic  # noqa: E402

SOF_MARKERS = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}


def image_size(data, fmt):
    """从文件头解析 (宽, 高)；无法解析返回 (None, None)。"""
    try:
        if fmt == "png" and len(data) >= 24 and data[12:16] == b"IHDR":
            return struct.unpack(">II", data[16:24])
        if fmt == "gif" and len(data) >= 10:
            return struct.unpack("<HH", data[6:10])
        if fmt == "jpg":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xD8, 0xD9):
                    i += 2
                    continue
                length = struct.unpack(">H", data[i + 2:i + 4])[0]
                if marker in SOF_MARKERS and length >= 7:
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return w, h
                i += 2 + length
                if i <= 2:
                    break
        if fmt == "webp" and len(data) >= 30:
            chunk = data[12:16]
            if chunk == b"VP8X":
                return (int.from_bytes(data[24:27], "little") + 1,
                        int.from_bytes(data[27:30], "little") + 1)
            if chunk == b"VP8 ":
                idx = data.find(b"\x9d\x01\x2a")
                if idx > 0 and idx + 7 <= len(data):
                    w = struct.unpack("<H", data[idx + 3:idx + 5])[0] & 0x3FFF
                    h = struct.unpack("<H", data[idx + 5:idx + 7])[0] & 0x3FFF
                    return w, h
            if chunk == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    except (struct.error, IndexError, ValueError):
        return None, None
    return None, None


def inspect_image(path):
    ext = os.path.splitext(path)[1].lower()
    rec = {
        "file": path, "ext": ext, "format": None, "width": None, "height": None,
        "size_bytes": None, "sha256": None, "errors": [], "warnings": [],
    }
    if ext not in IMAGE_FORMATS:
        rec["errors"].append("不支持的图片格式 %s；支持 .jpg/.jpeg/.png/.gif/.webp" % (ext or "(无扩展名)"))
        rec["passed"] = False
        return rec
    if not os.path.isfile(path):
        rec["errors"].append("文件不存在或路径不可读：%s" % path)
        rec["passed"] = False
        return rec
    rec["size_bytes"] = os.path.getsize(path)
    if rec["size_bytes"] == 0:
        rec["errors"].append("文件为空，请补充内容")
        rec["passed"] = False
        return rec

    detected, detail, fatal = detect_magic(path)
    if fatal:
        rec["errors"].append(fatal)
        rec["passed"] = False
        return rec
    if detail:
        rec["warnings"].append(detail)
    aliases = {".jpg": {"jpg", "jpeg"}, ".jpeg": {"jpg", "jpeg"}}
    expected = aliases.get(ext, {ext[1:]})
    if detected not in expected:
        rec["errors"].append("扩展名 %s 与内容（识别为 %s）不符，疑似伪造或损坏" % (ext, detected))
        rec["passed"] = False
        return rec
    rec["format"] = detected

    with open(path, "rb") as f:
        data = f.read()
    w, h = image_size(data, detected)
    rec["width"], rec["height"] = w, h
    if w is None or h is None:
        rec["warnings"].append("无法从文件头解析尺寸，图片可能损坏或为占位文件，请人工确认")
    rec["sha256"] = hashlib.sha256(data).hexdigest()
    rec["ocr_hint"] = (
        "优先使用模型视觉能力读取界面文案、状态与按钮；"
        "需精确文案/OCR 时再调用 OCR，结果须标注来源图片与行号/区域"
    )
    rec["passed"] = True
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description="图片需求附件预处理与清单登记")
    ap.add_argument("images", nargs="+", help="图片路径（可多个）")
    ap.add_argument("--out", help="清单输出路径（JSON）")
    ap.add_argument("--json", action="store_true", help="输出摘要 JSON")
    args = ap.parse_args(argv)

    records = [inspect_image(p) for p in args.images]
    manifest = {
        "passed": all(r["passed"] for r in records),
        "count": len(records),
        "note": "本清单只做接收/识别/登记；图片内容由模型视觉或 OCR 提取，不得当文本直接解析",
        "images": records,
    }
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        for r in records:
            size = ("%sx%s" % (r["width"], r["height"])) if r["width"] else "尺寸未知"
            print("[%s] %s | %s %s | %s 字节" % (
                "OK" if r["passed"] else "ERR", r["file"], r["format"] or "?", size, r["size_bytes"]))
            for w in r["warnings"]:
                print("  WARN " + w)
            for e in r["errors"]:
                print("  ERR  " + e)
        print("提示：%s" % manifest["note"])
    return 0 if manifest["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
