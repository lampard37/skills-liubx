# 变更记录（CHANGELOG）

本文件记录 Skill 的版本变更。版本号遵循 `MAJOR.MINOR.PATCH`：
- MAJOR：层级结构或不兼容的规则变更；
- MINOR：新增规范/能力，向后兼容；
- PATCH：措辞修正、示例补全、自检项补充。

## 2.3.0 — 2026-12-06

扩展输入格式：在原有 `.docx/.pdf/.txt/.md` 基础上新增常见图片（`.jpg/.jpeg/.png/.gif/.webp`）与 OpenAPI 接口文档（`.json/.yaml/.yml`）。默认用法（需求 → XMind Markdown 大纲）、L0–L3 四层结构、预期必填、规范选择单一事实源均不变；新增能力以独立识别/解析脚本 + 可选规范实现，不触碰生成主流程。

### 输入格式扩展
- **格式清单**：SKILL.md「输入方式」扩至 12 种（文字 4 + 图片 5 + OpenAPI 3），同集合同顺序同步到 README、MAINTENANCE 与 `inspect_input.py SUPPORTED_EXTENSIONS`；由测试逐项锁定一致。
- **统一类型识别（新建 `scripts/inspect_input.py`）**：扩展名白名单 + 内容魔数 + 结构三重校验，防伪造扩展名；输出 `detected_category`/`pipeline` 报告；`--list-formats` 可查看代码侧清单；识别失败退出 1 并停止后续处理。
- **OpenAPI 解析（新建 `scripts/parse_openapi.py`）**：标准库实现 JSON + YAML 最小子集解析（不依赖 PyYAML），提取 info/paths/parameters/requestBody/responses/security/schemas，输出接口清单 JSON + Markdown，字段直接映射 `api-testcases-standard.md` 四个维度；非 OpenAPI 文档或错误缩进明确报错。
- **图片预处理（新建 `scripts/prepare_image.py`）**：魔数识别 JPG/PNG/GIF/WebP、文件头解析尺寸、SHA-256 清单登记；明确脚本只负责接收/识别/登记，内容由模型视觉或 OCR 提取并标注来源。
- **规范文档（新建 `references/input-formats-standard.md`）**：定义三类输入链路、图片视觉/OCR 分工、OpenAPI→用例映射、异常提示与「声明层 ↔ 识别层 ↔ 解析层 ↔ 生成层」一致性契约；格式白名单仍以 SKILL.md 为单一事实源，本文只引用。

### 流程与文档同步
- SKILL.md：description 补触发说法与格式清单；工作流步骤 2 改为「识别与读取内容」并按 `detected_category` 分流；输入质量约束新增魔数不符/图片/OpenAPI 结构三项；失败处理新增三行异常回退；规范表新增图片与 OpenAPI 两条触发；格式与结构新增脚本入口。
- README：新增「输入文件格式（支持状态 · v2.3.0）」表、脚本速查、两条使用示例、规范入口与限制说明（OCR 分工、YAML 子集、结构化用例 JSON 不能当输入）；测试数 29 → 46。
- MAINTENANCE：新增「输入识别/解析流程与一致性契约」单一事实源条目、格式扩展必须同步的 7 处清单、验证清单（12 脚本、46 项测试、一致性断言、链接检查）。

### 测试与验证
- 新建 `tests/test_input_formats.py`（17 项）：**SKILL.md 声明格式 ↔ 脚本白名单逐项一致性断言**、12 种格式识别、伪造扩展名/BMP/非 OpenAPI JSON/空文件拦截、OpenAPI JSON 与 YAML 嵌套参数/枚举/边界/$ref 提取、错误缩进拒绝、4 种图片尺寸与 SHA-256、golden 大纲回归、新脚本 `--help`。
- 开发中一致性断言先红后绿：SKILL.md 未更新时准确暴露 8 种格式声明缺失，同步后 17/17 通过。
- 终验修复：`validate_outline.py` 原手写参数解析把 `--help` 当文件路径导致退出 1，补 `-h/--help` 分支返回 0，使 12 个脚本 `--help` 全部符合 MAINTENANCE 验证清单；其他参数行为不变。

## 2.2.0 — 2026-12-06

基于「防幻觉/输出稳定」与「结果合理性校验」两机制评估，把此前标注为「弱 / 无」的能力点全部补齐为可交付门禁。默认用法（需求 → XMind Markdown 大纲）、L0–L3 四层结构、预期必填、规范选择单一事实源均不变；新能力以独立校验脚本 + 可选规范实现，不改动生成主流程。

### 机制一：防幻觉与输出稳定
- **重跑一致性比对（原「无」→ 完整支持）**：新建 `scripts/check_consistency.py`（`diff` 输出模块/ID Jaccard、场景/预期相似度、综合一致率与漂移清单，阈值默认 0.90 不达标返回 1；`manifest` 固化输入哈希+规范集+版本为前提清单）；新建 `references/reproducibility-standard.md` 定义确定性契约与度量口径。
- **采样参数固定（原「无」→ 平台层能力，明确边界）**：Skill 层无法设置 seed/temperature，规范第五节写明为平台责任，改以 manifest + diff 达成前提可复现与一致率可度量，不承诺逐字一致。
- **语义回溯原文校验（原「无」→ 完整支持）**：`validate_traceability.py` 抽取预期/步骤中的数字、错误码、引号文案等 token 与需求原文交叉比对，`--strict-source` 可升级为错误。
- **模糊词黑名单扩容**：`validate_outline.py` 黑名单由 11 词扩至 24 词（含同义）；新增 `--json` 的 `gate` 门禁字段供 CI 消费。

### 机制二：结果合理性校验
- **与需求匹配（原「弱」→ 完整支持）**：`validate_traceability.py` 实现追踪矩阵↔大纲 ID 双向校验（幽灵引用/追踪缺口）、覆盖率实算（<100% 报错）、阻断级澄清未闭环拦截，取代自填自审。
- **逻辑完整性/可执行性（原「弱」→ 完整支持）**：新建 `scripts/validate_quality.py`，Q1–Q10 覆盖 ID 去重、相似标题、步骤/预期非空（步骤建议填/预期必填分级）、前置充分性、步骤具体性、预期可判定信号、策略最小数量、组合留痕、优先级分布、模糊词二次校验。
- **自动语义比对（原「无」→ 完整支持）**：并入 `validate_traceability.py` 的 token 回溯。
- **断言可执行验证（原「无」→ 完整支持）**：新建 `scripts/validate_cases_json.py`，标准库实现 JSON Schema draft-07 子集（type/required/properties/items/enum/pattern/minItems）真正执行 `cases.schema.json`，并可与大纲 ID 交叉核对。
- **一体化门禁**：新建 `scripts/validate_all.py` 编排结构/质量/追溯/Schema 四路校验，统一报告与退出码。

### 开发中修复的真实缺陷（非放宽断言）
- `validate_quality.py` Q6 原用 `\b` 中文词边界（Python re 对中文无效）导致可判定预期误报，改为直接交替匹配；
- Q3 原把「缺步骤」判为 error，与「步骤建议填/预期必填」规范冲突，改为告警、仅缺预期报错；
- Q4 触发词去掉「账号」（登录场景必然出现，噪声过高）；
- `validate_quality.py` 原不支持 stdin `-`，补齐以与其他校验器一致；
- `validate_outline.py` 非 JSON 分支错误计数重复累加，已修正。

### 测试与文档同步
- 新建 `tests/test_quality_gates.py`（13 项），总测试数 16 → 29；
- SKILL.md（version/description/工作流步骤 6/规范表/支持状态表/失败处理/校验器清单）、README（版本/用法/支持状态表/脚本速查/已知限制/验证）、MAINTENANCE（单一事实源/同步清单/验证清单）、self-check（第八节）、quality-metrics（5 项新指标与回归口径）全部更新。

## 2.1.0 — 2026-12-06

补齐此前评估中「部分支持 / 不支持 / 弱支持」的全部分层生成与上下文管理能力。默认用法（需求 → XMind Markdown 大纲）、L0–L3 四层结构、预期必填、规范选择单一事实源均不变；新能力以叠加与可选产物实现。

### 生成过程分层（原「部分支持」→ 完整支持）
- 新建 `references/layered-generation-standard.md` A：量化分块阈值（token > 12,000 / 条目 > 60 / 中文 > 30,000 字 / PDF > 20 页）、块大小上限 4,000 token、块间重叠与章节边界规则、逐 L1 循环协议、断点续接协议。
- 新建 `scripts/chunk_requirement.py`：按阈值判定并分块，落盘块文件与 `chunk_manifest.json`；重叠计入预算，避免滚雪球。
- 新建 `scripts/gen_progress.py`：`init/status/next/mark` 管理逐 L1 状态，中断优先返回未完成模块；进度落盘 `.gen_progress.json`。

### 测试层次分层（原「不支持」→ 完整支持）
- layered-generation-standard B：单元/集成/系统/端到端四层定义、触发条件、层次映射与覆盖率口径（端到端/集成 100%，单元默认 N/A）。
- 可选 L3 节点 `#### 测试层次`；缺省按系统层，历史大纲无需改写。
- `validate_outline.py` 新增值域校验、`--require-layer`、`by_layer` 统计与 `--json` 结构化摘要。

### 上下文管理（原「弱支持 / 不支持」→ 完整支持）
- 新建 `references/context-management-standard.md`：按需加载（规范 + 需求正文）、分阶段处理、结果摘要、上下文裁剪四类机制；定义单轮上下文预算（≤6,000 token）、分层只读、滑动窗口与原文淘汰规则。
- 新建 `scripts/context_slice.py`：按 L1 取最小需求片段，保留全局约束，超预算按段裁剪并留 `[已裁剪 … 原文见 路径:行号]`，支持 `--manifest` 与 `--out`。
- 新建 `references/stage-summary-template.md`：≤500 token 的阶段间紧凑摘要模板，下一轮只读摘要不读上一轮原文。

### 测试与文档同步
- 新建 `tests/test_context_pipeline.py`（16 项 unittest）：阈值/重叠、裁剪留痕、断点续接、层次值域、历史大纲回归。
- 新增 golden case `golden-case-layered`（第 4 个），展示分层输出与阶段摘要。
- 同步更新 SKILL.md（version/description/工作流/规范表/输入约束/失败处理/支持状态表）、testcase-structure、executable、general、xmind-outline-format、self-check、quality-metrics、requirement-map、README、MAINTENANCE。

## 2.0.0 — 2026-12-06

基于「企业级标准差距评估」逐项整改，补齐可执行性、分级、安全/兼容、追溯与门禁支撑。默认用法（需求 → XMind Markdown 大纲）、L0–L3 四层结构、预期必填、规范选择单一事实源均保持不变；新增字段以标题前缀与可选 L3 节点实现。

### P0 阻断项
- **可执行字段**：新建 `references/executable-testcase-standard.md`，定义用例ID/优先级/类型/前置条件字段及编码；L2 标题统一 `TC-XXX-NNN [P0-P4] ...` 格式；`####` 扩展为可放前置条件/类型（仍为 L3，不改层级）。
- **优先级与风险**：新建 `references/priority-risk-standard.md`，P0–P4 判定矩阵 + R0–R3 风险分级 + 冒烟子集=P0；每条用例强制标优先级；对齐发版门禁口径。
- **安全规范**：新建 `references/security-testcases-standard.md`，鉴权/越权/注入/XSS/CSRF/敏感信息/业务 abuse，对齐 OWASP Top10；会话/数据/权限/R0/R1 模块强制加载。

### P1 严重项
- **客服场景库**：新建 `references/customer-service-scenarios-standard.md`（会话生命周期/渠道转接/机器人转人工/SLA/多语言/消息幂等），智能客服领域可选叠加。
- **覆盖率矩阵**：testcase-structure.md 把「功能点↔L1 映射」升级为「需求条目↔L1↔L2 追踪矩阵」；覆盖率目标 100%，<100% 不得交付。
- **需求可测性评审**：SKILL.md 工作流新增步骤 3「需求可测性评审」，产出带编号澄清清单，阻断项先澄清；待确认项汇总到根节点 L1。
- **兼容规范**：新建 `references/compatibility-testcases-standard.md`（渠道×浏览器×语言/时区×网络矩阵 + pairwise 降维）。
- **组合设计**：general 规范新增 2.7 多条件组合（判定表 / 正交 / pairwise），附适用判定与最小数量。
- **追溯基线**：新建 `references/requirement-map-template.md`，生成时落盘 `.requirement_map.md`（需求清单/追踪矩阵/澄清清单/覆盖率），变更时 diff；用例ID 加 `@vN` 版本后缀。

### P2 一般项
- **语义校验**：`scripts/validate_outline.py` 增加用例ID/优先级前缀检查、模糊预期词黑名单、优先级/策略分布统计与质量摘要；`--no-exec` 可跳过前缀检查兼容历史大纲。
- **结构化输出**：新建 `references/cases.schema.json`，定义可选结构化用例；默认仍只输出大纲，仅用户明确要求时派生 JSON。
- **质量度量**：新建 `references/quality-metrics.md`，定义 7 项度量与发版门禁口径；golden case 扩至 3 个（login / api-perf / regression）。
- **流程适配**：SKILL.md / README 新增 QA 生命周期位置、用例ID↔缺陷ID 契约、门禁口径对应关系。

### 同步修改
- SKILL.md（version/description/工作流/规范表/流程适配）、testcase-structure.md、general-testcases-standard.md、self-check-checklist.md、xmind-outline-format.md、README.md、MAINTENANCE.md、全部 golden case 样例。

## 1.2.0 — 2026-12-06

- 移除固定需求目录 `requirements/`（被判定为过度设计）：需求文档改为完全由用户以 `@` 文件 / 任意路径 / 粘贴正文提供，输入通道收敛为单一方式，删除原「需求文档目录」章节与双轨「方式 A/B」。
- 已安装副本中 `企业级B2C电商项目-需求说明书.pdf` 移至桌面保留（未删除）。
- 同步清理 README.md、SKILL.md、MAINTENANCE.md、xmind-outline-format.md 中的 `requirements/` 引用；失败处理中「重新列出 requirements/ 供选」改为「请用户提供文件或粘贴正文」。
- 输入来源变更属不兼容的规则调整，升 MINOR（1.2.0）。

## 1.1.1 — 2026-12-06

- 删除无用的空目录 `docs/`；需求文档统一存放于 `requirements/`。
- 修正 README 示例中的路径 `docs/需求.docx` → `requirements/需求.docx`，与 SKILL.md 定义的需求目录一致。

## 1.1.0 — 2026-12-05

基于成熟度评估（首次评估结论：不通过，成熟度 2 级）的整改版本，逐项补齐 P0/P1/P2 短板。

### 阻断项（P0）
- **P0-1 统一层级模型**：确立 `references/testcase-structure.md` 为层级唯一事实源，固定 L0–L3 四层（`###` 测试点、`####` 步骤/预期）；重写 `references/xmind-outline-format.md` 的层级表与示例，消除「4 层 vs 5 层」冲突。
- **P0-2 补齐失败处理契约**：SKILL.md 新增「输入质量约束」与「失败处理」两节，覆盖文件不存在、格式不支持、扫描件、多文件未指定、内容为空、需求矛盾、保存失败、自检不通过等分支；把 PDF 解析改为「文本层提取 → 疑似扫描件」两级判定。
- **P0-3 新增回归规范**：新建 `references/regression-testcases-standard.md`（冒烟标识、变更影响标注、旧用例继承、缺陷回流），并在 SKILL.md 与 testcase-structure.md 增加回归触发入口。

### 严重项（P1）
- **可验证性资产**：新建 `references/self-check-checklist.md` 与 `examples/golden-case-login.md`；SKILL.md 工作流新增「自检」步骤。
- **机器校验**：新建 `scripts/validate_outline.py`，校验根节点唯一、层级连续、预期必填、UTF-8 等。
- **L3 预期必填**：testcase-structure.md 将 L3 由「可选」改为「预期必填」，general/接口/性能规范对齐。
- **功能覆盖可验证化**：testcase-structure.md 增加「需求功能点 ↔ L1 映射清单」提取方法、大文档分块与变更增量机制。
- **等价类口径统一**：general 2.4 由「在适用时」改为「必须运用」并给出适用判定与最小数量；新增「限定词留痕规则」禁止无声跳过。

### 一般项（P2）
- **业务解耦**：接口规范中的 WhatsApp/坐席/conversation 等具体案例改为中性占位，明确接口路径须来自输入需求。
- **OPML 可执行化**：xmind-outline-format.md 补齐 OPML 层级映射、模板与导入步骤，不再是空头承诺。
- **版本治理与单一事实源**：SKILL.md frontmatter 加 `version`；规范选择规则收敛到 SKILL.md 一处，其余文档改为引用；新增 CHANGELOG.md 与 MAINTENANCE.md；定义「接口 + 性能」组合分支。

### 保持不变的约定
- Skill 名称、输入来源（requirements 目录 / 任意路径 / 粘贴）、支持格式集合、输出为可导入 XMind 的 Markdown、各规范的设计维度与层级语义均未改变。

## 1.0.0 — 初始版本

SKILL.md + 5 份 references 规范（结构 / XMind 格式 / 通用 / 接口 / 性能）。
