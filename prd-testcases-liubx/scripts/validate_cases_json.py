#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_cases_json.py —— 结构化用例 JSON 的 schema 执行校验。

用途（对应此前评估「断言可执行验证（无）」缺口）：cases.schema.json 此前只是
一份定义，没有任何校验器真正执行它。本脚本用标准库实现 JSON Schema draft-07
的子集校验，覆盖该文件实际用到的约束：type / required / properties / items /
enum / pattern / minItems。

用法：
    python validate_cases_json.py <cases.json> [--schema references/cases.schema.json] \
        [--outline <大纲.md>] [--json]

退出码：0 通过；1 校验错误；2 用法/文件错误。
依赖：Python 3.8+，仅标准库。
"""

import argparse
import json
import re
import sys


def _type_ok(value, typ):
    return {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "boolean": lambda v: isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    }.get(typ, lambda v: True)(value)


def validate_instance(inst, schema, path="$", errors=None):
    if errors is None:
        errors = []
    typ = schema.get("type")
    if typ and not _type_ok(inst, typ):
        errors.append(f"{path}: 类型应为 {typ}，实际 {type(inst).__name__}")
        return errors
    if "enum" in schema and inst not in schema["enum"]:
        errors.append(f"{path}: 值 {inst!r} 不在枚举 {schema['enum']}")
    if "pattern" in schema and isinstance(inst, str):
        if not re.search(schema["pattern"], inst):
            errors.append(f"{path}: 值 {inst!r} 不匹配模式 {schema['pattern']}")
    if isinstance(inst, dict):
        for req in schema.get("required", []):
            if req not in inst:
                errors.append(f"{path}: 缺必填字段 {req}")
        for key, sub in schema.get("properties", {}).items():
            if key in inst:
                validate_instance(inst[key], sub, f"{path}.{key}", errors)
    if isinstance(inst, list):
        min_items = schema.get("minItems", 0)
        if len(inst) < min_items:
            errors.append(f"{path}: 数组长度 {len(inst)} < minItems {min_items}")
        item_schema = schema.get("items")
        if item_schema:
            for i, item in enumerate(inst):
                validate_instance(item, item_schema, f"{path}[{i}]", errors)
    return errors


def validate(data_path, schema_path, outline_path=None):
    with open(schema_path, 'r', encoding='utf-8') as f:
        schema = json.load(f)
    with open(data_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    errors = validate_instance(data, schema)

    metrics = {"cases": len(data.get("cases", [])) if isinstance(data, dict) else 0,
               "errors": len(errors)}
    if outline_path:
        import re as _re
        with open(outline_path, 'r', encoding='utf-8') as f:
            ol = f.read()
        ol_ids = set(_re.findall(r'^(TC-[A-Z0-9]+-\d{3})', ol, _re.M))
        json_ids = set()
        if isinstance(data, dict):
            for c in data.get("cases", []):
                if isinstance(c, dict) and c.get("id"):
                    json_ids.add(_re.sub(r'@v\d+$', '', c["id"]))
        only_ol, only_json = sorted(ol_ids - json_ids), sorted(json_ids - ol_ids)
        if only_ol:
            errors.append(f"大纲有、JSON 无的用例ID：{only_ol[:10]}")
        if only_json:
            errors.append(f"JSON 有、大纲无的用例ID：{only_json[:10]}")
        metrics["outline_only"] = only_ol
        metrics["json_only"] = only_json

    return {"passed": not errors, "errors": errors, "metrics": metrics}


def main():
    ap = argparse.ArgumentParser(description="结构化用例 JSON schema 执行校验")
    ap.add_argument("cases")
    ap.add_argument("--schema", default="references/cases.schema.json")
    ap.add_argument("--outline")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        r = validate(args.cases, args.schema, args.outline)
    except FileNotFoundError as exc:
        print(f"找不到文件：{exc}", file=sys.stderr)
        return 2
    except (json.JSONDecodeError, UnicodeError, OSError) as exc:
        print(f"解析失败：{exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"用例 {r['metrics']['cases']} 条；错误 {r['metrics']['errors']} 处")
        for e in r["errors"]:
            print("ERR  " + e)
        print("\nSchema 校验通过" if r["passed"] else f"\nSchema 校验未通过：{len(r['errors'])} 处")
    return 0 if r["passed"] else 1


if __name__ == '__main__':
    sys.exit(main())
