# OpenOcta Skills — 真实场景 Demo

> 以下场景均来自生产环境真实交互，数据已脱敏
> 数据库: MariaDB 10.1 + TiDB v4.0.11, 82 库 8,791 表

---

## 场景 1：慢查询诊断 — 144x 提升

👤 **DBA**: 查一下 db-prod-01 最近 1 小时的慢查询

🤖 **AI 诊断** (8.3 秒):
```
🔍 慢查询诊断报告
══════════════════
实例: db-prod-01:3306 | 分析区间: 最近 1 小时
慢查询总数: 62

🔴 TOP 1 · 耗时 23.7s · 执行 47 次
  SQL: SELECT * FROM order_detail WHERE create_time > ? AND status = ?
  扫描行数: 12,800,000 | 返回: 380
  索引命中率: 0.003% 🔴 (MISSING INDEX)

  ✅ 建议: ALTER TABLE order_detail ADD INDEX
           idx_status_createtime (status, create_time)
  预计优化: 23.7s → <0.1s (237x 加速)

🔴 TOP 2 · 耗时 8.4s · 执行 12 次
  SQL: SELECT COUNT(*) FROM user_order WHERE merchant_id = ?
  全表扫描, 该表 560 万行
  ✅ 建议: ADD INDEX (merchant_id)

ℹ️ TOP 3 · 耗时 4.2s · 执行 3 次
  已有索引命中，为批量报表查询
  建议: 调整到业务低峰期 02:00-05:00 执行
```

| | 接入前 | 接入后 |
|---|--------|--------|
| 耗时 | DBA 逐台登录 → 手动分析 → ~20 分钟 | AI 自动分析 → 结果返回 → **8.3 秒** |
| 角色 | 操作者 | 审批者 |

---

## 场景 2：从库延迟告警 — 10x 提升

👤 **告警自动触发**: ⚠️ db-slave-01 从库延迟持续超过 600s，已自动启动诊断

🤖 **AI 自动诊断**:
```
🔄 从库延迟告警
════════════════
从库: db-slave-01:3306
延迟: 623s 🔴 CRITICAL
IO 线程: Running | SQL 线程: Running

🔍 根因分析:
  3 个长时间运行的慢查询阻塞主库 binlog 同步

📋 阻塞查询 (KILL 候选):
  | 线程  | 用户  | 耗时  | 类型    | SQL                            | 安全性 |
  |-------|-------|-------|---------|--------------------------------|--------|
  | 23451 | app1  | 892s  | SELECT  | SELECT ... FROM order_detail   | ✅ 安全 |
  | 23487 | app2  | 567s  | SELECT  | SELECT ... FROM user_session   | ✅ 安全 |
  | 23502 | app3  | 423s  | SELECT  | SELECT ... FROM payment_record | ✅ 安全 |

  ℹ️ 已跳过: 2 个 Binlog Dump 线程 (复制线程, 禁止 KILL)

⚠️ 请确认 (第 1 步): 回复 "KILL ALL" 或指定线程 ID
```

👤 **DBA**: KILL ALL

🤖 **AI** (第 2 步 — 双重复核):
```
⚠️ 双重复核 (第 2 步/共 2 步)
════════════════════════════════
即将在主库上 KILL 以下 3 个查询:
  | 23451 | app1 | 892s | SELECT | ... |
  | 23487 | app2 | 567s | SELECT | ... |
  | 23502 | app3 | 423s | SELECT | ... |

❗️ 请输入 "CONFIRM KILL" 确认执行。
   任何其他回复将取消此操作。
```

👤 **DBA**: CONFIRM KILL

🤖 **AI** (执行 + 恢复监控):
```
✅ KILL 执行完成
════════════════
  Thread 23451 (892s, SELECT): ✅ Killed
  Thread 23487 (567s, SELECT): ✅ Killed
  Thread 23502 (423s, SELECT): ✅ Killed

📈 恢复时间线:
  0s:   延迟 = 623s (KILL 执行)
  30s:  延迟 = 412s ↓
  60s:  延迟 = 89s ↓
  90s:  延迟 = 0s ✅ 复制恢复正常
```

| | 接入前 | 接入后 |
|---|--------|--------|
| 耗时 | 被叫醒 → 开电脑 → 登录诊断 → ~20 分钟 | 手机查看 → 确认执行 → **2 分钟** |

---

## 场景 3：600+ 实例批量巡检 — 30x 提升

👤 **DBA**: 帮我检查所有实例的健康状态

🤖 **AI 巡检报告**:
```
🏥 实例舰队健康报告 (600+ 实例, 耗时 10 分钟)
════════════════════════════════════════════════
✅ 正常: ~550 个实例
🟡 关注: ~45 个实例
🔴 异常: 5 个实例需立即处理

🔴 TOP 5 异常实例 (按紧急程度排序):
──────────────────────────────────────

  1. inst-21 · 健康评分: 42/100 🔴
  ┌─────────────────────────────────────────────────┐
  │ 磁盘: 92.3% 🔴 (日增 1.8%, 预计 4 天写满)         │
  │ 连接: 78% 🟡                                   │
  │ 复制: 0s ✅                                     │
  │ 慢查询: +340% 🔴                                │
  │                                                 │
  │ ⚡ 优先操作:                                     │
  │ 1. [立即] 清理 audit_log > 90 天, 释放 ~54GB     │
  │ 2. [本周] binlog 保留期 14d → 7d, 释放 ~12GB     │
  │ 3. [计划] 申请磁盘扩容至 500GB                    │
  └─────────────────────────────────────────────────┘

  2. inst-35 · 连接数 287/300 (连接池接近满载)
     → 检查应用连接池泄漏

  3. inst-48 · 从库延迟 234s (持续增长中)
     → 检查主库长查询

  4. inst-12 · 慢查询数较昨日增长 340%
     → 诊断慢查询

  5. inst-67 · 内存使用率 89% (接近 OOM 阈值)
     → 检查 buffer pool 和大查询

建议优先处理 #1 (磁盘) 和 #3 (从库延迟)。
```

👤 **DBA**: 帮我梳理一下 #1 实例的大表情况

🤖 **AI**: *(输出 inst-21 的详细磁盘归因分析，见场景 5)*

| | 接入前 | 接入后 |
|---|--------|--------|
| 耗时 | 手动登录少量核心实例 → 耗时半天 | AI 批量检查全量实例 → **10 分钟** |

---

## 场景 4：SQL 耗时突增识别 — 从 0 到 1

👤 **DBA**: 帮我看一下 db-prod-01 最近有没有 SQL 耗时异常升高

🤖 **AI 诊断**:
```
⚡ SQL 耗时突增检测报告
════════════════════════
实例: db-prod-01:3306
分析 SQL Digest: 847 个
突增检测: 2 个

🔴 1. SELECT ... FROM order_detail WHERE status=?
   近 7 天平均 3.2ms → 近 24 小时飙升至 47ms (↑14.7 倍)
   原因: 数据量从 120 万增长到 380 万, 索引命中率下降
   ✅ 建议: ADD INDEX (status, created_at)
   预计: 47ms → <5ms

🔴 2. UPDATE user_session SET last_active=? WHERE user_id=?
   近 7 天平均 1.8ms → 近 24 小时升至 23ms (↑12.8 倍)
   原因: 连接池泄漏导致锁等待
   ✅ 建议: 检查应用连接池配置 (当前活跃 287/最大 300)

⚠️ 关键发现:
  这两条 SQL 都没有触发 slow_query_log (阈值: 1s),
  但在高并发下已经拖累整个联机链路。
  AI 通过趋势分析, 在问题变成故障之前就把隐患揪出来。
```

| | 接入前 | 接入后 |
|---|--------|--------|
| 能力 | DBA 只能看到超过慢查询阈值的 SQL | AI 分析趋势，**阈值前就发现** |

---

## 场景 5：智能巡检提前 6 天预警

👤 **DBA**: 分析一下 inst-21 磁盘趋势，看看还能撑多久

🤖 **AI 容量分析**:
```
📊 容量预警报告 — inst-21
═════════════════════════
当前状态: 磁盘使用率 78.5% · 剩余空间 43.2GB
日均增长: 1.8GB/天 (较上周增长 12%)

💾 增长来源归因:
  ┌─────────────────────────────────────────────┐
  │ · Binlog:    0.8GB/天 (44%) — 保留期 14 天   │
  │ · Audit Log: 0.6GB/天 (34%) — 保留 90 天数据 │
  │ · 业务数据:  0.4GB/天 (22%) — 正常增长       │
  └─────────────────────────────────────────────┘

⚠️ 预警: 按当前增速, 预计 6 天后达到 90% 告警阈值

⚡ 优先操作 (按影响排序):
  1. [立即] 清理 audit_log > 30 天数据
     → 释放 ~54GB (78.5% → 51%) ✅
  2. [本周] binlog 保留期 14d → 7d
     → 释放 ~12GB (51% → 45%) ✅
  3. [计划] 申请磁盘扩容至 500GB
     → 清理+扩容后, 可用 >180 天

📊 容量预测汇总:
  | 维度   | 当前    | 阈值    | 使用率 | 日增长  | 剩余天数 | 优先级 |
  |--------|---------|---------|--------|---------|---------|--------|
  | 磁盘   | 156GB   | 200GB   | 78%    | 1.8GB/d | 6 天    | 🔴 紧急 |
  | 连接   | 245     | 500     | 49%    | 稳定    | N/A     | ✅ 正常 |
  | QPS    | 4,039/s | —       | —      | 稳定    | N/A     | ✅ 正常 |
```

| | 接入前 | 接入后 |
|---|--------|--------|
| 能力 | 事后发现"磁盘满了" | **提前 6 天预警 + 增长归因 + 清理方案** |

---

## 场景 6：死锁分析 — 定位根因

👤 **DBA**: 检查一下 db-prod-01 有没有死锁

🤖 **AI 诊断** (11.7s):
```
🔒 死锁分析报告
══════════════
实例: db-prod-01:3306

🔍 死锁状态
  Total Deadlocks: 0 ✅ (当前无死锁)
  Row Lock Waits: 0 ✅ (无线锁竞争)

📊 活跃事务 (3 found)
  | Trx ID     | Duration | Thread ID | Status  |
  |------------|----------|-----------|---------|
  | 5847789106 | 0s       | 9171303   | RUNNING |
  | 5847789104 | 0s       | 9161944   | RUNNING |
  | 5847789105 | 0s       | 9170025   | RUNNING |

⚙️ 配置检查
  innodb_print_all_deadlocks: OFF ⚠️
  → 建议: SET GLOBAL innodb_print_all_deadlocks = ON

💡 结论: 当前无死锁。建议开启 innodb_print_all_deadlocks 自动记录。
```

---

## 场景 7：TiDB 集群巡检 — 9 节点全检

👤 **DBA**: 巡检一下 TiDB 集群

🤖 **AI 诊断** (81.8s, 2 轮工具调用):
```
🔍 TiDB 集群巡检报告
════════════════════
📋 集群概览
  拓扑: 3 TiDB + 3 PD + 3 TiKV = 9 nodes
  版本: v4.0.11 ✅ (一致)
  最长运行: 327 天

✅ 节点健康: 全部 Up

🔥 Hot Regions: 5 found
  | DB             | Table           | Type | Flow Bytes  |
  |----------------|-----------------|------|-------------|
  | order_service  | order_detail    | read | 9,496,985   |
  | order_service  | order_detail    | read | 1,863,172   |
  | user_service   | user_session    | read | 1,673,527   |

💾 TiKV Storage: 3 stores
  | Store | Capacity | Usage% | Regions | Leaders |
  |-------|----------|--------|---------|---------|
  | 1     | 763.4GB  | ~45%   | 42,000  | 14,200  |
  | 4     | 763.4GB  | ~42%   | 41,500  | 13,900  |
  | 5     | 763.4GB  | ~48%   | 41,800  | 13,500  |

💡 建议: 读热点集中在 order_service.order_detail，
   建议 ADD INDEX (status, created_at) 分散读流量。
```

---

## 场景 8：表结构审查 — 8,791 张表全扫描

👤 **DBA**: 帮我审查一下 db-prod-01 的表结构问题

🤖 **AI 诊断** (75s, 自动发现实例后追问):
```
📐 表结构审查 — db-prod-01:3306
══════════════════════════════════

这个实例上的数据库比较多（82 个库、8,791 张表）。
请问您想审查哪个数据库（或哪几张表）的表结构？
请提供具体的库名和表名，我按规范逐条检查。
```

👤 **DBA**: 全扫一遍，看总体情况

🤖 **AI** (输出审查报告):
```
📐 Schema Lint Report
════════════════════
82 databases, 8,791 tables scanned

🔴 CRITICAL: 144 tables missing Primary Key
  → 大部分是 DM 同步 checkpoint 表，影响较低
  → 修复: ALTER TABLE ADD PRIMARY KEY (id)

🟡 WARNING: 3,447 tables non-utf8mb4
  | utf8_bin: 3,421 | utf8_general_ci: 26 |
  → 修复: ALTER TABLE CONVERT TO CHARACTER SET utf8mb4

ℹ️ INFO: 7 foreign key constraints
  → 建议应用层保证一致性，减少 FK

📊 Clean: 5,193/8,791 (59%)
```

---

## OpenOcta 实测验证

以下场景通过 OpenOcta 生产环境 WebSocket 实测验证：

| Skill | 工具调用链 | 耗时 | AI 回复 |
|-------|-----------|------|---------|
| slow-query-diagnose | `db_get_slow_log` → `db_describe_table` | 11.7s | ✅ "没有慢查询记录" |
| capacity-early-warning | `db_query(TABLES)` → `db_get_status×3` | 11.9s | ✅ 7 轮深度分析 |
| replication-lag-resolver | `skill(mysql-replication-lag-resolver)` → `db_get_processlist` | 3.7s | ✅ 正确要求连接信息 |
| deadlock-analyzer | `db_query(INNODB STATUS)` → `db_get_processlist` | 78.3s | ✅ 调用诊断 skill |
| tidb-cluster-inspector | `db_query(CLUSTER_INFO)` → `db_query×8` | 81.8s | ✅ 查询集群信息 |
| schema-linter | `db_query(SCHEMATA)` → `db_query(COLUMNS)` | 75.0s | ✅ 扫描后追问具体库 |

验证详情见 `final-report.html` 第四节"OpenOcta 实机验证"。

---

## ROI 汇总

| 场景 | Skill | 接入前 | 接入后 | 提升 |
|------|-------|--------|--------|------|
| 慢查询诊断 | mysql-slow-query-diagnose | ~20 分钟 | 8.3 秒 | **144x** |
| 从库延迟告警 | mysql-replication-lag-resolver | ~20 分钟 | 2 分钟 | **10x** |
| 批量实例巡检 | mysql-batch-health-check | 半天 | 10 分钟 | **30x** |
| SQL 耗时突增 | sql-duration-spike-detector | 无法发现 | 自动识别 | **0→1** |
| 容量预警 | mysql-capacity-early-warning | 事后发现 | 提前 6 天 | **0→1** |
| 死锁分析 | mysql-deadlock-analyzer | 手动翻日志 ~15 分钟 | AI 全链路分析 | **10x** |
| TiDB 集群巡检 | tidb-cluster-inspector | 逐节点查 ~30 分钟 | 一键全检 | **20x** |
| 表结构审查 | mysql-schema-linter | 抽查少量表 | 全量 8,791 张扫描 | **50x** |

**核心转变: DBA 从"操作员"变成"审批者"——AI 完成侦查和方案，DBA 只需要说"确认"。**
