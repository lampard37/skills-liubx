# 生成质量度量规范

本文件定义用例生成技能的**可量化质量指标**，用于交付质量报告与发版门禁判定。默认在交付时输出一份度量摘要；指标不达标按自检失败回退补齐。

> 度量数据来自 requirement_map.md（追踪矩阵/澄清清单）与大纲 .md（validate_outline.py 统计），不引入额外数据源。

---

## 一、生成质量度量（7 项）

| 指标 | 定义 | 目标 | 数据来源 |
|---|---|---|---|
| 需求覆盖率 | 已覆盖可测需求条目数 / 可测需求条目总数 | 100% | requirement_map 追踪矩阵 |
| 策略达标率 | 满足 general 各策略最小数量的 L1 占比 | 100% | validate_outline 统计 |
| 预期可判定率 | 通过模糊词检查的预期条数 / 预期总条数 | 100% | validate_outline 语义检查 |
| 优先级完整率 | 有 P0–P4 标注的用例数 / 用例总数 | 100% | validate_outline 标题检查 |
| 用例密度 | 测试点数 / 可测需求条目数 | 参考值 ≥2（按风险调整） | 大纲 + 基线 |
| 变更保留率 | 未变更用例保留数 / 应保留数 | 100% | 新旧基线 diff |
| golden 回归通过率 | 通过的 golden case 数 / golden case 总数 | 100% | 回归测试 |
| 层次覆盖率 | 该层次已覆盖条目 / 该层次应覆盖条目 | 100% | requirement_map「测试层次」列 |
| 端到端覆盖率 | 有 E2E 用例覆盖的核心业务流程 / 核心业务流程总数 | 核心流程 100% | requirement_map + 大纲层次标注 |
| 集成覆盖率 | 有 INTEG 用例覆盖的接口 / 接口需求总数 | 100%（加载 api 时） | requirement_map + 大纲层次标注 |
| 裁剪留痕率 | 带可回溯标记的裁剪段数 / 裁剪段总数 | 100% | `context_slice.py` 裁剪记录 |
| 交叉校验通过率 | 无追踪缺口/幽灵引用/阻断未闭环的条目占比 | 100% | `validate_traceability.py` |
| 语义质量通过率 | 无错误用例数 / 用例总数（ID 去重、预期可判定、步骤具体） | 100% | `validate_quality.py` |
| schema 校验通过率 | 通过 draft-07 子集校验的用例数 / 用例总数 | 100% | `validate_cases_json.py` |
| 生成一致率 | 同需求两次生成的综合一致率（结构+内容） | ≥0.90 | `check_consistency.py diff` |

---

## 二、发版门禁口径（与 Horizon QA 流程对齐）

| 门禁项 | 阈值 | 本技能可提供的支撑 |
|---|---|---|
| 执行率 | 100% | 结构化用例（cases.schema.json）+ 用例ID 贯穿追踪表 |
| 通过率 | ≥80% | 执行结果回填后统计，本技能提供基线用例集 |
| P0 归零 | P0 遗留 = 0 | 优先级分级（priority-risk-standard.md）标识 P0 |
| 安全覆盖 | ≥90% | security 规范覆盖的 R0/R1 模块占比 |

> 本技能负责「产出可支撑门禁的用例资产」，不负责执行与门禁裁决；门禁由 QA 流程在执行阶段完成（见 README 流程适配）。

---

## 三、度量报告输出格式

```markdown
## 生成质量报告
- 需求覆盖率：X/N = X%（达标/不达标）
- 策略达标率：X/Y = X%
- 预期可判定率：X/X = 100%
- 优先级完整率：X/X = 100%
- 用例密度：N 条 / M 条目 = X.X
- 变更保留率：（本次为增量更新时填写）
- golden 回归通过率：（维护技能时填写）
- 层次覆盖率 / 端到端覆盖率 / 集成覆盖率：（分层生成时填写，否则「不适用」）
- 裁剪留痕率：（有裁剪时填写，否则「不适用」）
- 交叉校验通过率 / 语义质量通过率：（运行 validate_all.py 时填写）
- schema 校验通过率 / 生成一致率：（有结构化 JSON / 双跑校验时填写，否则「不适用」）
- 不达标项与回退动作：...
```

---

## 四、golden case 回归要求

- golden case 至少覆盖 4 类：通用（登录）、接口+性能、回归、分层生成（含测试层次）；
- 每次修改规范/校验器后必须全量跑 golden case 与 `python3 -m unittest discover -s tests -v`（当前 29 项），通过率 100% 才允许升版；
- 全量结构校验：`python scripts/validate_outline.py examples/*.outline.md`；分层样例：`--require-layer`；
- 全量语义质量校验：`for f in examples/*.outline.md; do python scripts/validate_quality.py "$f"; done` 应全部通过；
- 一体化门禁：`python scripts/validate_all.py --outline <大纲.md> --map <.requirement_map.md> --source <需求.md>`；
- golden case 清单与运行方式维护在 MAINTENANCE.md。
