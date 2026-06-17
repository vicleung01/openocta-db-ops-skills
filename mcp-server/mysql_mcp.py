#!/usr/bin/env python3
"""
MySQL MCP Server — Reference implementation for OpenOcta Database Ops Skills.

Exposes 9 generic db_* tools that the skills depend on:
    db_query, db_get_status, db_get_variable, db_get_processlist,
    db_kill_query, db_get_slow_log, db_describe_table,
    db_list_databases, db_list_tables

This is a minimal, dependency-light reference implementation. Wire it to your
own MySQL/TiDB/MariaDB instance via environment variables, then point your
OpenOcta (or any MCP-compatible agent) at it.

Usage:
    pip install mcp pymysql
    export MYSQL_HOST=10.0.0.1
    export MYSQL_PORT=3306
    export MYSQL_USER=readonly
    export MYSQL_PASSWORD=secret
    export MYSQL_DB=information_schema   # optional
    python mysql_mcp.py

Security notes:
    - db_kill_query is DISABLED unless MYSQL_ALLOW_KILL=true.
      Even then, it requires the caller to pass an explicit thread_id.
    - Destructive DDL (DROP/ALTER/TRUNCATE/DELETE without WHERE) is blocked
      by default. Override with MYSQL_ALLOW_WRITE=true (NOT recommended).
    - Query results are capped at MYSQL_MAX_ROWS (default 1000).
"""

import os
import re
import json
import logging
from contextlib import contextmanager

import pymysql
from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration (all via environment — never hardcode credentials)
# ---------------------------------------------------------------------------
MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "readonly")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_DB = os.environ.get("MYSQL_DB", "")
MYSQL_MAX_ROWS = int(os.environ.get("MYSQL_MAX_ROWS", "1000"))
MYSQL_QUERY_TIMEOUT = int(os.environ.get("MYSQL_QUERY_TIMEOUT", "30"))
ALLOW_KILL = os.environ.get("MYSQL_ALLOW_KILL", "false").lower() == "true"
ALLOW_WRITE = os.environ.get("MYSQL_ALLOW_WRITE", "false").lower() == "true"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("mysql-mcp")

mcp = FastMCP("mysql-mcp")

# SQL statements that modify data — blocked unless ALLOW_WRITE=true
_WRITE_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|RENAME)\b",
    re.IGNORECASE,
)


@contextmanager
def _connection(database=None):
    """Open a short-lived connection. Closed automatically."""
    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=database or MYSQL_DB or None,
        connect_timeout=10,
        read_timeout=MYSQL_QUERY_TIMEOUT,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        yield conn
    finally:
        conn.close()


def _format_rows(rows):
    """Trim and JSON-serialize result rows."""
    total = len(rows)
    if total > MYSQL_MAX_ROWS:
        rows = rows[:MYSQL_MAX_ROWS]
    return {
        "row_count": total,
        "returned": len(rows),
        "truncated": total > MYSQL_MAX_ROWS,
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# Tool 1: db_query — the workhorse
# ---------------------------------------------------------------------------
@mcp.tool()
def db_query(sql: str, database: str = "") -> str:
    """Execute a read-only SQL query and return rows as JSON.

    Args:
        sql: The SQL statement to execute. DDL/DML is blocked by default.
        database: Optional database to switch to for this query.

    Returns:
        JSON with row_count, returned, truncated, and rows.
    """
    if not sql or not sql.strip():
        return json.dumps({"error": "empty SQL"})

    if _WRITE_PATTERN.search(sql) and not ALLOW_WRITE:
        return json.dumps({
            "error": "write/DDL blocked (set MYSQL_ALLOW_WRITE=true to override)",
            "sql": sql[:200],
        })

    try:
        with _connection(database) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall()
                return json.dumps(_format_rows(rows), default=str, ensure_ascii=False)
    except pymysql.Error as e:
        log.warning("db_query failed: %s", e)
        return json.dumps({"error": str(e), "sql": sql[:200]})


# ---------------------------------------------------------------------------
# Tool 2: db_get_status — SHOW GLOBAL STATUS
# ---------------------------------------------------------------------------
@mcp.tool()
def db_get_status(pattern: str = "") -> str:
    """Get MySQL global status variables, optionally filtered by pattern.

    Args:
        pattern: LIKE pattern, e.g. "Threads_%" or "Innodb_row_lock%". Empty = all.

    Returns:
        JSON map of {variable_name: value}.
    """
    sql = "SHOW GLOBAL STATUS"
    if pattern:
        sql += " LIKE %s"
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (pattern,) if pattern else ())
                rows = cur.fetchall()
                return json.dumps(
                    {r["Variable_name"]: r["Value"] for r in rows},
                    default=str, ensure_ascii=False,
                )
    except pymysql.Error as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool 3: db_get_variable — SHOW VARIABLES
# ---------------------------------------------------------------------------
@mcp.tool()
def db_get_variable(pattern: str = "") -> str:
    """Get MySQL system variables, optionally filtered by pattern.

    Args:
        pattern: LIKE pattern, e.g. "max_connections" or "innodb%". Empty = all.

    Returns:
        JSON map of {variable_name: value}.
    """
    sql = "SHOW VARIABLES"
    if pattern:
        sql += " LIKE %s"
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (pattern,) if pattern else ())
                rows = cur.fetchall()
                return json.dumps(
                    {r["Variable_name"]: r["Value"] for r in rows},
                    default=str, ensure_ascii=False,
                )
    except pymysql.Error as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool 4: db_get_processlist — who's connected right now
# ---------------------------------------------------------------------------
@mcp.tool()
def db_get_processlist(min_duration: int = 0) -> str:
    """List current connections (full processlist).

    Args:
        min_duration: Only return threads running longer than this many seconds.
                      0 = return all non-sleep threads.

    Returns:
        JSON array of processlist rows.
    """
    sql = """
        SELECT ID, USER, HOST, DB, COMMAND, TIME, STATE, LEFT(INFO, 300) AS INFO
        FROM information_schema.PROCESSLIST
        WHERE COMMAND != 'Sleep' OR TIME > %s
        ORDER BY TIME DESC
    """
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (min_duration,))
                rows = cur.fetchall()
                return json.dumps(_format_rows(rows), default=str, ensure_ascii=False)
    except pymysql.Error as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool 5: db_kill_query — terminate a session (GATED)
# ---------------------------------------------------------------------------
@mcp.tool()
def db_kill_query(thread_id: int, query_only: bool = True) -> str:
    """Kill a running query or its entire connection.

    DISABLED unless MYSQL_ALLOW_KILL=true. This tool is intentionally gated —
    the skills that use it (replication-lag-resolver, slow-query-kill) enforce
    a double-confirmation protocol at the agent layer.

    Args:
        thread_id: The MySQL thread ID to terminate (from PROCESSLIST.ID).
        query_only: True = KILL QUERY (keep connection). False = KILL (drop connection).

    Returns:
        JSON with success status.
    """
    if not ALLOW_KILL:
        return json.dumps({
            "error": "KILL disabled. Set MYSQL_ALLOW_KILL=true to enable.",
            "hint": "The agent-level skills enforce double confirmation; "
                    "this gate is a second line of defense.",
        })
    if not isinstance(thread_id, int) or thread_id <= 0:
        return json.dumps({"error": "invalid thread_id"})

    stmt = "KILL QUERY %s" if query_only else "KILL %s"
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(stmt, (thread_id,))
        return json.dumps({
            "success": True,
            "thread_id": thread_id,
            "mode": "QUERY" if query_only else "CONNECTION",
        })
    except pymysql.Error as e:
        return json.dumps({"error": str(e), "thread_id": thread_id})


# ---------------------------------------------------------------------------
# Tool 6: db_get_slow_log — recent slow queries
# ---------------------------------------------------------------------------
@mcp.tool()
def db_get_slow_log(hours: int = 1, limit: int = 20) -> str:
    """Retrieve slow query log entries from the last N hours.

    Requires slow_query_log enabled and logged to mysql.slow_log table.
    Falls back to the slow query counter if the table is unavailable.

    Args:
        hours: Look-back window in hours (default 1).
        limit: Maximum entries to return (default 20).

    Returns:
        JSON array of slow log rows, or the Slow_queries counter if no table.
    """
    sql = """
        SELECT start_time, user_host,
               query_time, lock_time,
               rows_sent, rows_examined,
               LEFT(sql_text, 300) AS sql_text
        FROM mysql.slow_log
        WHERE start_time > DATE_SUB(NOW(), INTERVAL %s HOUR)
        ORDER BY query_time DESC
        LIMIT %s
    """
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (hours, limit))
                rows = cur.fetchall()
                return json.dumps(_format_rows(rows), default=str, ensure_ascii=False)
    except pymysql.Error as e:
        # Fallback: just return the counter
        log.info("slow_log table unavailable, returning counter: %s", e)
        try:
            with _connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SHOW GLOBAL STATUS LIKE 'Slow_queries'")
                    row = cur.fetchone()
                    return json.dumps({
                        "note": "mysql.slow_log not accessible; returning counter only",
                        "Slow_queries": row["Value"] if row else "unknown",
                    })
        except pymysql.Error as e2:
            return json.dumps({"error": str(e2)})


# ---------------------------------------------------------------------------
# Tool 7: db_describe_table — show create table / indexes
# ---------------------------------------------------------------------------
@mcp.tool()
def db_describe_table(table: str, database: str = "") -> str:
    """Show a table's structure, indexes, and approximate size.

    Args:
        table: Table name.
        database: Database name (defaults to connection default).

    Returns:
        JSON with columns, indexes, row_count, and size info.
    """
    if not table:
        return json.dumps({"error": "table name required"})
    db = database or MYSQL_DB
    if not db:
        return json.dumps({"error": "database required (pass database= or set MYSQL_DB)"})

    result = {"table": table, "database": db}
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                # Structure
                cur.execute(
                    """SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY,
                              COLUMN_DEFAULT, EXTRA
                       FROM information_schema.COLUMNS
                       WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
                       ORDER BY ORDINAL_POSITION""",
                    (db, table),
                )
                result["columns"] = cur.fetchall()

                # Indexes
                cur.execute(
                    """SELECT INDEX_NAME, COLUMN_NAME, SEQ_IN_INDEX, NON_UNIQUE
                       FROM information_schema.STATISTICS
                       WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
                       ORDER BY INDEX_NAME, SEQ_IN_INDEX""",
                    (db, table),
                )
                result["indexes"] = cur.fetchall()

                # Size
                cur.execute(
                    """SELECT TABLE_ROWS,
                              ROUND(DATA_LENGTH/1024/1024, 2) AS data_mb,
                              ROUND(INDEX_LENGTH/1024/1024, 2) AS index_mb,
                              ENGINE, TABLE_COLLATION
                       FROM information_schema.TABLES
                       WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s""",
                    (db, table),
                )
                result["stats"] = cur.fetchone()
        return json.dumps(result, default=str, ensure_ascii=False)
    except pymysql.Error as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool 8: db_list_databases — what databases exist
# ---------------------------------------------------------------------------
@mcp.tool()
def db_list_databases() -> str:
    """List all user databases (system schemas excluded) with table count and size.

    Returns:
        JSON array of {database_name, table_count, size_mb}, largest first.
    """
    sql = """
        SELECT TABLE_SCHEMA AS database_name,
               COUNT(*) AS table_count,
               ROUND(SUM(DATA_LENGTH + INDEX_LENGTH)/1024/1024, 2) AS size_mb
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA NOT IN
              ('mysql','information_schema','performance_schema','sys')
        GROUP BY TABLE_SCHEMA
        ORDER BY size_mb DESC
    """
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall()
                return json.dumps(rows, default=str, ensure_ascii=False)
    except pymysql.Error as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool 9: db_list_tables — tables in a database, biggest first
# ---------------------------------------------------------------------------
@mcp.tool()
def db_list_tables(database: str = "") -> str:
    """List tables in a database with row count and approximate size.

    Args:
        database: Database name (defaults to the connection's MYSQL_DB).

    Returns:
        JSON array of {TABLE_NAME, ENGINE, TABLE_ROWS, size_mb, TABLE_COLLATION}.
    """
    db = database or MYSQL_DB
    if not db:
        return json.dumps({"error": "database required (pass database= or set MYSQL_DB)"})
    sql = """
        SELECT TABLE_NAME, ENGINE, TABLE_ROWS,
               ROUND((DATA_LENGTH + INDEX_LENGTH)/1024/1024, 2) AS size_mb,
               TABLE_COLLATION
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA=%s
        ORDER BY (DATA_LENGTH + INDEX_LENGTH) DESC
    """
    try:
        with _connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (db,))
                rows = cur.fetchall()
                return json.dumps(_format_rows(rows), default=str, ensure_ascii=False)
    except pymysql.Error as e:
        return json.dumps({"error": str(e)})


if __name__ == "__main__":
    log.info("Starting MySQL MCP server → %s:%s as %s", MYSQL_HOST, MYSQL_PORT, MYSQL_USER)
    log.info("Kill enabled: %s | Write enabled: %s", ALLOW_KILL, ALLOW_WRITE)
    mcp.run()
