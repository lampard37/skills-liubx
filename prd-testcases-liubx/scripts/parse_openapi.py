#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenAPI(JSON/YAML) → 接口清单（Python 3.8+ 标准库）。

把 OpenAPI/Swagger 文档解析成结构化的接口清单，供 api-testcases-standard.md
的「请求与参数 / 响应与错误码 / 鉴权与权限 / 幂等与并发」四个维度直接消费。
JSON 用标准库 json；YAML 用内置最小子集解析器（覆盖 OpenAPI 常见写法），
不依赖 PyYAML；无法解析的写法明确报错，不静默产出空清单。

用法：
  python3 parse_openapi.py <spec.json|spec.yaml|spec.yml> [--out-json PATH] [--out-md PATH] [--json]

退出码：0 成功；1 解析失败；2 参数错误。
"""

import argparse
import json
import os
import re
import sys

HTTP_METHODS = ["get", "post", "put", "patch", "delete", "head", "options", "trace"]


# ------------------------------ YAML 最小子集 ------------------------------

def _strip_comment(s):
    """去掉行尾注释（不处理引号内 #，OpenAPI 常见写法足够）。"""
    quote = None
    for i, ch in enumerate(s):
        if ch in ("'", '"'):
            if quote == ch:
                quote = None
            elif quote is None:
                quote = ch
        elif ch == "#" and quote is None and (i == 0 or s[i - 1].isspace()):
            return s[:i]
    return s


def _yaml_lines(text):
    out = []
    for raw in text.splitlines():
        if raw.strip().startswith("#"):
            continue
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        if "\t" in line[:len(line) - len(line.lstrip())]:
            raise ValueError("YAML 缩进不接受 Tab，请改用空格")
        indent = len(line) - len(line.lstrip(" "))
        out.append((indent, line.strip()))
    return out


def _split_kv(s):
    """返回 (key, value_str)，识别冒号+空格或行尾冒号，忽略引号内的冒号。"""
    quote = None
    for i, ch in enumerate(s):
        if ch in ("'", '"'):
            if quote == ch:
                quote = None
            elif quote is None:
                quote = ch
        elif ch == ":" and quote is None and (i + 1 == len(s) or s[i + 1].isspace()):
            return s[:i].strip().strip("'\""), s[i + 1:].strip()
    raise ValueError("无法解析的 YAML 映射行：%s" % s)


def _scalar(s):
    s = s.strip()
    if s == "":
        return ""
    if s in ("null", "Null", "NULL", "~"):
        return None
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1]
    if s == "{}":
        return {}
    if s == "[]":
        return []
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_scalar(x) for x in inner.split(",")] if inner else []
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
        obj = {}
        if inner:
            for part in inner.split(","):
                k, v = _split_kv(part.strip())
                obj[k] = _scalar(v)
        return obj
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def _parse_block(lines, idx, indent):
    """递归解析同一缩进层级的块，返回 (value, next_idx)。"""
    if idx >= len(lines):
        return None, idx
    cur = lines[idx][0]
    is_list = lines[idx][1].startswith("- ") or lines[idx][1] == "-"

    if is_list:
        result = []
        while idx < len(lines) and lines[idx][0] == cur:
            text = lines[idx][1]
            if not (text.startswith("- ") or text == "-"):
                break
            body = text[2:].strip() if text.startswith("- ") else ""
            idx += 1
            if not body:
                if idx < len(lines) and lines[idx][0] > cur:
                    val, idx = _parse_block(lines, idx, lines[idx][0])
                else:
                    val = None
                result.append(val)
                continue
            if ":" in body and not body.startswith(("'", '"')):
                k, v = _split_kv(body)
                item = {}
                if v == "" or v in ("|", ">"):
                    if idx < len(lines) and lines[idx][0] > cur:
                        val, idx = _parse_block(lines, idx, lines[idx][0])
                    else:
                        val = "" if v in ("|", ">") else {}
                    item[k] = val
                else:
                    item[k] = _scalar(v)
                # 同一列表项的后续字段：缩进大于 cur 且不是新列表项
                while idx < len(lines) and lines[idx][0] > cur and not (
                        lines[idx][1].startswith("- ") or lines[idx][1] == "-"):
                    k2, v2 = _split_kv(lines[idx][1])
                    idx += 1
                    if v2 == "" or v2 in ("|", ">"):
                        if idx < len(lines) and lines[idx][0] > lines[idx - 1][0]:
                            val2, idx = _parse_block(lines, idx, lines[idx][0])
                        elif idx < len(lines) and lines[idx][0] > cur:
                            val2, idx = _parse_block(lines, idx, lines[idx][0])
                        else:
                            val2 = "" if v2 in ("|", ">") else {}
                        item[k2] = val2
                    else:
                        item[k2] = _scalar(v2)
                result.append(item)
            else:
                result.append(_scalar(body))
        return result, idx

    result = {}
    while idx < len(lines) and lines[idx][0] == cur:
        text = lines[idx][1]
        if text.startswith("- ") or text == "-":
            break
        k, v = _split_kv(text)
        idx += 1
        if v == "" or v in ("|", ">"):
            if idx < len(lines) and lines[idx][0] > cur:
                val, idx = _parse_block(lines, idx, lines[idx][0])
            else:
                val = "" if v in ("|", ">") else {}
            result[k] = val
        else:
            result[k] = _scalar(v)
    return result, idx


def parse_yaml(text):
    lines = _yaml_lines(text)
    if not lines:
        raise ValueError("YAML 文件为空")
    obj, idx = _parse_block(lines, 0, lines[0][0])
    if idx != len(lines):
        raise ValueError("YAML 缩进结构无法解析（第 %d 行附近）" % (idx + 1))
    if not isinstance(obj, dict):
        raise ValueError("OpenAPI 文档顶层必须是映射对象")
    return obj


def load_spec(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        try:
            return json.loads(text), "json"
        except json.JSONDecodeError as e:
            raise ValueError("JSON 语法错误：%s" % e)
    return parse_yaml(text), "yaml"


# ------------------------------ 接口清单提取 ------------------------------

def _schema_info(schema):
    if not isinstance(schema, dict):
        return {}
    info = {}
    for key in ("type", "format", "enum", "minimum", "maximum", "minLength", "maxLength", "pattern"):
        if key in schema:
            info[key] = schema[key]
    if "$ref" in schema:
        info["ref"] = schema["$ref"]
    return info


def extract_interfaces(doc):
    warnings = []
    if not isinstance(doc, dict):
        raise ValueError("OpenAPI 文档顶层必须是映射对象")
    if "openapi" not in doc and "swagger" not in doc:
        raise ValueError("顶层缺少 openapi 或 swagger 字段，不是 OpenAPI 文档")
    paths = doc.get("paths")
    if not isinstance(paths, dict):
        raise ValueError("缺少 paths 映射，无法提取接口")
    if not paths:
        warnings.append("paths 为空，无接口可提取")

    interfaces = []
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            warnings.append("路径 %s 的定义不是映射对象，已跳过" % path)
            continue
        common_params = path_item.get("parameters", []) or []
        for method in HTTP_METHODS:
            if method not in path_item:
                continue
            op = path_item[method] or {}
            if not isinstance(op, dict):
                warnings.append("%s %s 的操作定义不是映射对象，已跳过" % (method.upper(), path))
                continue
            params = []
            for p in list(common_params) + list(op.get("parameters", []) or []):
                if not isinstance(p, dict):
                    continue
                sc = p.get("schema") if isinstance(p.get("schema"), dict) else {}
                info = _schema_info(sc or p)
                params.append({
                    "name": p.get("name", ""),
                    "in": p.get("in", ""),
                    "required": bool(p.get("required", False)),
                    "description": p.get("description", ""),
                    **info,
                })
            responses = []
            for code, resp in (op.get("responses") or {}).items():
                resp = resp if isinstance(resp, dict) else {}
                content = resp.get("content") or {}
                schema = {}
                for ctype, cval in content.items():
                    if isinstance(cval, dict) and isinstance(cval.get("schema"), dict):
                        schema = cval["schema"]
                        break
                responses.append({
                    "code": str(code),
                    "description": resp.get("description", ""),
                    "schema": _schema_info(schema),
                })
            interfaces.append({
                "method": method.upper(),
                "path": path,
                "operationId": op.get("operationId", ""),
                "summary": op.get("summary", ""),
                "tags": op.get("tags", []) or [],
                "parameters": params,
                "responses": responses,
                "security": op.get("security", doc.get("security")),
                "deprecated": bool(op.get("deprecated", False)),
            })
    schemas = sorted((doc.get("components") or {}).get("schemas", {}).keys()) \
        if isinstance(doc.get("components"), dict) else []
    return {
        "openapi": doc.get("openapi", doc.get("swagger", "")),
        "info": doc.get("info", {}),
        "servers": doc.get("servers", []),
        "interfaces": interfaces,
        "schemas": schemas,
        "warnings": warnings,
    }


def to_markdown(result):
    lines = ["# OpenAPI 接口清单", ""]
    info = result.get("info") or {}
    lines.append("- 规范版本：%s" % result.get("openapi", ""))
    lines.append("- 标题：%s" % info.get("title", ""))
    lines.append("- 接口数：%d" % len(result["interfaces"]))
    lines.append("- 数据模型：%s" % (", ".join(result["schemas"]) or "无"))
    lines.append("")
    for iface in result["interfaces"]:
        lines.append("## %s %s" % (iface["method"], iface["path"]))
        if iface.get("summary"):
            lines.append("- 摘要：%s" % iface["summary"])
        if iface.get("operationId"):
            lines.append("- operationId：%s" % iface["operationId"])
        if iface.get("security"):
            lines.append("- 鉴权要求：见 security（需覆盖未带/无效/过期三态）")
        lines.append("- 参数：")
        if iface["parameters"]:
            for p in iface["parameters"]:
                bits = ["%s(%s)" % (p.get("name", ""), p.get("in", "") or "未知位置")]
                if p.get("required"):
                    bits.append("必填")
                for k in ("type", "format", "enum", "minimum", "maximum", "minLength", "maxLength", "ref"):
                    if k in p:
                        bits.append("%s=%s" % (k, p[k]))
                lines.append("  - %s" % "，".join(bits))
        else:
            lines.append("  - 无")
        lines.append("- 响应：")
        for r in iface["responses"]:
            detail = "，".join("%s=%s" % (k, v) for k, v in r["schema"].items())
            lines.append("  - %s %s%s" % (
                r["code"], r.get("description", ""), "（%s）" % detail if detail else ""))
        lines.append("")
    if result["warnings"]:
        lines.append("## 解析告警")
        for w in result["warnings"]:
            lines.append("- %s" % w)
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="OpenAPI(JSON/YAML) 解析为接口清单")
    ap.add_argument("spec", help="OpenAPI .json/.yaml/.yml 文件路径")
    ap.add_argument("--out-json", help="接口清单 JSON 输出路径")
    ap.add_argument("--out-md", help="接口清单 Markdown 输出路径")
    ap.add_argument("--json", action="store_true", help="输出解析摘要 JSON")
    args = ap.parse_args(argv)

    try:
        doc, fmt = load_spec(args.spec)
        result = extract_interfaces(doc)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        msg = "解析失败：%s" % e
        if args.json:
            print(json.dumps({"passed": False, "error": msg}, ensure_ascii=False))
        else:
            print("ERR " + msg)
        return 1

    if args.out_json:
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    if args.out_md:
        with open(args.out_md, "w", encoding="utf-8") as f:
            f.write(to_markdown(result))

    summary = {
        "passed": True,
        "source": args.spec,
        "format": fmt,
        "interfaces": len(result["interfaces"]),
        "parameters": sum(len(i["parameters"]) for i in result["interfaces"]),
        "responses": sum(len(i["responses"]) for i in result["interfaces"]),
        "warnings": result["warnings"],
        "out_json": args.out_json,
        "out_md": args.out_md,
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print("OK  %s（%s）→ %d 接口 / %d 参数 / %d 响应" % (
            args.spec, fmt, summary["interfaces"], summary["parameters"], summary["responses"]))
        for w in result["warnings"]:
            print("WARN " + w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
