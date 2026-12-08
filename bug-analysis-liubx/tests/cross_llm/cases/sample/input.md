# 跨 LLM 一致性样例输入（脚手架）

> 这是一条用于演示一致性比对的缺陷输入。真实产出需外部多 LLM 生成后放入 outputs/。

- 缺陷标题：WhatsApp 渠道消息已送达，但会话状态仍停留在排队中
- 现象：客户消息显示已送达（DELIVERED），客服工作台会话未进入接入状态，5 分钟后仍未分配坐席。
- traceId：trace-sample-001
- 环境：production / build 2024.06.15
- 期望填写字段：SEV、PRI、证据等级、根因类别（见 expect.json）
