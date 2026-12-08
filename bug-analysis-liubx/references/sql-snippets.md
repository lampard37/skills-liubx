# 可执行排查 SQL 库（示例域：智能客服）

> **来源**：借鉴实战排查资产，把"给查询方向"升级为"给可执行弹药"。
> **适用域**：本文 SQL 为**智能客服域示例**。其它域须按 `domain-mapping-guide.md` 的第六步（数据实体与查询线索）替换为对应表名/字段/状态枚举，禁止直接套用示例域字段。
> **合规红线（对应 SKILL.md 铁律 8）**：
> - 生产库**只读**；所有 SQL 均为 `SELECT`，禁止在排查中执行任何写操作。
> - 结果**必须脱敏**：`token`、`手机号`、`身份证`等敏感字段仅取状态/长度/尾号，禁止明文导出。
> - 示例中的 `'替换为实际ID'` 为占位符；执行前由 DBA/研发确认表名、字段与权限。
> - 命中资金/隐私/越权红线时停止取数，转人工复核，不得为"取证据"绕过脱敏。

## 使用方式

分析 Step 1（事实锁定）/ Step 3（根因定位）需拿 E1 数据证据时，从下表按现象选场景，
复制 SQL → 替换占位符 → DBA 确认 → 只读执行 → 结果脱敏后作为数据查询类 E1 证据写入报告。

## 状态枚举（示例域，须按实际库校准）

- 会话状态：`1` 待接入 / `2` 接入中 / `3` 已结束 / `4` 排队中 / `5` 已转接
- 消息状态：`DELIVERED` 已送达 / `FAILED` 失败 / `PENDING` 待处理

---

## 场景 1：消息已送达但会话状态未更新

**查询目标**：确认消息已落库、会话状态是否停留、MQ 消费/补偿是否失败。

```sql
-- 1. 查会话当前状态（脱敏：只取状态与时间，不取客户标识）
SELECT conversation_id, conversation_status, updated_at
FROM conversation_info
WHERE conversation_id = '替换为实际ID';

-- 2. 查消息记录状态
SELECT message_id, conversation_id, msg_status, callback_time
FROM message_record
WHERE conversation_id = '替换为实际ID';

-- 3. 查 MQ 消费/补偿记录（表名按实际库调整）
SELECT biz_id, consume_status, retry_count, created_at
FROM mq_consume_log
WHERE biz_id = '替换为实际ID'
ORDER BY created_at DESC
LIMIT 20;
```

**预期判读**：`msg_status=DELIVERED` 但 `conversation_status=4(排队中)` 且 MQ 有失败记录 → 支持"消费失败导致状态未更新"假设（配合日志 E1 方可定根因）。

## 场景 2：会话重复创建 / 消息重复发送（幂等）

```sql
-- 1. 同会话消息记录数与ID列表（判断重复）
SELECT conversation_id, COUNT(*) AS message_count
FROM message_record
WHERE conversation_id = '替换为实际ID'
GROUP BY conversation_id;

-- 2. 查渠道回调记录（判断是否重复到达）
SELECT callback_id, conversation_id, callback_time, biz_status
FROM channel_callback_log
WHERE conversation_id = '替换为实际ID'
ORDER BY callback_time DESC;
```

**预期判读**：`message_count > 1` 或回调记录重复 → 支持"幂等校验未拦住重复回调"假设。

## 场景 3：坐席并发超限

```sql
-- 1. 坐席容量快照
SELECT agent_id, capacity_limit, assigned_count, updated_at
FROM agent_capacity_info
WHERE agent_id = '替换为实际坐席ID';

-- 2. 该坐席当前占用会话（状态 2 接入中 / 4 排队中）
SELECT conversation_id, status
FROM conversation_info
WHERE agent_id = '替换为实际坐席ID'
  AND status IN (2, 4)
ORDER BY created_at DESC
LIMIT 50;
```

**预期判读**：`assigned_count > capacity_limit` → 支持"并发分配未加锁导致超限"假设。

## 场景 4：坐席 Token / 登录状态（脱敏）

```sql
-- 只取 token 状态、到期时间与长度，禁止 SELECT token 明文
SELECT agent_id,
       CASE WHEN expire_at < NOW() THEN 'EXPIRED' ELSE 'VALID' END AS token_state,
       LENGTH(token) AS token_len,
       updated_at
FROM agent_token
WHERE agent_id = '替换为实际坐席ID'
ORDER BY updated_at DESC
LIMIT 5;
```

**预期判读**：`token_state=EXPIRED` 且刷新失败 → 支持"Token 刷新机制异常"假设。

## 场景 5：慢 SQL / 超时排查

```sql
-- 渠道消息已送达但会话仍排队（近 24h），用于圈定影响范围与量
SELECT c.conversation_id, c.conversation_status, m.msg_status, c.updated_at
FROM conversation_info c
JOIN message_record m ON m.conversation_id = c.conversation_id
WHERE m.msg_status = 'DELIVERED'
  AND c.conversation_status = 4
  AND c.updated_at >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
ORDER BY c.updated_at DESC
LIMIT 100;
```

**预期判读**：命中行数即"影响量"数字来源之一（Step 4 影响评估须有数字）；配合执行计划确认是否慢 SQL。

---

## 查询证据写入报告规范

- 位置：写入 `根因定位`/`影响范围评估` 章，作为**数据查询类 E1**（需附 traceId 或查询时间锚点）。
- 形式：`SELECT 目的 → 关键返回（脱敏后）→ 支持的假设/结论`，禁止整表导出。
- 缺 E1 数据时，宁可写"根因未确认"并列入待验证假设，不得仅凭 SQL 方向性断言根因。
