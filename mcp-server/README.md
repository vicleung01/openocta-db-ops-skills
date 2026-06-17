# MySQL MCP Server (Reference Implementation)

A minimal MCP server that exposes the 9 generic `db_*` tools the OpenOcta Database Ops Skills depend on. Written in Python, no framework bloat.

This is a **reference** — wire it to your own MySQL / TiDB / MariaDB instance and you're ready to use any of the 8 skills.

## Tools Exposed

| Tool | Description | Safety |
|------|-------------|--------|
| `db_query` | Execute a read-only SQL query | DDL/DML blocked by default |
| `db_get_status` | `SHOW GLOBAL STATUS` | Read-only |
| `db_get_variable` | `SHOW VARIABLES` | Read-only |
| `db_get_processlist` | Current connections | Read-only |
| `db_kill_query` | Terminate a query/connection | 🔒 Gated: requires `MYSQL_ALLOW_KILL=true` |
| `db_get_slow_log` | Recent slow query log entries | Read-only, falls back to counter |
| `db_describe_table` | Table structure + indexes + size | Read-only |
| `db_list_databases` | User databases with table count + size | Read-only |
| `db_list_tables` | Tables in a database with row count + size | Read-only |

## Quick Start

```bash
pip install -r requirements.txt

# Configure via environment variables
export MYSQL_HOST=10.0.0.1
export MYSQL_PORT=3306
export MYSQL_USER=readonly
export MYSQL_PASSWORD=your_password
export MYSQL_DB=information_schema

# Start the server (stdio transport)
python mysql_mcp.py
```

## Configuration

All config is via environment variables — **never hardcode credentials**.

| Variable | Default | Description |
|----------|---------|-------------|
| `MYSQL_HOST` | `127.0.0.1` | Database host |
| `MYSQL_PORT` | `3306` | Database port |
| `MYSQL_USER` | `readonly` | Database user (use a read-only account!) |
| `MYSQL_PASSWORD` | *(required)* | Database password |
| `MYSQL_DB` | *(empty)* | Default database |
| `MYSQL_MAX_ROWS` | `1000` | Max rows returned per query |
| `MYSQL_QUERY_TIMEOUT` | `30` | Query timeout in seconds |
| `MYSQL_ALLOW_KILL` | `false` | Enable `db_kill_query` tool |
| `MYSQL_ALLOW_WRITE` | `false` | Allow DDL/DML (NOT recommended) |

## Safety Model

This server is **read-only by default**. Three layers of protection:

1. **Account layer** — use a MySQL account with only `SELECT` + `PROCESS` privileges
2. **Server layer** — DDL/DML blocked unless `MYSQL_ALLOW_KILL=true`
3. **Agent layer** — skills that use KILL enforce double user confirmation

### Recommended MySQL Privileges

```sql
CREATE USER 'readonly'@'%' IDENTIFIED BY 'strong_password';
GRANT SELECT ON *.* TO 'readonly'@'%';
GRANT PROCESS ON *.* TO 'readonly'@'%';

-- Only if you need KILL capability:
-- GRANT SUPER ON *.* TO 'readonly'@'%';
```

## Integration with OpenOcta

Add to your `openocta.json`:

```json
{
  "mcp": {
    "servers": {
      "mysql": {
        "command": "python3",
        "args": ["/path/to/mysql_mcp.py"],
        "env": {
          "MYSQL_HOST": "10.0.0.1",
          "MYSQL_USER": "readonly",
          "MYSQL_PASSWORD": "secret"
        }
      }
    }
  }
}
```

## Testing

See `examples/demo.py` for an end-to-end test that verifies all 9 tools work against a live database.

```bash
MYSQL_HOST=10.0.0.1 MYSQL_USER=readonly MYSQL_PASSWORD=secret \
  python ../examples/demo.py
```
