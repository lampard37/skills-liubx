---
name: prd-to-xmind-testcases
version: 2.3.0
description: 根据需求文档或 PRD 生成可导入 XMind 的测试用例思维导图大纲。需求文档由用户以文件路径或粘贴正文的方式提供，支持 .docx、.pdf、.txt、.md、.jpg、.jpeg、.png、.gif、.webp、.json、.yaml、.yml（图片走视觉/OCR 提取，OpenAPI 走接口清单解析）。按功能/模块拆分，每项下挂测试点（含用例ID+优先级+类型前缀、必填预期、建议步骤、可选前置条件、可选测试层次）。未提及专项时默认按通用测试规范（正向、反向、边界值、等价类、场景法、状态与流程、多条件组合）生成；明确要求接口/性能/回归/安全/兼容性测试，或需求属智能客服领域时，加载 references 内对应规范。长需求命中量化阈值或用户要求「分层生成/长文档分批处理/断点续接/测试金字塔」时，按分层生成规范做章节分块、逐 L1 循环生成、阶段摘要回灌与断点续接。当用户说「读取需求文件并生成测试用例」「生成思维导图测试用例」「需求转 XMind 测试点」「把 PRD 转成测试用例脑图」「生成接口/性能/回归/安全/兼容测试用例」「版本变更更新用例」「客服测试用例」「分层生成测试用例」「长文档分批处理」「断点续接」「单元/集成/端到端用例」「校验用例质量/一致性/可复现」「检查用例与需求是否匹配」「根据截图生成测试用例」「根据 OpenAPI 文档生成接口测试用例」等时使用。默认仅输出可导入 XMind 的大纲，不执行测试；用户明确要求时可另产出追踪基线、阶段进度与结构化用例（JSON）。生成后可用 `scripts/validate_all.py` 做结构+语义+追溯+Schema 一体化质量门禁。
---

# 需求/PRD → XMind 测试用例

根据需求文档或 PRD 生成**可直接导入 XMind** 的测试用例大纲，保证覆盖全、结构清晰、格式省事。

## 输入方式

需求文档由用户提供：以 `@` 附加文件、给出**任意文件路径**，或直接**粘贴正文**。不设固定需求目录，避免把文件复制进 Skill 安装目录。

- **支持格式**：文字文档 `.docx`、`.pdf`、`.txt`、`.md`；图片 `.jpg`、`.jpeg`、`.png`、`.gif`、`.webp`；OpenAPI 接口文档 `.json`、`.yaml`、`.yml`（须含顶层 `openapi`/`swagger`）。
- **指令示例**：「根据这份 PRD 生成思维导图测试用例」（附文件或给路径）、「把下面的需求转成测试用例」（粘贴正文）。
- 用户提供多个文件但未指定处理哪个时，先列出文件名请用户选择，再按用户选择读取并生成。

## 工作流

1. **获取输入**：用户提供需求文档的**文件路径**或**粘贴正文**。若做接口/性能/回归等专项，按下方「测试用例设计规范」加载对应规范。
2. **识别与读取内容**：先运行 `python scripts/inspect_input.py <文件...> --json` 做扩展名白名单 + 内容魔数 + 结构三重校验，按 `detected_category` 分流：文字文档 → 文本层提取（.docx/.pdf 文本层为空判**疑似扫描件/图片型**，提示提供可复制文本版或先 OCR）；图片 → `python scripts/prepare_image.py <图片...> --out <图片清单.json> --json` 登记，再由模型视觉能力或 OCR 提取文字（**不得当文本直接读**，提取结果在追踪矩阵标注来源图片与区域）；OpenAPI → `python scripts/parse_openapi.py <spec> --out-json <接口清单.json> --out-md <接口清单.md> --json` 解析，按接口规范映射测试点。识别失败（退出码 1）即停止，不静默继续。规则见 [references/input-formats-standard.md](references/input-formats-standard.md)。
3. **需求可测性评审（门禁）**：按 [references/requirement-map-template.md](references/requirement-map-template.md) 的「需求澄清清单」方法，先审视需求条目是否可测，产出带编号的澄清清单（歧义/冲突/缺失/不可测）；严重度为「阻断」的问题须先请用户澄清，不臆断、不带病生成。
4. **解析功能/模块与分块判定**：按 [references/testcase-structure.md](references/testcase-structure.md) 的「功能提取」方法，先编号列出需求的所有可测条目，形成「需求条目 ↔ L1 ↔ L2 追踪矩阵」，未映射项显式标注原因。按 [references/layered-generation-standard.md](references/layered-generation-standard.md) A1 的量化阈值（估算 token > 12,000 / 可测条目 > 60 / 正文 > 30,000 中文字 / PDF > 20 页，任一命中）判定是否分块：未命中走一次性流程；命中则运行 `python scripts/chunk_requirement.py <需求.md> --out-dir <目录>` 落盘块清单与块文件，先让用户确认功能清单。追踪矩阵按 [references/requirement-map-template.md](references/requirement-map-template.md) 落盘为 `.requirement_map.md` 基线。
5. **生成大纲（大文档按逐 L1 循环）**：按层级唯一权威 [references/testcase-structure.md](references/testcase-structure.md) 的 L0–L3 生成；格式严格遵循 [references/xmind-outline-format.md](references/xmind-outline-format.md)。**每条测试点（L2，`###`）标题须含用例ID与优先级，且下必须有 `#### 预期`（可判定条件）**，字段编码见 [references/executable-testcase-standard.md](references/executable-testcase-standard.md)，优先级见 [references/priority-risk-standard.md](references/priority-risk-standard.md)。命中分块阈值时改按 [references/layered-generation-standard.md](references/layered-generation-standard.md) A3 循环：每个 L1 用 `python scripts/context_slice.py <需求.md> --l1 "<模块名>" --max-tokens 3000` 只取相关需求片段 → 仅生成该 L1 的 L2 并追加写大纲 → 按 [references/stage-summary-template.md](references/stage-summary-template.md) 落盘 `.stage_summary.md` → `python scripts/gen_progress.py mark --l1 "<模块名>" --cases <N> --summary <摘要路径>` → `next` 取下一 L1。测试金字塔层次按 layered-generation-standard B 用可选 `#### 测试层次` 标注（缺省按系统层）。**输出为 Markdown (.md)**；仅在用户明确要求时输出 OPML。
6. **自检（交付门禁）**：按 [references/self-check-checklist.md](references/self-check-checklist.md) 逐条核对功能覆盖、策略覆盖、结构合规、预期必填、用例ID/优先级完整；运行 `python scripts/validate_outline.py <生成文件.md>` 做结构与明显错误校验（含模糊预期词检查与质量摘要）。**有 `.requirement_map.md` 基线或需语义质量校验时，运行 `python scripts/validate_all.py --outline <大纲.md> --map <.requirement_map.md> --source <需求.md>` 做一体化门禁**（结构 + 逻辑完整性/可执行性 + 需求交叉校验/语义回溯；有 JSON 时加 `--cases`）。按 [references/quality-metrics.md](references/quality-metrics.md) 统计需求覆盖率等度量，覆盖率 <100% 或缺席必填字段须回退步骤 4–5 补齐后再输出。任一项未通过不带病交付。
7. **交付**：输出完整 .md 内容并保存为 .md 文件（如与原需求文档同目录），说明「XMind → 文件 → 导入 → Markdown → 选择该 .md 文件」即可导入；并显式提供「确认 / 补充某模块 / 变更更新」的修订入口。**默认交付物仍为大纲 .md**；仅当用户明确要求「结构化用例/Excel/导入测试管理工具」时，按 [references/cases.schema.json](references/cases.schema.json) 另产出 JSON（见「流程适配与可选输出」）。

### 需求变更与增量更新

用户给出变更说明或新版本需求时：读取旧 `.requirement_map.md` 基线，与新旧「需求功能点 ↔ L1 ↔ L2 追踪矩阵」做 diff，仅更新受影响的 L1/L2 并保留编号（变更后加 `@vN` 后缀），未变更模块用例保留；按 [references/regression-testcases-standard.md](references/regression-testcases-standard.md) 标注冒烟、变更影响与继承关系，按 [references/quality-metrics.md](references/quality-metrics.md) 统计变更保留率。

## 格式与结构

- **层级与字段（唯一权威）**：见 [references/testcase-structure.md](references/testcase-structure.md)。四层固定：`#` 根 / `##` 功能 L1 / `###` 测试点 L2 / `####` 步骤或预期 L3；测试点固定为 `###`，`####` 只放步骤/预期/前置条件/类型/测试层次，**预期必填**。测试点标题须含用例ID与优先级，编码见 [references/executable-testcase-standard.md](references/executable-testcase-standard.md)；测试层次为可选 L3，规则见 [references/layered-generation-standard.md](references/layered-generation-standard.md) B。
- **XMind 导入格式**：见 [references/xmind-outline-format.md](references/xmind-outline-format.md)。默认输出 **Markdown (.md)**，XMind 通过「文件 → 导入 → Markdown」导入；不支持 .txt 导入与文本粘贴。用户明确要求时可输出 OPML（完整规范见该文件）。
- **输入识别与解析**：见 [references/input-formats-standard.md](references/input-formats-standard.md)；脚本 `scripts/inspect_input.py`（统一识别/校验）、`scripts/parse_openapi.py`（OpenAPI→接口清单）、`scripts/prepare_image.py`（图片清单登记）。格式清单以本文「输入方式」为单一事实源，与脚本白名单由测试锁定一致。
- **生成后自检**：见 [references/self-check-checklist.md](references/self-check-checklist.md)；机器校验脚本 `scripts/validate_outline.py`（结构/明显错误/质量摘要）、`scripts/validate_quality.py`（逻辑完整性/可执行性）、`scripts/validate_traceability.py`（需求交叉校验/语义回溯）、`scripts/validate_cases_json.py`（Schema）、统一入口 `scripts/validate_all.py`；度量见 [references/quality-metrics.md](references/quality-metrics.md)；稳定性见 [references/reproducibility-standard.md](references/reproducibility-standard.md)。

## 测试用例设计规范（按需加载 · 单一事实源）

**本节是规范选择规则的唯一定义处**，其余文档只引用不重复判定逻辑，避免多处漂移。各类规范可叠加，层级结构一律以 [references/testcase-structure.md](references/testcase-structure.md) 的 L0–L3 为准。

| 触发条件 | 加载规范 | 说明 |
|---|---|---|
| **所有用例（默认必叠加）** | [executable-testcase-standard.md](references/executable-testcase-standard.md) + [priority-risk-standard.md](references/priority-risk-standard.md) | 用例ID/优先级/类型/前置条件字段；P0–P4 判定矩阵与风险分级 |
| 未提任何专项（默认） | [general-testcases-standard.md](references/general-testcases-standard.md) | 通用策略：正向/反向/边界值/等价类/场景法/状态与流程/多条件组合，各有最小数量门槛 |
| 明确要求接口测试 | [api-testcases-standard.md](references/api-testcases-standard.md) + 通用 | 请求/参数、响应/错误码、鉴权/权限、幂等/并发 |
| **上传 OpenAPI 接口文档（.json/.yaml/.yml）** | [input-formats-standard.md](references/input-formats-standard.md) + [api-testcases-standard.md](references/api-testcases-standard.md) | `parse_openapi.py` 解析为接口清单，按参数/错误码/鉴权维度生成 |
| **上传图片（截图/原型图）作为需求** | [input-formats-standard.md](references/input-formats-standard.md) + 通用 | `prepare_image.py` 登记后由视觉/OCR 提取，标注来源；与文字冲突进澄清清单 |
| 明确要求性能测试 | [performance-testcases-standard.md](references/performance-testcases-standard.md) + 通用 | 指标/基线、场景类型、瓶颈/降级、通过标准 |
| **接口与性能同时要求** | api + performance + 通用 | 以功能/模块为共同骨架：每个接口下先列功能/接口测试点，再列性能测试点；同一字段冲突时以接口文档定义为准，不重复冗余 |
| 明确要求回归 / 变更影响 / 冒烟 | [regression-testcases-standard.md](references/regression-testcases-standard.md) + 通用 | 冒烟标识、变更影响标注、旧用例继承与追溯 |
| **明确要求安全测试，或需求涉及会话/用户数据/权限/外部渠道（R0/R1）** | [security-testcases-standard.md](references/security-testcases-standard.md) + 通用 | 鉴权/越权/注入/XSS/CSRF/敏感信息/业务 abuse，对齐 OWASP Top 10 |
| 明确要求兼容性测试，或需求涉及多端/多浏览器/多语言/时区/弱网 | [compatibility-testcases-standard.md](references/compatibility-testcases-standard.md) + 通用 | 兼容矩阵 + pairwise 降维 |
| **需求属智能客服 / 客服工作台 / 联络中心领域** | [customer-service-scenarios-standard.md](references/customer-service-scenarios-standard.md) + 通用 | 会话生命周期、渠道转接、机器人转人工、SLA、多语言、消息幂等的领域场景检查库 |
| **命中分块阈值 / 用户要求分层生成、长文档分批处理、断点续接** | [layered-generation-standard.md](references/layered-generation-standard.md) A + [context-management-standard.md](references/context-management-standard.md) | 量化分块阈值、逐 L1 循环、阶段摘要回灌、上下文裁剪与断点续接（脚本：`chunk_requirement.py` / `context_slice.py` / `gen_progress.py`） |
| **用户要求测试金字塔 / 单元、集成、系统、端到端用例** | [layered-generation-standard.md](references/layered-generation-standard.md) B + 通用 | 四层定义、触发条件、可选 `#### 测试层次` 标注、层次覆盖率；默认按系统层且不影响历史大纲 |
| **要求校验一致性/可复现、技能回归** | [reproducibility-standard.md](references/reproducibility-standard.md) | 确定性契约 + `check_consistency.py diff/manifest` + 一致性度量阈值 |
| **交付前质量门禁（结构/语义/追溯/Schema）** | [self-check-checklist.md](references/self-check-checklist.md) + [quality-metrics.md](references/quality-metrics.md) | `validate_all.py` 编排四路校验；前提基线见 `requirement-map-template.md` |

## 输入质量约束

支持扩展名不等于能解析任意内容。读取前先判定，不满足时走下方「失败处理」，不静默生成空/错用例：

- **扩展名与内容不符**：`inspect_input.py` 魔数校验不通过 → 疑似伪造/损坏，拒绝进入生成流程；
- **扫描件 / 图片型 PDF**：文本层为空 → 提示 OCR 或提供可复制文本版；
- **图片附件**：脚本只做识别与登记，内容由视觉/OCR 提取并标注来源；与文字冲突列入澄清清单；
- **OpenAPI 结构缺失**：顶层无 `openapi`/`swagger` 或无 `paths` → 提示确认；结构化用例 JSON 不能作为需求输入；
- **超大文档**：按 [references/layered-generation-standard.md](references/layered-generation-standard.md) A1 的量化阈值判定（token > 12,000 / 条目 > 60 / 中文 > 30,000 字 / PDF > 20 页），命中即按章节分块、逐 L1 生成，先确认功能清单再展开测试点；
- **非 UTF-8 的 .txt/.md**：提示转 UTF-8 后再读；
- **空文件 / 正文为空**：提示文件为空，要求补充内容。

## 失败处理（异常回退）

| 场景 | 检测 | 提示 / 回退动作 |
|---|---|---|
| 文件不存在 / 路径错误 | 路径不可读 | 明确提示未找到文件，请用户重新提供文件或粘贴正文 |
| 格式不支持（.doc/.xlsx/.bmp 等） | 扩展名不在清单 | 列出支持格式 .docx/.pdf/.txt/.md/.jpg/.jpeg/.png/.gif/.webp/.json/.yaml/.yml，请用户转换 |
| 扩展名与内容不符 | `inspect_input.py` 的 `ext_matches_content=false` | 判为疑似伪造/损坏，拒绝进入生成流程，请重新提供文件 |
| OpenAPI 结构缺失 / 解析失败 | `openapi_detected=false` 或 `parse_openapi.py` 返回 1 | 提示确认是否为含 `openapi`/`swagger` 与 `paths` 的接口文档；结构化用例 JSON 不能当需求输入 |
| 图片无法辨认 | `prepare_image.py` 告警或模型判定内容不清 | 尺寸告警提示人工确认；内容列入澄清清单，不臆断界面文案 |
| 多文件未指定 | 用户给了多个文件 | 列出文件名请用户选择，不擅自全量生成 |
| 内容为空 | 提取文本为空 | 提示正文为空，要求补充内容 |
| 需求自相矛盾 / 歧义 | 同一约束前后冲突 | 指出冲突处，请用户澄清后再生成，不臆断 |
| 输出保存失败 | 目标路径不可写 | 提示改存备选路径或直接在对话输出 .md 内容 |
| 自检不通过 | 自检清单存在未勾选项 | 回退步骤 4–5 补齐后重出，不带病交付 |
| 分块失败 / 非 UTF-8 | `chunk_requirement.py` 返回非零 | 按「非 UTF-8 的 .txt/.md」提示转码；空正文提示补充，不生成空块 |
| 进度文件损坏 | `gen_progress.py status` 报错 | 停止生成，从 `.stage_summary.md` 与已落盘大纲重建进度并人工确认，不臆断续接 |
| 上下文预算超限 | 切片脚本输出 `[警告：根节点与标题已超 token 上限]` | 缩小 `--max-tokens` 无效时，回退步骤 3 缩小 L1 粒度或人工拆分章节；无痕丢弃禁止 |
| 交叉校验失败（追踪缺口/幽灵引用/覆盖率<100%/阻断澄清未闭环） | `validate_traceability.py` 返回 1 | 回退步骤 3–5 补追踪矩阵/澄清后再交付，不臆断、不带病交付 |
| 语义质量校验失败（模糊表述/ID 重复/缺预期） | `validate_quality.py` 返回 1；`--strict` 时告警也算失败 | 按错误明细逐条修复用例；告警项人工确认后按需处理 |
| 结构化用例 schema 校验失败 | `validate_cases_json.py` 返回 1 | 按错误明细补齐必填字段/修正枚举与 ID 格式 |
| 重跑一致性不达标 | `check_consistency.py diff` 返回 1 | 先比对 `manifest` 确认前提一致；前提一致仍不达标则检查规范加载/排序是否稳定 |

## 分层生成与上下文管理支持状态（v2.1.0）

| 能力 | 状态 | 实现依据 |
|---|---|---|
| 输出结构分层（L0–L3） | 完整支持 | `references/testcase-structure.md` |
| 生成过程分层（分块/逐 L1 循环/续接） | 完整支持 | `references/layered-generation-standard.md` A + `scripts/chunk_requirement.py` + `scripts/gen_progress.py` |
| 测试金字塔分层（单元/集成/系统/端到端） | 完整支持 | `references/layered-generation-standard.md` B + `validate_outline.py --require-layer` |
| 按需加载（规范文档） | 完整支持 | 上方「测试用例设计规范」单一事实源 |
| 按需加载（需求正文） | 完整支持 | `scripts/context_slice.py --l1` |
| 分阶段处理 | 完整支持 | A3 循环协议 + `gen_progress.py init/next/mark` |
| 结果摘要（阶段间压缩） | 完整支持 | `references/stage-summary-template.md` + `.stage_summary.md` |
| 上下文裁剪 | 完整支持 | `references/context-management-standard.md` + `context_slice.py --max-tokens` |

## 防幻觉、稳定性与结果校验（支持状态 · v2.2.0）

| 能力 | 状态 | 触发条件 | 实现依据 |
|---|---|---|---|
| 需求可测性评审门禁 | 完整支持 | 所有生成 | `SKILL.md` 步骤 3 + `requirement-map-template.md` 澄清清单 |
| 模糊预期词检查 | 完整支持 | 所有生成 | `validate_outline.py` 黑名单（24 词，含同义） |
| 单一事实源防漂移 | 完整支持 | 维护技能时 | `MAINTENANCE.md` + 验证清单 |
| golden case 回归 | 完整支持 | 升版/改规范时 | `examples/` 4 个 + `tests/`（29 项） |
| 重跑一致性比对 | 完整支持 | 要求一致性/可复现、CI 双跑 | `scripts/check_consistency.py diff/manifest` + `reproducibility-standard.md` |
| 采样参数固定 | 平台层能力（Skill 不承诺） | 平台支持时 | `reproducibility-standard.md` 第五节；改用 manifest 固化前提 + diff 度量 |
| 语义回溯原文校验 | 完整支持 | 有 `.requirement_map.md`，涉及精确文案/数值 | `scripts/validate_traceability.py` |
| 与需求匹配·交叉校验 | 完整支持 | 有 `.requirement_map.md` | `validate_traceability.py`（ID 双向、覆盖率实算、阻断澄清拦截） |
| 逻辑完整性/可执行性 | 完整支持 | 所有生成（建议） | `scripts/validate_quality.py`（ID 去重、步骤/预期、前置、可判定性、策略门禁） |
| 明显错误检查 | 完整支持 | 所有生成 | `validate_outline.py`（结构/UTF-8/层次值域） |
| 自动语义比对 | 完整支持 | 有 `--source` 需求原文 | `validate_traceability.py` 关键 token 回溯 |
| 断言可执行验证 | 完整支持 | 有结构化 JSON 时 | `scripts/validate_cases_json.py`（schema draft-07 子集） |
| 一体化门禁 | 完整支持 | 交付前/CI | `scripts/validate_all.py`（编排四路校验） |

> **能力边界**：本技能不控制模型采样参数（seed/temperature 属平台层），不承诺逐字一致；一致性以可量化指标 + 阻断门禁交付，详见 [references/reproducibility-standard.md](references/reproducibility-standard.md)。

## 流程适配与可选输出（不改变生成主流程）

本技能在 QA 流程中的位置：**需求 → 用例生成（本技能）→ 评审 → 执行 → 门禁裁决**。本技能只负责产出「可支撑门禁的用例资产」，不执行测试、不做门禁裁决。

- **唯一事实源**：大纲 .md 是用例的权威来源；执行状态记在执行追踪表（CSV/工具），两者靠用例ID（`TC-xxx-nnn`）关联。
- **缺陷回流契约**：执行追踪表/缺陷单用用例ID 引用用例；缺陷回流用例标题加 `【缺陷回归·BUG-ID】`，编号沿用原用例ID 加 `@vN`（见 regression 规范）。
- **门禁口径对应**：本技能产出的 P0 标记、安全覆盖、结构化用例分别支撑「P0 归零、安全覆盖 ≥90%、执行率 100%」的判定；通过率 ≥80% 在执行阶段统计。口径详见 [references/quality-metrics.md](references/quality-metrics.md)。
- **可选结构化输出**：仅当用户明确要求「结构化用例 / Excel / 导入测试管理工具」时，按 [references/cases.schema.json](references/cases.schema.json) 从大纲派生 JSON；默认不产出，不改变「仅输出 XMind 大纲」的默认行为。
- **可选分层产物**（命中分块阈值或显式要求时）：`chunk_manifest.json`（块清单）、`slice_<模块码>.md`（需求切片）、`.stage_summary.md`（阶段摘要）、`.gen_progress.json`（断点进度）；均为旁路资产，不进入 XMind 大纲，详见 [references/context-management-standard.md](references/context-management-standard.md) 第五节。
