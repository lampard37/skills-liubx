#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_quality.py —— 用例逻辑完整性与可执行性语义校验。

用途（对应此前评估「逻辑完整性（弱）」「可执行性（弱）」「自动语义比对（无）」
「断言可执行验证（无）」缺口）：validate_outline.py 只查结构与明显错误，
本脚本补上语义层检查——用例是否可执行、预期是否可判定、逻辑是否完整。

检查项（9 项）：
  Q1 用例ID全局唯一；
  Q2 场景标题去重（同模块内相似标题，防重复用例）；
  Q3 每条用例有非空「步骤」与非空「预期」内容；
  Q4 前置充分性：步骤/场景提及账号/配置/角色/数据但无「前置条件」节点 → 告警；
  Q5 步骤具体性：占位式步骤（正确账号/有效值/适当操作/按要求输入）→ 告警；
  Q6 预期可判定性：预期须含可判定信号（数字/错误码/状态词/引号文案/无副作用词）；
  Q7 策略最小数量：每个 L1 ≥1 条正向用例（general 2.1 门槛）；
  Q8 组合留痕：标题含「组合」但全文无判定表/pairwise/正交说明 → 告警；
  Q9 优先级分布：每个 L1 至少 1 条 P0/P1（防 R0/R1 主流程被标低）；
  Q10 模糊词二次检查（扩展同义词表，独立于 validate_outline.py 的黑名单）。

用法：
    python validate_quality.py <大纲.md> [--json] [--strict] [--no-strategy-gate]

退出码：0 通过（告警不影响）；1 存在错误；2 用法/文件错误。
    --strict 时告警升级为错误（返回 1）。
依赖：Python 3.8+，仅标准库。
"""

import argparse
import difflib
import json
import re
import sys

CASE_RE = re.compile(r'^(TC-[A-Z0-9]+-\d{3})(?:@v\d+)?\s+\[(P[0-4])\]\s+(.*)$')
HEAD_RE = re.compile(r'^(#{1,6})\s+(.*)$')
BULLET_RE = re.compile(r'^\s*[-*]\s+(.*)$')

# Q10 扩展模糊词（含同义/近义）
VAGUE_EXT = ['体验流畅', '表现正常', '显示正常', '功能正常', '符合要求', '符合预期',
             '没有问题', '良好', '合理', '正常显示', '看起来正常', '体验良好',
             '响应迅速', '响应很快', '效果不错', '大致正确', '基本可用', '较为流畅',
             '运行平稳', '符合规定', '按预期工作', '无异常表现']
# Q5 占位式步骤
VAGUE_STEP = ['正确账号', '有效值', '适当操作', '按要求输入', '输入正确', '输入有效',
              '正常操作', '执行相应操作', '按流程操作', '合适的数据', '合法的参数']
# Q4 前置充分性触发词（去掉「账号」——登录类场景必然出现，噪声过高）
PRECOND_TRIGGER = ['测试数据', '特定账号', '指定角色', '管理员', '配置开关', '特定环境', '指定时间']
# Q6 可判定信号：注意中文不能用 \b（Python re 的 \b 仅按 ASCII 词边界），改用直接交替匹配
DETERMINISTIC = re.compile(
    r'\d|错误码|状态码|成功|失败|拒绝|锁定|关闭|跳转|建立|返回|提示|必填|不写库|'
    r'不改变|未变化|无副作用|生成|清空|保留|拦截|放行|升级|降级|不发起|不跳转|'
    r'[""\u201c\u201d「」]')
STRATEGY_WORDS = ['正向', '反向', '边界', '等价', '场景', '状态', '组合',
                  '安全', '兼容', '性能', '接口', '回归']


def parse_cases(path):
    if path == '-':
        lines = sys.stdin.read().splitlines()
    else:
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
    cases, l1_counts = [], {}
    cur, cur_node, cur_l1 = None, None, None
    full_text_lines = []
    for raw in lines:
        line = raw.rstrip()
        full_text_lines.append(line)
        m = HEAD_RE.match(line)
        if m:
            level, title = len(m.group(1)), m.group(2).strip()
            cur_node = None
            if level == 2:
                cur_l1 = title
                l1_counts.setdefault(cur_l1, 0)
            elif level == 3:
                cm = CASE_RE.match(title)
                if cm:
                    cur = {"id": cm.group(1), "priority": cm.group(2),
                           "scene": cm.group(3), "module": cur_l1 or "",
                           "steps": [], "expected": [], "precondition": []}
                    cases.append(cur)
                    l1_counts[cur_l1] = l1_counts.get(cur_l1, 0) + 1
                else:
                    cur = None
            elif level == 4 and cur is not None:
                if title.startswith('预期'):
                    cur_node = 'expected'
                elif title.startswith('步骤'):
                    cur_node = 'steps'
                elif title.startswith('前置'):
                    cur_node = 'precondition'
                else:
                    cur_node = None
            continue
        b = BULLET_RE.match(line)
        if b and cur is not None and cur_node is not None:
            cur[cur_node].append(b.group(1).strip())
    return {"cases": cases, "l1_counts": l1_counts, "full_text": '\n'.join(full_text_lines)}


def _scene_norm(s):
    s = re.sub(r'^【[^】]*】', '', s)
    s = re.sub(r'^(正向|反向|边界|等价|场景|状态|组合|安全|兼容|性能|接口|回归)[-－:：]?', '', s)
    return re.sub(r'\s+', '', s)


def validate(path, strict=False, strategy_gate=True):
    errors, warnings = [], []
    data = parse_cases(path)
    cases = data["cases"]

    # Q1 唯一性
    ids = [c["id"] for c in cases]
    dups = sorted({x for x in ids if ids.count(x) > 1})
    if dups:
        errors.append(f"Q1 用例ID重复：{dups}")

    # Q2 标题去重（同模块内相似度 > 0.88）
    by_module = {}
    for c in cases:
        by_module.setdefault(c["module"], []).append(c)
    dup_scenes = []
    for mod, group in by_module.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = _scene_norm(group[i]["scene"]), _scene_norm(group[j]["scene"])
                if a and b and difflib.SequenceMatcher(None, a, b).ratio() > 0.88:
                    dup_scenes.append(f"{group[i]['id']}~{group[j]['id']}")
    if dup_scenes:
        warnings.append(f"Q2 疑似重复场景标题：{dup_scenes[:10]}" +
                        (f" 等 {len(dup_scenes)} 处" if len(dup_scenes) > 10 else ""))

    # Q3–Q6, Q10 逐条检查
    for c in cases:
        cid = c["id"]
        steps_txt = ' '.join(c["steps"])
        exp_txt = ' '.join(c["expected"])
        pre_txt = ' '.join(c["precondition"])
        # 步骤为「建议填」（testcase-structure.md），缺步骤仅告警；预期必填，缺失为错误
        if not c["steps"] or not any(c["steps"]):
            warnings.append(f"Q3 {cid} 缺非空步骤（步骤为建议填，简单场景可并入预期）")
        if not c["expected"] or not any(c["expected"]):
            errors.append(f"Q3 {cid} 缺非空预期（预期必填）")
        # Q4 前置充分性
        if any(k in steps_txt + c["scene"] for k in PRECOND_TRIGGER) and not any(c["precondition"]):
            warnings.append(f"Q4 {cid} 步骤/场景涉及账号/配置/角色等但无前置条件节点")
        # Q5 步骤具体性
        vague_steps = [w for w in VAGUE_STEP if w in steps_txt]
        if vague_steps:
            warnings.append(f"Q5 {cid} 步骤含占位式表述：{vague_steps}")
        # Q6 预期可判定性
        if exp_txt and not DETERMINISTIC.search(exp_txt):
            warnings.append(f"Q6 {cid} 预期无可判定信号（状态/数据/错误码/文案/无副作用）")
        # Q10 模糊词
        vagues = [w for w in VAGUE_EXT if w in exp_txt or w in c["scene"]]
        if vagues:
            errors.append(f"Q10 {cid} 含模糊表述：{vagues}")

    # Q7 策略最小数量（每 L1 ≥1 正向）
    if strategy_gate:
        lacks_forward = []
        for mod in data["l1_counts"]:
            group = by_module.get(mod, [])
            if not any('正向' in c["scene"] for c in group):
                lacks_forward.append(mod)
        if lacks_forward:
            warnings.append(f"Q7 以下 L1 无正向用例：{lacks_forward}（general 2.1 门槛）")

    # Q8 组合留痕
    combo_cases = [c for c in cases if '组合' in c["scene"]]
    if combo_cases:
        ft = data["full_text"]
        if not any(k in ft for k in ['判定表', 'pairwise', '正交', 'PICT']):
            warnings.append(f"Q8 含 {len(combo_cases)} 条组合用例但全文无判定表/pairwise/正交留痕")

    # Q9 优先级分布（每 L1 至少 1 条 P0/P1）
    low_only = []
    for mod in data["l1_counts"]:
        group = by_module.get(mod, [])
        if group and not any(c["priority"] in ('P0', 'P1') for c in group):
            low_only.append(mod)
    if low_only:
        warnings.append(f"Q9 以下 L1 无 P0/P1 用例（主流程可能被标低）：{low_only}")

    if strict and warnings:
        errors.extend("[STRICT] " + w for w in warnings)

    metrics = {
        "cases": len(cases), "l1_modules": len(data["l1_counts"]),
        "errors": len([e for e in errors if not e.startswith('[STRICT]')]),
        "warnings": len(warnings),
        "by_priority": {p: sum(1 for c in cases if c["priority"] == p) for p in ['P0', 'P1', 'P2', 'P3', 'P4']},
    }
    return {"passed": not errors, "errors": errors, "warnings": warnings, "metrics": metrics}


def main():
    ap = argparse.ArgumentParser(description="用例逻辑完整性与可执行性语义校验")
    ap.add_argument("outline")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="告警升级为错误")
    ap.add_argument("--no-strategy-gate", action="store_true", help="关闭 Q7 策略数量门禁")
    args = ap.parse_args()
    try:
        r = validate(args.outline, strict=args.strict, strategy_gate=not args.no_strategy_gate)
    except FileNotFoundError as exc:
        print(f"找不到文件：{exc}", file=sys.stderr)
        return 2
    except (UnicodeError, OSError) as exc:
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        m = r["metrics"]
        print(f"用例 {m['cases']} 条 / L1 {m['l1_modules']} 个；"
              f"错误 {m['errors']}，告警 {m['warnings']}；优先级 {m['by_priority']}")
        for w in r["warnings"]:
            print("WARN " + w)
        for e in r["errors"]:
            print("ERR  " + e)
        print("\n语义质量校验通过" if r["passed"] else f"\n语义质量校验未通过：{len(r['errors'])} 处错误")
    return 0 if r["passed"] else 1


if __name__ == '__main__':
    sys.exit(main())
