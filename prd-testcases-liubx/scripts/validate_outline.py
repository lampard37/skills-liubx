#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_outline.py —— 测试用例大纲（Markdown）合规校验器。

用途：对 skill 生成的 .md 大纲做机器校验，覆盖自检清单中可自动判定的部分：
  1. 全文仅 1 个 # 根节点，且位于开头；
  2. 层级连续不跳级（## -> ### -> ####）；
  3. 测试点用 ###，步骤/预期用 ####，#### 不表示测试点；
  4. 每条 ### 测试点下至少 1 条 #### 预期（预期必填）；
  5. -/* 列表只出现在 #### 之下；
  6. # 与标题之间有且仅一个空格；
  7. UTF-8 编码；
  8. 不用有序列表（1. 2.）做层级；
  9. 每条测试点含用例ID前缀 TC-xxx-nnn 与优先级 [P0-P4]（executable 规范，默认开启）；
  10. 预期不含模糊表述黑名单（可判定性）；
  11. 统计策略类型分布与优先级分布，输出质量摘要；
  12. 可选校验 #### 测试层次 的值域（单元/集成/系统/端到端 或 UNIT/INTEG/SYS/E2E）。

用法：
    python scripts/validate_outline.py <file.md> [<file2.md> ...]
    echo '# 根...' | python scripts/validate_outline.py -
    python scripts/validate_outline.py --no-exec <file.md>        # 跳过第9项，兼容历史大纲
    python scripts/validate_outline.py --require-layer <file.md>  # 要求每条用例显式标注测试层次
    python scripts/validate_outline.py --json <file.md>           # 输出结构化摘要（供 CI/度量消费）

退出码：0 全部通过；1 存在校验错误；2 用法/文件错误。
依赖：Python 3.8+，仅标准库。
"""

import json
import re
import sys

HEADING_RE = re.compile(r'^(#{1,6})( )?(.*)$')
ORDERED_RE = re.compile(r'^\s*\d+\.\s')
BULLET_RE = re.compile(r'^\s*([-*])\s')
CASE_PREFIX_RE = re.compile(r'^TC-[A-Z0-9]+-\d{3}(@v\d+)?\s+\[(P[0-4])\]\s+')
PRIORITY_RE = re.compile(r'\[P([0-4])\]')

# 模糊预期词黑名单（含同义/近义，解决「11 个词易绕过」缺口）
VAGUE_WORDS = ['体验流畅', '表现正常', '显示正常', '功能正常', '符合要求',
               '符合预期', '没有问题', '良好', '合理', '正常显示', '看起来正常',
               '体验良好', '响应迅速', '响应很快', '效果不错', '大致正确',
               '基本可用', '较为流畅', '运行平稳', '符合规定', '按预期工作',
               '无异常表现', '没啥问题', '工作正常']
STRATEGY_WORDS = ['正向', '反向', '边界', '等价', '场景', '状态', '组合',
                  '安全', '兼容', '性能', '接口', '回归']
LAYER_ALIASES = {
    '单元': '单元', 'UNIT': '单元',
    '集成': '集成', 'INTEG': '集成',
    '系统': '系统', 'SYS': '系统',
    '端到端': '端到端', 'E2E': '端到端',
}


def normalize_layer(value):
    v = value.strip().rstrip('。；;,.')
    return LAYER_ALIASES.get(v.upper() if v.isascii() else v)


def validate(text, label="<stdin>", require_exec=True, require_layer=False):
    """返回 (errors, warnings, stats)；errors 非空即不通过。"""
    errors = []
    warnings = []
    stats = {"testpoints": 0, "by_priority": {}, "by_strategy": {},
             "by_layer": {}, "layer_missing": 0, "vague": 0}
    try:
        text.encode('utf-8')
    except UnicodeError as exc:
        errors.append(f"[{label}] 文件非 UTF-8 可编码：{exc}")
        return errors, warnings, stats

    lines = text.splitlines()
    root_count = 0
    seen_h1 = False
    cur_l2_has_expected = {}   # key: line idx of ### -> bool
    cur_l2_layers = {}         # key: line idx of ### -> set(normalized layers)
    cur_l2_line = None
    last_level = 0
    in_expected = False        # 当前是否处于 #### 预期 节点下
    in_layer = False           # 当前是否处于 #### 测试层次 节点下

    for idx, raw in enumerate(lines, start=1):
        line = raw.rstrip()
        if not line.strip():
            continue

        m = HEADING_RE.match(line)
        if m:
            hashes, space, title = m.group(1), m.group(2), m.group(3)
            level = len(hashes)
            in_expected = False
            in_layer = False
            # 规则6：# 与标题之间一个空格
            if level <= 4 and space != ' ':
                errors.append(f"[{label}:{idx}] '#' 后缺空格或空格数不对：{line!r}")
            if level > 4:
                errors.append(f"[{label}:{idx}] 层级超过 ####（L3），非法层级：{line!r}")
            # 规则1：根节点唯一且在开头
            if level == 1:
                root_count += 1
                if seen_h1 and root_count > 1:
                    errors.append(f"[{label}:{idx}] 出现多个 # 根节点（应仅 1 个）")
                if line and idx > 1 and any(
                    HEADING_RE.match(l) and len(HEADING_RE.match(l).group(1)) >= 1
                    for l in lines[:idx - 1] if l.strip()
                ):
                    errors.append(f"[{label}:{idx}] # 根节点不在文档开头")
                seen_h1 = True
            # 规则2：层级连续不跳级
            if last_level and level > last_level + 1:
                errors.append(
                    f"[{label}:{idx}] 层级跳级：从 {last_level} 级跳到 {level} 级：{line!r}")
            # 规则3/4/9/11/12：### 测试点、#### 预期/层次、ID+优先级、统计
            if level == 3:
                cur_l2_line = idx
                cur_l2_has_expected[idx] = False
                cur_l2_layers[idx] = set()
                stats["testpoints"] += 1
                if require_exec and not CASE_PREFIX_RE.match(title.strip()):
                    errors.append(
                        f"[{label}:{idx}] 测试点标题缺用例ID/优先级前缀（格式 TC-XXX-001 [P0] ...）：{title!r}")
                pm = PRIORITY_RE.search(title)
                if pm:
                    p = 'P' + pm.group(1)
                    stats["by_priority"][p] = stats["by_priority"].get(p, 0) + 1
                matched_strategy = [w for w in STRATEGY_WORDS if w in title]
                sk = matched_strategy[0] if matched_strategy else '未标注'
                stats["by_strategy"][sk] = stats["by_strategy"].get(sk, 0) + 1
            if level == 4:
                if cur_l2_line is None:
                    errors.append(f"[{label}:{idx}] #### 出现在任何 ### 测试点之前")
                elif title.strip().startswith('预期'):
                    cur_l2_has_expected[cur_l2_line] = True
                    in_expected = True
                elif title.strip().startswith('测试层次'):
                    in_layer = True
            last_level = level
            continue

        # 规则8：有序列表做层级
        if ORDERED_RE.match(line):
            errors.append(f"[{label}:{idx}] 使用有序列表，可能误作层级：{line!r}")
            continue

        # 规则5：-/* 列表只出现在 #### 之下
        if BULLET_RE.match(line):
            if last_level != 4:
                errors.append(
                    f"[{label}:{idx}] -/* 列表项不在 #### 之下（当前层级 {last_level}）：{line!r}")
            # 规则10：预期模糊词检查
            if in_expected:
                for word in VAGUE_WORDS:
                    if word in line:
                        errors.append(
                            f"[{label}:{idx}] 预期含模糊表述（不可判定）：{word!r}：{line!r}")
                        stats["vague"] += 1
            # 规则12：测试层次值域检查
            if in_layer and cur_l2_line is not None:
                value = re.sub(r'^\s*[-*]\s+', '', line).strip()
                layer = normalize_layer(value)
                if layer is None:
                    errors.append(
                        f"[{label}:{idx}] 测试层次值非法（应为 单元/集成/系统/端到端 或 UNIT/INTEG/SYS/E2E）：{value!r}")
                else:
                    cur_l2_layers[cur_l2_line].add(layer)
                    stats["by_layer"][layer] = stats["by_layer"].get(layer, 0) + 1

    # 规则1：根节点数量
    if root_count == 0:
        errors.append(f"[{label}] 缺少 # 根节点")
    # 规则4：每条 ### 测试点均有 #### 预期
    for l2_line, has_exp in cur_l2_has_expected.items():
        if not has_exp:
            errors.append(f"[{label}:{l2_line}] 测试点缺少 #### 预期（预期必填）")
    # 规则12：层次必填开关（默认关闭；缺失按系统层处理，不报错）
    for l2_line, layers in cur_l2_layers.items():
        if require_layer and not layers:
            errors.append(f"[{label}:{l2_line}] 测试点缺 #### 测试层次（--require-layer 已开启）")
        if not layers:
            stats["layer_missing"] += 1

    if not errors:
        warnings.append(f"[{label}] 校验通过：根节点 {root_count} 个，测试点 {stats['testpoints']} 条")
    return errors, warnings, stats


def print_stats(stats):
    print("质量摘要："
          f"测试点 {stats['testpoints']} 条；"
          f"优先级分布 {stats['by_priority'] or '无'}；"
          f"策略分布 {stats['by_strategy'] or '无'}；"
          f"层次分布 {stats['by_layer'] or '无'}（未标注 {stats['layer_missing']} 条，按系统层处理）；"
          f"模糊预期 {stats['vague']} 处")


def empty_stats():
    return {"testpoints": 0, "by_priority": {}, "by_strategy": {},
            "by_layer": {}, "layer_missing": 0, "vague": 0}


def merge_stats(aggregate, stats):
    for k, v in stats.items():
        if isinstance(v, dict):
            for kk, vv in v.items():
                aggregate[k][kk] = aggregate[k].get(kk, 0) + vv
        else:
            aggregate[k] += v


def main():
    args = sys.argv[1:]
    if '--help' in args or '-h' in args:
        print(__doc__)
        return 0
    if not args:
        print(__doc__)
        return 2
    require_exec = '--no-exec' not in args
    require_layer = '--require-layer' in args
    as_json = '--json' in args
    for flag in ('--no-exec', '--require-layer', '--json'):
        if flag in args:
            args.remove(flag)
    if not args:
        print(__doc__)
        return 2

    total_errors = 0
    reports = []
    aggregate = empty_stats()
    if args == ['-']:
        text = sys.stdin.read()
        errs, warns, stats = validate(text, require_exec=require_exec, require_layer=require_layer)
        reports.append({'label': '-', 'errors': errs, 'warnings': warns, 'stats': stats})
        merge_stats(aggregate, stats)
    else:
        for path in args:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    text = f.read()
            except FileNotFoundError:
                print(f"找不到文件：{path}", file=sys.stderr)
                return 2
            errs, warns, stats = validate(text, path, require_exec=require_exec,
                                          require_layer=require_layer)
            reports.append({'label': path, 'errors': errs, 'warnings': warns, 'stats': stats})
            merge_stats(aggregate, stats)

    total_errors = sum(len(r['errors']) for r in reports)
    if as_json:
        print(json.dumps({"passed": total_errors == 0,
                          "gate": {"passed": total_errors == 0, "error_count": total_errors,
                                   "vague_count": aggregate.get("vague", 0)},
                          "files": reports,
                          "aggregate": aggregate}, ensure_ascii=False, indent=2))
    else:
        for r in reports:
            for w in r['warnings']:
                print("OK  " + w)
            for e in r['errors']:
                print("ERR " + e)
        print_stats(aggregate)

    if total_errors:
        if not as_json:
            print(f"\n校验未通过：共 {total_errors} 处错误")
        return 1
    if not as_json:
        print("\n全部校验通过")
    return 0


if __name__ == '__main__':
    sys.exit(main())
