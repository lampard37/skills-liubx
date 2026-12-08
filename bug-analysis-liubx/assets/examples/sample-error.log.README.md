# 真实端到端日志样本（已脱敏 · 示例域：智能客服）

> 借鉴实战排查资产：liubx 原有样例全是"成品报告"，缺原始日志 fixture，导致 E1 证据分级无法拿真实日志演练。本文件补齐这一缺口。

## 用途

- **Step 1 事实锁定演练**：从日志中只提取可观测事实（时间、服务、状态、错误码），不带推测词。
- **Step 3 根因定位 / E1 判定演练**：判断哪些行构成 E1 直接证据，哪些只是 E2 时序旁证。
- **证据锚点练习**：用 `traceId`、`堆栈`、`ERROR` 行作为 E1 可追踪锚点。

## 脱敏声明

- `conversationId=CS***123` 已脱敏；`traceId=abc123` 为示例值；不含明文手机号/身份证/账号。
- 本样本仅供演练，来源为示例域；非客服域使用时替换为对应链路的脱敏日志。

## 演练参考（答案，先自测再看）

- **E1 直接证据**：第 11 行 `ERROR ... OptimisticLockException: version conflict ... traceId=abc123`（含异常类+堆栈语义+traceId 锚点）。
- **E2 间接证据**：第 7 行超时、第 8 行重试 WARN、第 12 行消费失败（时序吻合但非直接根因）。
- **事实锁定示例**："14:32:06.215 conversation-service 更新状态失败，fromStatus=QUEUEING(4) toStatus=ACCEPTED(2)"——纯观测，无推测。
- **反例**：写"疑似网络抖动导致超时"违反铁律 1（推测词入现象区），应移入待验证假设。

配合 `references/root-cause-taxonomy.md`（证据分级）与 `scripts/validate_report.py`（E1+锚点校验）使用。
