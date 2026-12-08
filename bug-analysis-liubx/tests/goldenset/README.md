# B3 goldenset — 分析正确性评测基线

> 借鉴实战 goldenset 三件套（输入 + 期望输出 + 实际产出成对留存），补齐 liubx "有结构门禁但缺分析正确性评测基线"的缺口，形成"结构门禁 + 正确性评测"双轨。

## 三件套结构

```
tests/goldenset/cases/<case>/
├── input.md           ① 输入样本（缺陷描述）
├── golden-report.md   ② 期望产出（公认正确的分析报告，须过门禁）
└── expect.json        ③ 期望字段断言（sev/pri/evidence_level/root_category/gate_verdict）
```

## 评测方式（离线）

```bash
python3 scripts/check_goldenset.py
```

对每个 case 做两层校验：
1. **结构层**：golden-report.md 跑真实门禁 `validate_report.py`，须无 FAIL。
2. **正确性层**：用 A3 断言器抽取字段，须与 expect.json 逐项一致。

任一层不符 → 该 case FAIL；全部通过 → `GOLDENSET: N/N cases pass`。

## 用例来源与维护

- `payment-504`：后端支付域，SEV1/P1/性能资源；`conversation-status`：智能客服域，SEV1/P0/编码逻辑。
- golden-report 基于 `assets/examples/` 的门禁通过样例，代表"标准正确答案"。
- 新增 case：复制目录 → 写 input.md → 放 golden-report.md → 用 expect.json 声明期望结论 → 跑 checker 验证。
- 与 `quality-metrics.md` 的"根因准确率"指标对应：goldenset 提供可复算的评测集，后续接入 CI 回归。

## 边界

- goldenset 校验的是"黄金答案"自身的一致性（门禁+结论断言），不是自动给任意 LLM 产出打分。
- 给任意产出打分用 A3 harness（`tests/cross_llm/harness.py --case`），二者组合成完整评测链。
