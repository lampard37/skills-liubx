# Changelog

本 skill 遵循语义化版本（MAJOR.MINOR.PATCH）。变更类型：Added / Changed / Fixed / Removed。

## [1.2.0] - 2026-12-06

### Added（补实测项）
- A1：新增 `scripts/bench_gate.py` 门禁性能基准 + `docs/perf-baseline.json`。实测 1MB 报告中位耗时 0.053s、内存峰值 16MB（阈值 2.0s/120MB），支持 `--check` 回归。
- A2：新增 `scripts/mutation_test.py` 变异测试（12 个变异算子，隔离临时树跑全量单测算杀伤率）+ `docs/mutation-baseline.json`。补齐 4 个覆盖盲区单测后杀伤率 8/12(67%)→12/12(100%)。
- A3：新增 `tests/cross_llm/` 跨 LLM 一致性协议 + 离线 harness + 断言器 + 样例 case + 单测。**真实多 LLM 生成为联网步骤，本轮未实测**，仅交付离线比对脚手架。
- 单测集 28 → 37（新增 4 个变异驱动用例 + 5 个 A3 harness 用例）。

### Added（实战资产借鉴 1-5 · 来源：外部 liubx skill）
- B1：`references/sql-snippets.md` 可执行排查 SQL 库（5 场景，只读/脱敏声明，示例域标注）。
- B2：`assets/examples/sample-error.log` (+ README) 已脱敏 14 行端到端日志样本，供 Step1/E1 演练。
- B3：`tests/goldenset/` 三件套 + `scripts/check_goldenset.py`，"结构门禁+正确性评测"双轨，2/2 case 通过。
- B4：`problem-deposition.md` 新增量化相似度对照表（L1/L2/L3 命中个数→高/中/低档，可复算）。
- B5：`domain-mapping-template.md` 第 2 章 + `customer-service-domain.md` + guide 新增"现象→模块速查表"槽位。

### Changed
- 重命名：本 skill 目录/标识由 `bug-analysis-pro` 改为 `bug-analysis-liubx`（SKILL.md frontmatter name、标题、文档自称同步）。CHANGELOG 中"借鉴来源 liubx"改述为"外部 liubx skill"，避免与新标识自指混淆。
- SKILL.md 版本升 1.2.0，资源导航登记全部新增资产。
- `quality-metrics.md` 新增性能/变异/跨LLM/正确性四项指标口径与数据源映射。
- CI (`test.yml`) 与 `run_tests.sh` 接入 goldenset / 一致性 / 性能回归 / 变异回归。
- `check_consistency.py` 新增 4 项新资产存在性与口径一致性校验（4→8 项），另加改名同步校验 name↔目录名（8→9 项）。

## [1.1.0] - 2026-12-06

### Added
- P0-1：`validate_report.py` 新增 PII/脱敏机器校验（手机号/身份证/银行卡/邮箱），命中即 FAIL 且脱敏回显，白名单保留尾号/traceId/错误码。门禁检查项 19 → 20。
- P0-4：新增 `tests/test_validate_report.py`（标准库 unittest，覆盖 4 函数正常/边界/反例）、`scripts/run_tests.sh` 一键回归、`.github/workflows/test.yml` CI 配置。
- P0-5：新增非客服域样例 `assets/examples/payment-service-sample-report.md`，验证方法论通用性。
- P1-4：新增 `references/domain-mapping-guide.md` 与 `assets/templates/domain-mapping-template.md`（领域映射契约，见下）。
- P1-2：新增反提示注入声明与金融红线熔断规则。
- P1-3：新增 Step0.5 历史资产检索与沉淀资产结构化规范。
- P2-5：新增 `docs/quality-metrics.md` 质量度量体系。

### Changed
- P0-2：E1 证据判定从字面匹配改为"E1 + 可追踪锚点（traceId/堆栈/日志/查询/复现）共现"校验，剔除否定语境（"无 traceId""经验判断"）。
- P0-3：SEV/PRI 判定改为语义等价多写法兼容，并限定在"严重级别与优先级"章节内判定。
- P1-1：统一四类口径——C 级输入处置（input-contract.md 为唯一权威）、SEV/PRI 写法（severity-priority-matrix.md 为唯一权威）、推测词表（脚本为主数据源，含"疑似"）、状态机（problem-deposition.md 六态为唯一权威，补回退/重开规则）。
- SKILL.md 适用边界改为任务轴 + 领域轴双声明，明确方法论通用、领域映射为必配组件；资源导航更新。

### Fixed
- P2-2：`validate_report.py` 捕获非 UTF-8/权限异常，统一 exit code 2 且不泄漏堆栈。
- P2-3：`extract_sections` 忽略代码块内 `##` 标题，`find_section` 规范化精确匹配优先。
- P2-4：复现编号正则收紧，避免"37 条消息"等数量行误判。
- P1-5：内容检查限定到对应章节 body；新增 `--write-back` 将门禁结果写回报告。

## [1.0.0] - 2026-12-05

- 初始版本：6 铁律 + 9 步分析流程 + 8 个 references + 2 模板 + 1 样例 + `validate_report.py`（19 项门禁）。
