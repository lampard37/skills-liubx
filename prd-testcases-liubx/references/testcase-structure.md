# 测试用例思维导图结构规范

保证**覆盖全**、**结构清晰**：按功能/模块划分，每个功能下挂若干测试点，每个测试点包含标题与简要步骤/预期。

> **本文件是层级结构的唯一事实源（single source of truth）**。层级只允许 L0–L3 四层，其他任何规范文件的示例与说明都必须与本文一致；如发现冲突，以本文为准并同步修订对方文件。

## 层级结构（唯一权威定义）

| 层级 | Markdown | XMind 节点 | 含义 | 是否必填 |
|------|----------|-----------|------|---------|
| L0 | `#` | 中心主题（根节点） | 「测试用例」或「[产品/项目名] 测试用例」 | 必填，且全文仅 1 个 |
| L1 | `##` | 一级分支 | 功能/模块，与需求功能点一一对应 | 必填，≥1 个 |
| L2 | `###` | 二级分支 | 测试点（标题即用例名） | 必填，每个 L1 ≥1 个 |
| L3 | `####` | 三级分支 | 每个测试点的「步骤」「预期」「前置条件」「类型」「测试层次」子节点 | **预期必填**；步骤建议填；前置条件按需填；测试层次可选（缺省按系统层） |

**关键约定（消除层级歧义）**：
- `####` 只表示 L3（步骤/预期/前置条件/类型/测试层次），**绝不**表示测试点；测试点固定用 `###`。
- 「步骤」「预期」「前置条件」「类型」「测试层次」用 `####` 标题表示，其具体内容可作为 `####` 下的 `-` 列表项罗列；`-` 列表只用于描述内容，**不承担层级**。
- 每条 L2 测试点标题须含用例ID与优先级前缀（`TC-XXX-001 [P0] ...`），编码见 [executable-testcase-standard.md](executable-testcase-standard.md)；这不改变层级，仅丰富标题。
- 不得在 L1 与 L2 之间插入额外的子功能层；确需分组时用多个 L1 拆分，保持层级数固定为 4。
- 层级映射的完整语法与示例见 [xmind-outline-format.md](xmind-outline-format.md)，两处示例必须一致。

## 功能/模块（L1）提取原则 —— 可验证

把「不遗漏」从口号升级为**可核对的追踪矩阵**：

1. **先列需求条目清单**：扫描需求文档，逐一编号列出所有可测条目（一级/二级标题、功能点、用户故事、字段约束、错误码、状态、分支），每项一个编号（如 `R-001`），颗粒度到「可测」为止。
2. **再建映射**：把每个需求条目映射到唯一一个 L1 节点，并进一步映射到覆盖它的 L2 测试点编号，形成「需求条目 ↔ L1 ↔ L2 追踪矩阵」，按 [requirement-map-template.md](requirement-map-template.md) 落盘为基线。
3. **核对完整性**：
   - 每个需求条目必须能被追溯到至少 1 个 L2 测试点，覆盖率 = 已覆盖条目 / 可测条目总数，目标 100%（见 [quality-metrics.md](quality-metrics.md)）；
   - 未映射的条目须显式标注原因（如「非测试范围：纯展示文案」），不得静默丢弃；
   - 输出前按矩阵逐条核对 L1 与 L2 覆盖情况，覆盖率 <100% 不得交付。
4. **划分口径**：若文档有章节/目录，优先与之对齐；若没有，按「用户可感知的功能块」或「开发/产品提到的模块」划分。
5. **命名**：与文档中用语一致，便于追溯。
6. **大文档与变更**：
   - 命中量化阈值（token > 12,000 / 条目 > 60 / 中文 > 30,000 字 / PDF > 20 页）的超大需求，按 [layered-generation-standard.md](layered-generation-standard.md) A 分块、逐 L1 生成、阶段摘要回灌与断点续接；先落盘「功能清单」让用户确认，再展开各 L1 的 L2 测试点；
   - 需求变更时对比新旧功能清单，仅更新受影响的 L1/L2 并保留编号，未变更模块用例保留（详见 [regression-testcases-standard.md](regression-testcases-standard.md)）。

## 测试点（L2）编写原则

- **标题**：固定格式 `TC-{模块码}-{序号} [{优先级}] {策略词}-{场景}`，如 `TC-LOGIN-001 [P0] 正向-正确账号密码登录`；编号与优先级规则见 [executable-testcase-standard.md](executable-testcase-standard.md) 与 [priority-risk-standard.md](priority-risk-standard.md)。
- **覆盖类型**：见下方「规范选择」；每条测试点必须有 L3 子节点，其中**至少一条「预期」必填**；依赖特定环境/账号/配置/数据时补 `#### 前置条件`；需区分测试金字塔层次时补 `#### 测试层次`（值域见 [layered-generation-standard.md](layered-generation-standard.md) B，缺省按系统层）。
- 层级一律由 `#`～`####` 表达，`-` 仅用于 `####` 之下罗列多条同类型内容。

## L3 步骤 / 预期编写原则 —— 预期必填

- **为什么必填**：没有可判定的预期，用例就无法判定通过/失败，成为「标题党」，直接损害可验证性。
- **预期（必填）**：每条 L2 测试点下至少 1 条 `#### 预期`，须给出**可判定条件**——状态变化、关键数据、提示文案、错误码、不写库/不改变状态等；禁止「体验流畅」「表现正常」这类不可判定表述。
- **步骤（建议填）**：`#### 步骤` 简述关键操作；复杂场景才展开，简单场景可并入预期描述，但预期节点不可省略。
- **接口/性能场景**：预期须对齐 [api-testcases-standard.md](api-testcases-standard.md)（HTTP 状态码 + 断言相关字段）与 [performance-testcases-standard.md](performance-testcases-standard.md)（通过标准）。

## 规范选择（单一事实源见 SKILL.md）

规范选择规则**只在 SKILL.md「测试用例设计规范」一节定义一次**，本文不重复判定逻辑，只列加载入口：

- 所有用例必叠加 → [executable-testcase-standard.md](executable-testcase-standard.md)（字段）与 [priority-risk-standard.md](priority-risk-standard.md)（优先级）；
- 默认（未提专项）→ [general-testcases-standard.md](general-testcases-standard.md)；
- 明确接口 → [api-testcases-standard.md](api-testcases-standard.md)；
- 明确性能 → [performance-testcases-standard.md](performance-testcases-standard.md)；
- 接口 + 性能同时 → 两者都加载（详见 SKILL.md 的组合分支）；
- 回归 / 变更影响 / 冒烟 → [regression-testcases-standard.md](regression-testcases-standard.md)；
- 安全 / 会话数据权限 → [security-testcases-standard.md](security-testcases-standard.md)；
- 兼容 / 多端多语言 → [compatibility-testcases-standard.md](compatibility-testcases-standard.md)；
- 智能客服领域 → [customer-service-scenarios-standard.md](customer-service-scenarios-standard.md)；
- 分层生成 / 长文档 / 断点续接 → [layered-generation-standard.md](layered-generation-standard.md) A + [context-management-standard.md](context-management-standard.md)；
- 测试金字塔层次 → [layered-generation-standard.md](layered-generation-standard.md) B。

各规范可叠加（如接口测试时仍含边界值、场景等）；**层级结构一律以本文 L0–L3 为准**。追踪基线模板见 [requirement-map-template.md](requirement-map-template.md)，度量见 [quality-metrics.md](quality-metrics.md)。

## 限定词留痕规则（防止无声跳过）

规范中的「若需求有定义」「若业务允许」「在适用时」等限定词，判定为**不适用**时必须在输出中注明原因（如「不适用：需求未定义该字段上限」）；无法确认时按保守策略设计并标注「待确认」。**禁止无声跳过**——每一次省略都必须是可审查的显性决策。

## 示例（对应 XMind 大纲，4 层结构）

```markdown
# 测试用例-XX产品

## 登录模块

### TC-LOGIN-001 [P0] 正向-正确账号密码
#### 前置条件
- 账号 test001 已注册，测试环境
#### 步骤
- 输入正确账号密码，点击登录
#### 预期
- 进入首页，会话建立，无错误提示

### TC-LOGIN-002 [P1] 反向-错误密码
#### 步骤
- 输入错误密码，点击登录
#### 预期
- 提示「密码错误」，不跳转，账号未被锁定
```

导入后层级：中心「测试用例-XX产品」→ 一级「登录模块」→ 二级各测试点（标题含编号与优先级）→ 三级「前置条件/步骤/预期」。测试点固定为 `###`（二级），`####`（三级）只放步骤/预期/前置条件/类型——与上方层级表完全一致。
