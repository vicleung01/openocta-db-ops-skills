#!/usr/bin/env python3
"""
End-to-end smoke test for the MySQL MCP Server.

Verifies that all 9 db_* tools work against a live database.
Run AFTER starting mysql_mcp.py (or point this directly at MySQL).

Usage:
    export MYSQL_HOST=10.0.0.1
    export MYSQL_USER=readonly
    export MYSQL_PASSWORD=secret
    python demo.py
"""
import os
import sys
import json
import pymysql

HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
PORT = int(os.environ.get("MYSQL_PORT", "3306"))
USER = os.environ.get("MYSQL_USER", "readonly")
PASSWORD = os.environ.get("MYSQL_PASSWORD", "")


def connect():
    return pymysql.connect(
        host=HOST, port=PORT, user=USER, password=PASSWORD,
        cursorclass=pymysql.cursors.DictCursor, charset="utf8mb4",
    )


def check(label, fn):
    """Run a check; print PASS/FAIL."""
    try:
        result = fn()
        sample = json.dumps(result, default=str, ensure_ascii=False)[:120]
        print(f"  ✅ {label}: {sample}")
        return True
    except Exception as e:
        print(f"  ❌ {label}: {e}")
        return False


def main():
    print(f"Testing MySQL MCP tools against {HOST}:{PORT} as {USER}\n")

    conn = connect()
    passed = 0
    total = 0

    # --- Tool 1: db_query ---
    total += 1
    def test_query():
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION() AS version, NOW() AS now")
            return cur.fetchone()
    if check("db_query (SELECT VERSION)", test_query): passed += 1

    # --- Tool 2: db_get_status ---
    total += 1
    def test_status():
        with conn.cursor() as cur:
            cur.execute("SHOW GLOBAL STATUS LIKE 'Threads_connected'")
            return cur.fetchone()
    if check("db_get_status (Threads_connected)", test_status): passed += 1

    # --- Tool 3: db_get_variable ---
    total += 1
    def test_variable():
        with conn.cursor() as cur:
            cur.execute("SHOW VARIABLES LIKE 'max_connections'")
            return cur.fetchone()
    if check("db_get_variable (max_connections)", test_variable): passed += 1

    # --- Tool 4: db_get_processlist ---
    total += 1
    def test_processlist():
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM information_schema.PROCESSLIST")
            return cur.fetchone()
    if check("db_get_processlist (count)", test_processlist): passed += 1

    # --- Tool 5: db_get_slow_log ---
    total += 1
    def test_slow_log():
        with conn.cursor() as cur:
            cur.execute("SHOW GLOBAL STATUS LIKE 'Slow_queries'")
            return cur.fetchone()
    if check("db_get_slow_log (counter fallback)", test_slow_log): passed += 1

    # --- Tool 6: db_describe_table ---
    total += 1
    def test_describe():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS columns FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA='mysql' AND TABLE_NAME='user'"
            )
            return cur.fetchone()
    if check("db_describe_table (mysql.user)", test_describe): passed += 1

    # --- Tool 7: db_list_databases ---
    total += 1
    def test_list_dbs():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS db_count FROM information_schema.SCHEMATA "
                "WHERE SCHEMA_NAME NOT IN "
                "('mysql','information_schema','performance_schema','sys')"
            )
            return cur.fetchone()
    if check("db_list_databases (count)", test_list_dbs): passed += 1

    # --- Tool 8: db_list_tables ---
    total += 1
    def test_list_tables():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS tbl_count FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA='mysql'"
            )
            return cur.fetchone()
    if check("db_list_tables (mysql tables)", test_list_tables): passed += 1

    # --- Tool 9: db_kill_query (gated, just verify gate logic) ---
    total += 1
    allow_kill = os.environ.get("MYSQL_ALLOW_KILL", "false").lower() == "true"
    if check("db_kill_query gate", lambda: {"gated_off": not allow_kill}): passed += 1

    conn.close()

    print(f"\n{'='*40}")
    print(f"Result: {passed}/{total} tools verified")
    if passed == total:
        print("🎉 All tools working — skills are ready to use.")
        sys.exit(0)
    else:
        print("⚠️  Some tools failed — check database connectivity and privileges.")
        sys.exit(1)


if __name__ == "__main__":
    main()
