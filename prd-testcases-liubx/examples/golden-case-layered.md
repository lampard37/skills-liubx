# Golden case：分层生成（长需求 + 测试金字塔）

演示「分块阈值 → 逐 L1 循环 → 阶段摘要回灌 → 断点续接」以及测试层次标注。纯大纲副本见 [golden-case-layered.outline.md](golden-case-layered.outline.md)。

---

## 输入需求片段

```markdown
# 客服工作台需求

## 全局约束
- 所有会话保留渠道标识；超时 15 分钟自动关闭；离线消息缓存 24 小时。

## 会话管理模块
### 发起会话
- 客户在在线/WhatsApp 渠道点击咨询后创建会话，可转人工坐席。
### 会话超时
- 15 分钟（900 秒）无消息则会话关闭，离线消息缓存 24 小时。

## 渠道转接模块
### 转接配置
- GET /api/v1/routing/config 返回渠道转接配置，按租户隔离。
```

## 触发条件与执行路径

| 条件 | 命中 | 执行动作 |
|---|---|---|
| 估算 token > 12,000 / 条目 > 60 / 字数 > 30,000 / PDF > 20 页 | 本示例假设命中（长文档） | `chunk_requirement.py` 分块 → `gen_progress.py init` 登记 L1 |
| 需求含跨渠道旅程 | 是 | 加载 customer-service-scenarios 规范，标注「端到端」层 |
| 需求含租户隔离接口 | 是 | 加载 api + security 规范，标注「集成」层 |

## 阶段摘要示例（第一轮 L1）

```markdown
## 1. 本轮处理的 L1
- L1 名称：会话管理模块
- 来源块：CHK-002（原文 L120–L260）
- 需求切片：slice_SESSION.md

## 2. 已确认的功能清单与关键约束
- 功能点：R-007 发起会话；R-008 超时 900 秒自动关闭
- 关键约束：渠道标识不可变；离线消息缓存 24 小时
- 采用的规范：general + customer-service-scenarios

## 3. 本轮产出
- 用例ID区间：TC-SESSION-001 ～ TC-SESSION-003；用例数 3
- 层次分布：系统 2、端到端 1
- 覆盖率变化：已覆盖 0/6 → 3/6

## 4. 未决与裁剪留痕
- 待确认项：无
- 裁剪记录：[已裁剪 320 字，原文见 需求.md:L210]

## 5. 下一步
- 下一 L1：渠道转接模块
- 恢复提示：从 .gen_progress.json 的 next 继续
```

## 期望用例大纲（L0–L3 四层不变）

见 [golden-case-layered.outline.md](golden-case-layered.outline.md)，其中：
- L2 标题含用例ID与优先级前缀；
- `#### 测试层次` 为可选 L3 节点，值域为 单元/集成/系统/端到端（或 UNIT/INTEG/SYS/E2E）；
- 系统层 2 条、端到端层 1 条、集成层 2 条；
- 全部预期可判定，无模糊词。

## 校验方式

```bash
python scripts/validate_outline.py --require-layer examples/golden-case-layered.outline.md
python scripts/validate_outline.py --json examples/*.outline.md
python3 -m unittest discover -s tests -v
```
