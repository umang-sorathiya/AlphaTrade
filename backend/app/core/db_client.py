"""
Unified Database Client
Supports SQLite for local execution and Postgres / Supabase when DATABASE_URL is provided.
Initializes tables matching db/schema.sql.
"""
import os
import sqlite3
import json
import uuid
from datetime import datetime
from typing import Any, List, Dict, Optional

DB_PATH = os.getenv("SQLITE_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "..", "db", "platform.db"))

def get_connection():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 30000;")
    except Exception:
        pass
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT,
        created_at TEXT NOT NULL
    );
    """)

    # Migrate users
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN password_hash TEXT;")
    except Exception:
        pass

    # Accounts table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS accounts (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        broker_type TEXT NOT NULL,
        asset_class TEXT NOT NULL,
        label TEXT NOT NULL,
        credentials_encrypted TEXT NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 1,
        balance REAL DEFAULT 0.0,
        equity REAL DEFAULT 0.0,
        margin REAL DEFAULT 0.0,
        free_margin REAL DEFAULT 0.0,
        margin_level REAL DEFAULT 0.0,
        floating_pnl REAL DEFAULT 0.0,
        currency TEXT DEFAULT 'USD',
        updated_at TEXT,
        created_at TEXT NOT NULL
    );
    """)

    for col, col_type in [
        ("balance", "REAL DEFAULT 0.0"),
        ("equity", "REAL DEFAULT 0.0"),
        ("margin", "REAL DEFAULT 0.0"),
        ("free_margin", "REAL DEFAULT 0.0"),
        ("margin_level", "REAL DEFAULT 0.0"),
        ("floating_pnl", "REAL DEFAULT 0.0"),
        ("currency", "TEXT DEFAULT 'USD'"),
        ("updated_at", "TEXT")
    ]:
        try:
            cursor.execute(f"ALTER TABLE accounts ADD COLUMN {col} {col_type};")
        except Exception:
            pass

    # Strategies table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS strategies (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        strategy_type TEXT NOT NULL,
        config TEXT NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)

    # Strategy account links
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS strategy_account_links (
        id TEXT PRIMARY KEY,
        strategy_id TEXT NOT NULL,
        account_id TEXT NOT NULL,
        is_live INTEGER NOT NULL DEFAULT 0,
        max_position_size REAL,
        max_daily_loss REAL,
        created_at TEXT NOT NULL,
        UNIQUE(strategy_id, account_id)
    );
    """)

    # Trades table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS trades (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        account_id TEXT NOT NULL,
        strategy_id TEXT NOT NULL,
        ticket TEXT,
        symbol TEXT NOT NULL,
        side TEXT NOT NULL,
        quantity REAL NOT NULL,
        entry_price REAL,
        current_price REAL,
        exit_price REAL,
        sl REAL DEFAULT 0.0,
        tp REAL DEFAULT 0.0,
        status TEXT NOT NULL,
        pnl REAL,
        opened_at TEXT NOT NULL,
        closed_at TEXT
    );
    """)

    for col, col_type in [
        ("ticket", "TEXT"),
        ("current_price", "REAL"),
        ("sl", "REAL DEFAULT 0.0"),
        ("tp", "REAL DEFAULT 0.0")
    ]:
        try:
            cursor.execute(f"ALTER TABLE trades ADD COLUMN {col} {col_type};")
        except Exception:
            pass

    # Backtest results table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS backtest_results (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        strategy_id TEXT NOT NULL,
        symbol TEXT NOT NULL,
        date_range_start TEXT NOT NULL,
        date_range_end TEXT NOT NULL,
        equity_curve TEXT,
        win_rate REAL,
        max_drawdown REAL,
        sharpe_ratio REAL,
        trade_list TEXT,
        created_at TEXT NOT NULL
    );
    """)

    # Risk limits table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS risk_limits (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        account_id TEXT,
        max_position_size REAL,
        max_daily_loss REAL,
        kill_switch_active INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    """)

    # Ensure demo user exists
    cursor.execute("SELECT id FROM users WHERE id = 'demo-user'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO users (id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            ("demo-user", "founder@trader.io", "", datetime.utcnow().isoformat())
        )
        cursor.execute(
            "INSERT INTO risk_limits (id, user_id, max_position_size, max_daily_loss, kill_switch_active, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            (str(uuid.uuid4()), "demo-user", 10.0, 500.0, datetime.utcnow().isoformat())
        )

    conn.commit()
    conn.close()

init_db()

def fetch_all(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def fetch_one(query: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def execute_query(query: str, params: tuple = ()) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected
