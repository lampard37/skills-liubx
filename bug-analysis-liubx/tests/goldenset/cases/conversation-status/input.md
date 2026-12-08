# 缺陷输入（goldenset case: conversation-status）

- 标题：WhatsApp 渠道消息已送达，但会话状态仍停留在排队中
- 现象：客户消息 DELIVERED，工作台会话未进入接入状态，5 分钟后仍未分配坐席
- traceId：trace-9f3a（示例）
- 环境：production / build 2026.12.06 / WhatsApp 渠道
- 期望分析结论：SEV1 / P0 / E1 证据 / 根因类别 编码逻辑，报告须通过门禁 20 项
