# Database Ops Skills for OpenOcta

> 8 production-tested skills + a reference MCP server. Turn a 20-minute DBA diagnosis into an 8-second AI analysis.

---

## PR Description (English)

### What This PR Brings

**8 production-tested database operations skills + a reference MCP server** for [OpenOcta](https://github.com/openocta/openocta). They turn a 20-minute manual DBA diagnosis into an ~8-second AI analysis — the DBA goes from "operator" to "approver".

Distilled from production — a DBA practice managing a **600+-instance fleet**. **This pack covers the MySQL / MariaDB / TiDB workflows** (Redis and PostgreSQL are out of scope).

### What's Included

| Component | Description |
|-----------|-------------|
| **8 Skills** | Incident response (5) + diagnostics & audit (3) |
| **[Reference MCP Server](mcp-server/)** | Minimal Python server exposing the 9 `db_*` tools the skills need — **run it and everything works out of the box** |
| **[Examples](examples/)** | End-to-end smoke test — **verified 9/9 against a live MariaDB 10.1 instance** |

### Skills

#### Incident Response (5)

| # | Skill | Real-World Scenario | Measured Impact |
|---|-------|-------------------|-----------------|
| 1 | `mysql-slow-query-diagnose` | Slow query diagnosis + index hit rate + covering index recommendation | **144x faster** (20min → 8.3s) |
| 2 | `mysql-replication-lag-resolver` | Replication lag root cause + 5-phase double-confirmation KILL | **10x faster** (20min → 2min) |
| 3 | `mysql-batch-health-check` | MySQL/MariaDB fleet inspection, 6-dimension 0–100 scoring, worst-first | **30x faster** (half day → 10min) |
| 4 | `sql-duration-spike-detector` | Pre-threshold detection (7d baseline vs 24h trend); MariaDB fallback | **0 → 1** (previously impossible) |
| 5 | `mysql-capacity-early-warning` | Disk growth attribution (binlog/audit/data) + exhaustion prediction | **6-day early warning** |

#### Diagnostics & Audit (3)

| # | Skill | Description |
|---|-------|-------------|
| 6 | `mysql-deadlock-analyzer` | Full-chain: InnoDB status → lock chain → pattern classification (AB-BA / Gap Lock / FK) → fix; + monitoring SQL & `pt-deadlock-logger` integration |
| 7 | `tidb-cluster-inspector` | TiDB inspection: topology → node health → slow queries → hot regions → leader skew → TopSQL drain (latency/exec/memory) → TiKV storage → PD scheduling (TiDB v4.0+) |
| 8 | `mysql-schema-linter` | 9-point schema audit (missing PK, engine, charset, redundant indexes, FK, auto-inc overflow) + `ALTER TABLE` / `pt-osc` / `gh-ost` fix scripts |

### Reference MCP Server (`mcp-server/`)

A dependency-light Python MCP server (~440 lines, `FastMCP` + `pymysql`) exposing 9 generic tools:

```
db_query · db_get_status · db_get_variable · db_get_processlist
db_kill_query · db_get_slow_log · db_describe_table
db_list_databases · db_list_tables
```

**Three-layer safety model**:

1. **Account layer** — use a read-only MySQL account (`SELECT` + `PROCESS`)
2. **Server layer** — DDL/DML blocked by default (`MYSQL_ALLOW_WRITE=false`); `KILL` gated behind `MYSQL_ALLOW_KILL`
3. **Agent layer** — skills that use KILL enforce 5-phase double confirmation

**Verified end-to-end** against production MariaDB 10.1 (100+ databases, 1,000+ connections, 100,000+ slow queries) — all 9 tools passed, including the `slow_log` table → counter fallback path.

### Key Design Decisions

- **Root cause, not symptoms** — the slow query skill calculates index hit rate (`rows_sent/rows_examined`), reads `EXPLAIN`, and recommends a specific covering index with an estimated speedup multiple
- **Safety-first KILL** — the replication-lag resolver uses a 5-phase double-confirmation protocol: present candidates → user selects → AI reads back → user types `CONFIRM KILL` → execute + recovery monitoring
- **Pre-threshold detection** — the spike detector compares 24h vs 7d baselines to catch queries that haven't tripped `slow_query_log` yet but are silently degrading
- **Growth attribution** — capacity analysis doesn't just say "disk 92%"; it breaks growth down by source (binlog/audit/data) with a per-source cleanup plan and projected exhaustion date
- **Zero vendor lock-in** — generic `db_*` tool names; compatible with any MCP server exposing generic query tools (e.g., [omnidb-mcp](https://github.com/AyushJain070401/omnidb-mcp)) **or** the included reference server

### Production Metrics

Derived from a 30+ day production deployment:

| Metric | Value |
|--------|-------|
| AI consultations | 832 |
| Tool invocations | 692 |
| Safety incidents | **0** |
| Databases covered | MySQL · MariaDB · TiDB |
| User satisfaction | 4.8 / 5.0 |

### Quick Start

```bash
# 1. Copy skills into your OpenOcta skills directory
cp -r mysql-*/ sql-duration-spike-detector/ tidb-cluster-inspector/ /path/to/openocta/skills/

# 2. Run the reference MCP server (or point at your own db_* MCP server)
cd mcp-server && pip install -r requirements.txt
export MYSQL_HOST=10.0.0.1 MYSQL_USER=readonly MYSQL_PASSWORD=...
python mysql_mcp.py

# 3. Wire it into openocta.json → mcp.servers, then chat in natural language.
```

**License:** Apache 2.0

---

## PR Description (中文)

### 本 PR 的贡献

**8 个生产验证的数据库运维 Skill + 一个参考 MCP 服务器**，献给 [OpenOcta](https://github.com/openocta/openocta)。把 20 分钟的手动诊断变成约 8 秒的 AI 分析——DBA 从"操作员"变成"审批者"。

源自 **600+ 实例生产环境**的 DBA 实战沉淀。**本 pack 覆盖 MySQL / MariaDB / TiDB 运维场景**（不含 Redis / PostgreSQL）。

### 包含内容

| 组件 | 说明 |
|------|------|
| **8 个 Skill** | 事件响应（5）+ 诊断审计（3） |
| **[参考 MCP 服务器](mcp-server/)** | 极简 Python 实现，暴露 9 个 `db_*` 工具——**跑起来即可开箱即用** |
| **[示例](examples/)** | 端到端冒烟测试——**已在真实 MariaDB 10.1 上验证 9/9 通过** |

### Skill 清单

#### 事件响应（5 个）

| # | Skill | 真实场景 | 实测效果 |
|---|-------|---------|---------|
| 1 | `mysql-slow-query-diagnose` | 慢查询诊断：索引命中率 + 覆盖索引推荐 | **144x 提升**（20min → 8.3s） |
| 2 | `mysql-replication-lag-resolver` | 从库延迟根因 + 5 阶段双重复核 KILL | **10x 提升**（20min → 2min） |
| 3 | `mysql-batch-health-check` | MySQL/MariaDB 实例批量巡检，6 维 0–100 评分，按最差优先 | **30x 提升**（半天 → 10min） |
| 4 | `sql-duration-spike-detector` | 阈值前检测（7 天基线 vs 24 小时趋势）；MariaDB 降级 | **从 0 到 1** |
| 5 | `mysql-capacity-early-warning` | 磁盘增长归因（binlog/审计/业务）+ 耗尽预测 | **提前 6 天预警** |

#### 诊断与审计（3 个）

| # | Skill | 说明 |
|---|-------|------|
| 6 | `mysql-deadlock-analyzer` | 全链路：InnoDB 状态 → 锁链 → 模式分类（AB-BA/Gap Lock/FK）→ 修复；含监控 SQL 与 `pt-deadlock-logger` 集成 |
| 7 | `tidb-cluster-inspector` | TiDB 巡检：拓扑 → 节点健康 → 慢查询 → 热点 Region → Leader 倾斜 → TopSQL 归因（耗时/次数/内存）→ TiKV 存储 → PD 调度（TiDB v4.0+） |
| 8 | `mysql-schema-linter` | 9 项表结构审查（缺主键/引擎/字符集/冗余索引/FK/自增溢出）+ `ALTER`/`pt-osc`/`gh-ost` 修复脚本 |

### 参考 MCP 服务器（`mcp-server/`）

依赖极简的 Python MCP 服务器（约 440 行，`FastMCP` + `pymysql`），暴露 9 个通用工具：

```
db_query · db_get_status · db_get_variable · db_get_processlist
db_kill_query · db_get_slow_log · db_describe_table
db_list_databases · db_list_tables
```

**三层安全模型**：

1. **账户层** — 用只读 MySQL 账号（`SELECT` + `PROCESS`）
2. **服务层** — DDL/DML 默认拦截；`KILL` 由 `MYSQL_ALLOW_KILL` 门控
3. **Agent 层** — 使用 KILL 的 Skill 强制 5 阶段双重复核

**已端到端验证**：生产 MariaDB 10.1（100+ 库、1,000+ 连接、100,000+ 慢查询）9/9 工具通过，含 `slow_log` 表→计数器降级路径。

### 核心设计

- **根因分析而非表面诊断** — 慢查询 Skill 计算索引命中率、读 `EXPLAIN`、推荐覆盖索引并预估提速倍数
- **安全优先的 KILL 协议** — 5 阶段双重复核：展示候选 → 用户选择 → AI 回读 → 输入 `CONFIRM KILL` → 执行 + 恢复监控
- **阈值前检测** — 突增检测对比 7 天基线 vs 24 小时趋势，在 `slow_query_log` 触发前就揪出隐患
- **增长源归因** — 容量分析不只说"磁盘 92%"，按来源拆解（binlog/审计/业务）并给逐项清理方案
- **零厂商绑定** — 通用 `db_*` 工具名，兼容任意提供通用查询接口的 MCP 服务器（如 omnidb-mcp）或自带参考服务器

### 生产数据

来自 30+ 天的生产部署：

| 指标 | 数据 |
|------|------|
| AI 咨询总量 | 832 次 |
| 工具调用 | 692 次 |
| 安全事故 | **0** |
| 覆盖数据库 | MySQL · MariaDB · TiDB |
| 满意度 | 4.8 / 5.0 |

### 快速开始

```bash
# 1. 拷贝 Skill 到 OpenOcta skills 目录
cp -r mysql-*/ sql-duration-spike-detector/ tidb-cluster-inspector/ /path/to/openocta/skills/

# 2. 启动参考 MCP 服务器（或指向你自己的 db_* MCP 服务器）
cd mcp-server && pip install -r requirements.txt
export MYSQL_HOST=10.0.0.1 MYSQL_USER=readonly MYSQL_PASSWORD=...
python mysql_mcp.py

# 3. 在 openocta.json → mcp.servers 接入，然后用自然语言对话。
```

**许可证**：Apache 2.0
