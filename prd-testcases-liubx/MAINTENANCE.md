# 维护指引（MAINTENANCE）

本文件说明如何维护本 Skill，避免因多处重复表述导致规则漂移。

## 单一事实源约定

| 内容 | 唯一权威文件 | 其他文件做法 |
|---|---|---|
| 规范选择规则（默认/接口/性能/回归/组合） | `SKILL.md`「测试用例设计规范」 | 只引用，不重复判定逻辑 |
| 层级结构（L0–L3、`###`/`####` 语义） | `references/testcase-structure.md` | 示例与说明必须对齐，冲突以它为准 |
| XMind 导入格式与 OPML | `references/xmind-outline-format.md` | 示例层级对齐 testcase-structure.md |
| 支持格式集合 | `SKILL.md`「输入方式」 | 其余文档保持同集合、同顺序表述；代码侧为 `scripts/inspect_input.py SUPPORTED_EXTENSIONS`，由测试锁定一致 |
| 输入识别/解析流程与一致性契约 | `references/input-formats-standard.md` | 其余文档只引用脚本入口与分流规则，不复制格式清单 |
| 用例字段（ID/优先级/类型/前置） | `references/executable-testcase-standard.md` | 其余文档只引用编码方式 |
| 优先级判定与风险分级 | `references/priority-risk-standard.md` | 其余文档只引用 P0–P4 / R0–R3 |
| 需求追踪基线模板 | `references/requirement-map-template.md` | 其余文档只引用落盘与 diff 流程 |
| 质量度量口径 | `references/quality-metrics.md` | 其余文档只引用指标名与目标 |
| 分层生成（分块阈值/循环/续接）与测试金字塔 | `references/layered-generation-standard.md` | 其余文档只引用 A/B 部分与脚本入口 |
| 上下文管理（按需加载/裁剪/预算） | `references/context-management-standard.md` | 其余文档只引用机制名与脚本参数 |
| 阶段摘要模板 | `references/stage-summary-template.md` | 其余文档只引用 `.stage_summary.md` 与回灌规则 |
| 稳定性与可复现性 | `references/reproducibility-standard.md` | 其余文档只引用 manifest/diff 与能力边界 |
| 质量门禁编排 | `scripts/validate_all.py` | SKILL/README 只列入口与触发条件，不复制检查项 |
| 语义质量检查项 | `scripts/validate_quality.py` | 只引用 Q1–Q10 编号，不改判定逻辑 |
| 交叉校验检查项 | `scripts/validate_traceability.py` | 只引用检查项名，不改判定逻辑 |

**原则**：任何规则只在一处定义；改动时先改权威文件，再同步引用处的指向（而不是复制规则正文）。

## 新增一份测试规范的清单

在 `references/` 下新增规范（如安全测试）时，需同步修改以下位置，缺一不可：

1. `SKILL.md` frontmatter `description`：补充触发说法；
2. `SKILL.md`「测试用例设计规范」表：新增一行触发条件 + 加载路径 + 说明；
3. `references/testcase-structure.md`「规范选择」：在加载入口列表加入新规范；
4. `references/self-check-checklist.md`「专项规范」节：加入该规范的勾选项；
5. `README.md`「测试规范说明」：加入该规范的加载说明；
6. 若涉及可测性/追踪/覆盖率或字段模型，同步 `references/requirement-map-template.md` / `executable-testcase-standard.md` / `quality-metrics.md`；
7. 若涉及分层生成或上下文管理，同步 `layered-generation-standard.md` / `context-management-standard.md` / `stage-summary-template.md` 与对应脚本、测试；
8. 若涉及防幻觉/稳定性/质量校验，同步 `reproducibility-standard.md`、`self-check-checklist.md` 第八节、`quality-metrics.md` 新增指标与对应校验脚本、测试；
9. 若扩展输入格式，必须**同时**改：SKILL.md「输入方式」声明 → `scripts/inspect_input.py` 白名单与魔数识别 → 对应解析脚本（`parse_openapi.py` / `prepare_image.py`）→ `input-formats-standard.md` → README → `tests/test_input_formats.py` 一致性断言 → CHANGELOG，缺一不可；
10. `CHANGELOG.md`：记录版本变更并升级 `SKILL.md` 的 `version`（新增规范/能力 MINOR；改字段语义/层级 MAJOR；措辞 PATCH）。

## 修改层级结构的清单（高风险，需升 MAJOR）

层级结构是全 Skill 的核心约定，修改需谨慎并升 MAJOR 版本：

1. 改 `references/testcase-structure.md` 的层级定义表与示例；
2. 同步 `references/xmind-outline-format.md` 的层级映射表、Markdown 示例、OPML 映射与模板；
3. 同步 `references/general-testcases-standard.md`、`api-…`、`performance-…`、`regression-…` 末尾的层级表述；
4. 更新 `scripts/validate_outline.py` 的校验规则（若层级规则变化）；
5. 更新 `examples/golden-case-*.md` 的期望输出；
6. 跑一遍 `python scripts/validate_outline.py examples/*.md` 确认样例仍合规；
7. CHANGELOG 记录并升 MAJOR 版本。

## 修改规范选择规则的清单

只需改 `SKILL.md`「测试用例设计规范」一处；确认其他文档均为「引用」而非「复制」该规则（可用全文搜索关键词「默认」「加载」核对）。

## 验证清单（每次改完必跑）

- [ ] `python scripts/validate_outline.py examples/*.outline.md` 全部通过（只校验纯大纲副本；`golden-case-*.md` 是含说明的对照文档，不作校验对象）；当前 golden case 共 4 个：login / api-perf / regression / layered；
- [ ] `python scripts/validate_outline.py --require-layer examples/golden-case-layered.outline.md` 通过；
- [ ] `python3 -m unittest discover -s tests -v` 全部通过（46 项：分块/切片/进度/层次/一致性/交叉校验/语义质量/Schema/回归 29 项 + 输入格式一致性/魔数/OpenAPI/图片/异常提示 17 项）；
- [ ] `for f in examples/*.outline.md; do python scripts/validate_quality.py "$f"; done` 全部通过（语义质量无错误）；
- [ ] `python scripts/validate_all.py --outline examples/golden-case-login.outline.md` 通过（结构+质量门禁）；
- [ ] 十二个脚本均可 `--help` 运行且 Python 3.8+ 标准库无外部依赖（chunk_requirement / context_slice / gen_progress / validate_outline / check_consistency / validate_traceability / validate_quality / validate_cases_json / validate_all / inspect_input / parse_openapi / prepare_image）；
- [ ] 机器校验器质量摘要正常：优先级分布仅含 P0–P4、策略分布合理、层次分布值域正确、模糊预期为 0；
- [ ] 全文搜索「`####` 表示测试点」「测试点用 `####`」这类旧语义（旧版曾把测试点画在 `####`、形成 5 层），确认无残留；注意 `#### 预期/步骤/前置条件/类型` 是**正确**写法，不在此列；
- [ ] 全文搜索「在适用时」（应仅在带判定清单或留痕说明处出现），确认等价类无口径冲突；
- [ ] 全文搜索旧标题写法（如 `### 正向-` 无 ID 前缀），确认示例均已含 `TC-XXX-NNN [P0-P4]` 前缀；
- [ ] 链接可解析：各 references 相对链接指向实际存在的文件（含 executable / priority-risk / security / compatibility / customer-service / requirement-map / quality-metrics / cases.schema.json / layered-generation / context-management / stage-summary-template / reproducibility-standard / input-formats-standard）；
- [ ] 输入格式一致性断言通过：`python3 -m unittest discover -s tests -p test_input_formats.py -v`；SKILL.md「支持格式」与 `scripts/inspect_input.py SUPPORTED_EXTENSIONS` 逐项一致，格式扩展未漏改声明或实现；
- [ ] 支持状态表一致：SKILL.md 与 README.md 的「分层生成与上下文管理支持状态」两表逐行一致，且与脚本实际能力对应；
- [ ] v2.2.0 支持状态表一致：SKILL.md「防幻觉、稳定性与结果校验」与 README 同名表逐行一致，「采样参数固定」须标注为平台层能力。

## 版本管理

- 每次改动必须更新 `SKILL.md` frontmatter 的 `version` 与 `CHANGELOG.md`。
- 破坏性变更（层级、字段语义）升 MAJOR；新增规范升 MINOR；措辞/示例修正升 PATCH。
