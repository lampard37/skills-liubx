# A3 跨 LLM 一致性协议与脚手架（离线）

> **实测状态：未实测。** 本目录交付的是一致性**比对协议 + 离线 harness + 断言器 + 样例**。
> 真实的"多 LLM 生成"需要联网并调用各 LLM API，属 execute 档，未获授权不执行。
> 本脚手架只比对**已落盘**的多份报告，任何时候都不发起网络请求。

## 一、为什么需要

同一条缺陷输入，不同 LLM 按本 skill 分析后，SEV/PRI 定级、证据等级判断、根因类别归类可能漂移。
一致性是"企业级 skill 可复现"的关键质量维度，但需要真实多 LLM 产出才能实测。

## 二、比对维度（5 维）

| 维度 | 提取方式 | 一致判定 |
|------|----------|----------|
| sev | `严重级别与优先级` 章 SEV0-3 | 所有 LLM 取值相同 |
| pri | 同章 P0-3 | 同上 |
| evidence_level | `根因定位` 章最高证据等级 E1/E2/E3 | 同上 |
| root_category | `根因定位` 章受控根因类别关键词 | 同上 |
| gate_verdict | 真实门禁 `validate()` 的 PASS/FAIL | 同上 |

一致性 = 达成一致维度数 / 5。任一维度出现多值即为漂移点，输出逐 LLM 取值供定位。

## 三、使用流程（人工，联网步骤在外部完成）

1. 取 `cases/sample/input.md` 的缺陷输入（或新建 case 目录）。
2. **外部**：将该输入 + 本 skill 分别交给 N 个 LLM，产出报告，按 LLM 名存为
   `cases/<case>/outputs/<llm_name>.md`（此步需联网，不在本脚手架内）。
3. 在 `cases/<case>/expect.json` 写期望字段（可选）。
4. **离线**：`python3 tests/cross_llm/harness.py --case cases/<case>` → 输出一致性 JSON。
5. 将结果 JSON 归档，作"跨 LLM 一致性"指标数据源。

## 四、快速自测（无需任何 case）

```bash
python3 tests/cross_llm/harness.py --demo
```

demo 用两份合成报告（仅 SEV 不同）演示"SEV 漂移被检出"，全程无网络、无 LLM 调用。

## 五、门禁与度量

- 一致性目标值见 `docs/quality-metrics.md`（跨 LLM 一致性指标）。
- 该指标本轮为**未实测**（无真实多 LLM 产出）；待具备环境与授权后按第三节补测，
  不得将 demo 结果当作实测通过。
