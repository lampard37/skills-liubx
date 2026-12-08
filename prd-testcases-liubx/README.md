# PRD/需求文档 → XMind 测试用例

根据需求文档或 PRD 生成可导入 XMind 的测试用例思维导图大纲。

当前版本：**2.3.0**（变更记录见 [CHANGELOG.md](CHANGELOG.md)）

> **默认用法未变**：需求 → 可导入 XMind 的 Markdown 大纲。2.0.0 增加用例ID/优先级/前置条件字段与需求覆盖率门禁；2.1.0 补齐分层生成与上下文管理；2.2.0 补齐防幻觉、稳定性与结果校验（重跑一致性比对、语义回溯、需求交叉校验、逻辑完整性/可执行性校验、Schema 执行校验、一体化门禁）；2.3.0 扩展输入格式（图片 JPG/PNG/GIF/WebP + OpenAPI JSON/YAML）并补齐识别、解析、异常提示与声明/实现一致性校验。默认仍只输出大纲，追踪基线、分层产物、结构化 JSON 与质量门禁均为按需产出。

## 输入方式

需求文档由用户提供：**`@` 附加文件**、**指定任意文件路径**，或**粘贴正文**。不设固定需求目录，无需把文件复制进 Skill 安装目录。

- **支持格式**：文字文档 `.docx`、`.pdf`、`.txt`、`.md`；图片 `.jpg`、`.jpeg`、`.png`、`.gif`、`.webp`；OpenAPI 接口文档 `.json`、`.yaml`、`.yml`（须含顶层 `openapi`/`swagger`）。图片走视觉/OCR 提取，OpenAPI 走接口清单解析；所有输入先过统一类型识别。

## 使用方式

在 Agent 中直接说出需求，例如：

- 「根据这份 PRD 生成思维导图测试用例」（附文件或给路径）
- 「把 `~/Desktop/需求说明书.docx` 转成 XMind 测试用例」
- 「把下面的需求转成测试用例」（粘贴正文）
- 「生成登录接口的接口测试用例」
- 「按性能测试生成用例」
- 「版本变更了，帮我更新受影响模块的用例」
- 「这份 PRD 很长，分层生成测试用例」（命中阈值自动分块、逐模块生成）
- 「生成到一半中断了，从断点继续」（从 `.gen_progress.json` 续接）
- 「补充集成层和端到端层的测试用例」（测试金字塔分层）
- 「校验这份用例的质量 / 和需求是否匹配 / 两次生成是否一致」
- 「根据这张原型图生成测试用例」（附截图，视觉/OCR 提取需求）
- 「根据这份 OpenAPI 文档生成接口测试用例」（附 .json/.yaml/.yml）

## 所有项目通用

若希望在所有项目里都能用本 Skill，可将本目录复制到用户级 Skill 目录。复制后保持目录结构：`SKILL.md` 与 `references/`、`examples/`、`scripts/` 在同一目录下。

## 测试规范说明

规范选择的**单一事实源是 [SKILL.md](SKILL.md) 的「测试用例设计规范」一节**，其他文档只引用不重复判定逻辑：

- **所有用例必叠加**：`references/executable-testcase-standard.md`（用例ID/优先级/类型/前置条件字段）+ `references/priority-risk-standard.md`（P0–P4 判定与风险分级）。
- **默认（未提专项）**：`references/general-testcases-standard.md` 通用规范，含正向/反向/边界值/等价类/场景法/状态与流程/多条件组合（判定表/pairwise），各有最小数量门槛。
- **接口测试**：说明「按接口测试」时加载 `references/api-testcases-standard.md`。
- **性能测试**：说明「按性能测试」时加载 `references/performance-testcases-standard.md`。
- **接口 + 性能同时**：两者都加载，以功能/模块为共同骨架（见 SKILL.md 组合分支）。
- **回归 / 变更 / 冒烟**：说明「更新用例」「回归测试」时加载 `references/regression-testcases-standard.md`。
- **安全测试**：涉及会话/用户数据/权限/外部渠道时加载 `references/security-testcases-standard.md`（OWASP 对齐）。
- **兼容性测试**：多端/多浏览器/多语言/时区/弱网时加载 `references/compatibility-testcases-standard.md`。
- **智能客服领域**：需求属客服/联络中心时加载 `references/customer-service-scenarios-standard.md` 场景库。
- **图片 / OpenAPI 输入**：`references/input-formats-standard.md` 定义识别与解析流程、视觉/OCR 分工、OpenAPI→接口用例映射与一致性契约。

层级结构的唯一权威是 `references/testcase-structure.md`（L0–L3 四层）；生成后按 `references/self-check-checklist.md` 自检，并跑 `python scripts/validate_outline.py <文件.md>` 做机器校验（含模糊预期词检查、测试层次值域与质量摘要）。

需求可测性评审、需求条目↔L1↔L2 追踪基线与澄清清单模板见 `references/requirement-map-template.md`；覆盖率/可判定率等度量见 `references/quality-metrics.md`。生成时同步落盘 `.requirement_map.md` 基线，供变更 diff 与覆盖率统计。

## 输入文件格式（支持状态 · v2.3.0）

| 类别 | 支持格式 | 状态 | 入口 |
|---|---|---|---|
| 文字文档 | `.docx`、`.pdf`、`.txt`、`.md` | 完整支持 | `inspect_input.py` + 文本层提取 |
| 图片 | `.jpg`、`.jpeg`、`.png`、`.gif`、`.webp` | 完整支持 | `inspect_input.py` → `prepare_image.py` → 视觉/OCR |
| OpenAPI 接口文档 | `.json`、`.yaml`、`.yml` | 完整支持 | `inspect_input.py` → `parse_openapi.py` → 接口规范 |
| 声明/实现一致性 | SKILL.md 声明 ↔ 脚本白名单 | 完整支持 | `tests/test_input_formats.py` 逐项断言 |

**启用方式**：任意输入先过 `inspect_input.py` 三重校验（扩展名白名单 + 内容魔数 + 结构），识别失败即停止、不静默继续；图片内容由模型视觉或 OCR 提取并标注来源，OpenAPI 解析为接口清单后按参数/错误码/鉴权维度生成。完整规则见 `references/input-formats-standard.md`。

**脚本速查**：

```bash
python scripts/inspect_input.py --list-formats --json                    # 查看代码侧格式清单
python scripts/inspect_input.py <文件...> --json                        # 识别与校验（退出码 1 表示拒绝）
python scripts/parse_openapi.py <spec.yaml> --out-json <接口清单.json> --out-md <接口清单.md> --json
python scripts/prepare_image.py <截图.png> --out <图片清单.json> --json
```

## 分层生成与上下文管理（支持状态）

| 能力 | 状态 | 入口 |
|---|---|---|
| 输出结构分层（L0–L3） | 完整支持 | `references/testcase-structure.md` |
| 生成过程分层（量化分块 / 逐 L1 循环 / 断点续接） | 完整支持 | `references/layered-generation-standard.md` A + `scripts/chunk_requirement.py` / `scripts/gen_progress.py` |
| 测试金字塔分层（单元/集成/系统/端到端） | 完整支持 | `references/layered-generation-standard.md` B + `validate_outline.py --require-layer` |
| 按需加载（规范文档） | 完整支持 | SKILL.md「测试用例设计规范」单一事实源 |
| 按需加载（需求正文） | 完整支持 | `scripts/context_slice.py --l1` |
| 分阶段处理 | 完整支持 | A3 循环协议 + `gen_progress.py init / next / mark` |
| 结果摘要（阶段间压缩） | 完整支持 | `references/stage-summary-template.md` → `.stage_summary.md` |
| 上下文裁剪 | 完整支持 | `references/context-management-standard.md` + `context_slice.py --max-tokens` |

**启用方式**：默认小文档一次性生成；命中量化阈值（估算 token > 12,000 / 可测条目 > 60 / 中文 > 30,000 字 / PDF > 20 页）或用户明确要求「分层生成/长文档/断点续接/测试金字塔」时启用。完整规则与限制见 `references/layered-generation-standard.md` 与 `references/context-management-standard.md`。

**脚本速查**：

```bash
python scripts/chunk_requirement.py <需求.md> --out-dir <目录> [--max-tokens 4000] [--force]
python scripts/context_slice.py <需求.md> --l1 "<模块名>" [--manifest <目录>/chunk_manifest.json] [--max-tokens 3000] [--out <切片.md>]
python scripts/gen_progress.py init --l1 "模块A,模块B" --outline <大纲.md>
python scripts/gen_progress.py next [--json]          # 断点续接：优先返回未完成模块
python scripts/gen_progress.py mark --l1 "模块A" --cases 12 --summary <.stage_summary.md>
python scripts/validate_outline.py --json --require-layer <大纲.md>
```

## 防幻觉、稳定性与结果校验（支持状态 · v2.2.0）

| 能力 | 状态 | 触发条件 | 实现依据 |
|---|---|---|---|
| 需求可测性评审门禁 | 完整支持 | 所有生成 | `SKILL.md` 步骤 3 + `requirement-map-template.md` 澄清清单 |
| 模糊预期词检查 | 完整支持 | 所有生成 | `validate_outline.py` 黑名单（24 词，含同义） |
| 单一事实源防漂移 | 完整支持 | 维护技能时 | `MAINTENANCE.md` + 验证清单 |
| golden case 回归 | 完整支持 | 升版/改规范时 | `examples/` 4 个 + `tests/`（46 项） |
| 重跑一致性比对 | 完整支持 | 要求一致性/可复现、CI 双跑 | `scripts/check_consistency.py diff/manifest` + `reproducibility-standard.md` |
| 采样参数固定 | 平台层能力（Skill 不承诺） | 平台支持时 | `reproducibility-standard.md` 第五节；改用 manifest 固化前提 + diff 度量 |
| 语义回溯原文校验 | 完整支持 | 有 `.requirement_map.md`，涉及精确文案/数值 | `scripts/validate_traceability.py` |
| 与需求匹配·交叉校验 | 完整支持 | 有 `.requirement_map.md` | `validate_traceability.py`（ID 双向、覆盖率实算、阻断澄清拦截） |
| 逻辑完整性/可执行性 | 完整支持 | 所有生成（建议） | `scripts/validate_quality.py`（ID 去重、步骤/预期、前置、可判定性、策略门禁） |
| 明显错误检查 | 完整支持 | 所有生成 | `validate_outline.py`（结构/UTF-8/层次值域） |
| 自动语义比对 | 完整支持 | 有 `--source` 需求原文 | `validate_traceability.py` 关键 token 回溯 |
| 断言可执行验证 | 完整支持 | 有结构化 JSON 时 | `scripts/validate_cases_json.py`（schema draft-07 子集） |
| 一体化门禁 | 完整支持 | 交付前/CI | `scripts/validate_all.py`（编排四路校验） |

**启用方式**：结构/语义校验建议每次交付前跑；交叉校验与语义回溯需 `.requirement_map.md`（提供了才有意义）；Schema 校验需结构化 JSON；一致性比对在要求「可复现/多次一致」或技能升版时跑。

**质量门禁脚本速查**：

```bash
python scripts/validate_all.py --outline <大纲.md> --map <.requirement_map.md> --source <需求.md> [--cases <cases.json>] --json
python scripts/validate_outline.py <大纲.md>                     # 结构/明显错误/模糊词
python scripts/validate_quality.py <大纲.md> [--strict]          # 逻辑完整性/可执行性
python scripts/validate_traceability.py --outline <大纲.md> --map <.requirement_map.md> --source <需求.md> [--strict-source]
python scripts/validate_cases_json.py <cases.json> --outline <大纲.md>
python scripts/check_consistency.py manifest --input <需求.md> --outline <大纲.md> --out repro_manifest.json
python scripts/check_consistency.py diff <首次.md> <第二次.md> --threshold 0.90 --json
```

> **能力边界**：Skill 不控制模型采样参数，不承诺逐字一致；一致性以「前提可复现 + 一致率可度量 + 不达标可阻断」交付。详见 `references/reproducibility-standard.md`。

接口/性能/回归/安全/兼容/客服领域规范已内置在 `references/` 中，无需自行添加；若有项目特有补充，可再在 `references/` 下增加文档并在 SKILL.md 规范表中登记。

**流程适配（默认不变）**：本技能产出用例资产，位置是「需求 → 用例生成（本技能）→ 评审 → 执行 → 门禁裁决」。用例ID 贯穿追踪表与缺陷单；P0 标记、安全覆盖、结构化用例分别支撑发版门禁的「P0 归零、安全覆盖 ≥90%、执行率 100%」。仅当用户明确要求「结构化用例/Excel/导入测试管理工具」时，按 `references/cases.schema.json` 另产出 JSON。

## 验证与样例

- **Golden case（4 个）**：`examples/golden-case-login.md`（通用）、`golden-case-api-perf.md`（接口+性能+安全）、`golden-case-regression.md`（回归/变更）、`golden-case-layered.md`（分层生成+测试层次），各给出「输入需求片段 → 期望用例大纲」对照。纯大纲副本 `*.outline.md` 供机器校验。
- **机器校验**：生成 .md 后运行 `python scripts/validate_outline.py <文件.md>`，校验根节点唯一、层级连续、用例ID/优先级前缀、`#### 预期`、模糊词黑名单、测试层次值域、UTF-8、符号规范，并输出优先级/策略/层次分布与模糊预期统计。历史大纲可用 `--no-exec` 跳过 ID/前缀检查；`--require-layer` 强制每条标注层次；`--json` 输出结构化摘要供 CI 消费。全量回归：`python scripts/validate_outline.py examples/*.outline.md`；分层样例：`python scripts/validate_outline.py --require-layer examples/golden-case-layered.outline.md`。
- **自动化测试**：`python3 -m unittest discover -s tests -v`，覆盖分块阈值/重叠、需求切片/裁剪留痕、断点续接、层次校验、一致性 diff/manifest、交叉校验/语义回溯、语义质量/Schema 校验、历史大纲回归（29 项），以及输入格式声明/实现一致性、魔数识别、伪造扩展名拦截、OpenAPI JSON/YAML 解析、图片清单与异常提示（17 项），共 **46 项**。

## 已知限制

- token 为经验估算（CJK 1 字≈1 token，其余 4 字符≈1 token），非精确分词；
- 分块/切片依赖 Markdown 标题边界，无标题的纯段落或扫描件需先补章节结构；
- 裁剪强制留痕，涉及精确文案/错误码时须按 `[已裁剪 … 原文见 路径:行号]` 回查，摘要不能替代原文；
- 单元层用例需代码级信息，PRD 单独无法覆盖，本技能仅产出框架并标注「待开发补充」；
- 阈值是经验值，项目可在 `chunk_requirement.py --max-tokens/--threshold` 覆盖并在 `chunk_manifest.json` 留痕；
- 语义回溯与一致性 diff 基于文本字面匹配，`difflib` 相似度是保守估计：同义改写（「15 分钟」vs「900 秒」）可能被判为漂移/无原文依据，需人工确认；
- 采样参数（seed/temperature/top_p）属 Agent 平台与模型调用层职责，本 Skill 无法设置，也不承诺逐字一致；仅保证前提可复现与一致率可度量；
- `validate_all.py` 的 traceability/schema 门禁在未提供 `--map`/`--cases` 时跳过（报告中标 SKIP），不视为失败。
- 图片内容提取依赖模型视觉或 OCR，脚本只做识别、尺寸解析与登记；OCR 结果须标注来源，图片与文字需求冲突须列入澄清清单，不臆断界面文案。
- YAML 解析为标准库最小子集（覆盖 OpenAPI 常见映射/列表/枚举/边界/$ref 写法），不支持复杂锚点、标签、多文档；遇到不支持写法会明确报错，建议改用 JSON 或修正缩进。
- 结构化用例 JSON（`cases.schema.json`）是输出产物，不能作为需求输入；`inspect_input.py` 会对非 OpenAPI 的 JSON 明确拒绝。

## 维护

新增规范、修改规范选择规则或调整层级的同步清单见 [MAINTENANCE.md](MAINTENANCE.md)。
