"""
database.py — SQLite database layer
=====================================
Production-ready SQLite backend for the Laptop Asset Management System.

- Zero external dependencies (sqlite3 is built into Python)
- Thread-safe via check_same_thread=False + WAL mode
- Full CRUD, audit logging, EOL reference table
- DB file stored at ./data/laptop_assets.db
  (Streamlit Cloud: persists within a single deployment session;
   for true persistence across restarts, mount a volume or use
   the Streamlit Community Cloud persistent storage add-on)
"""

import sqlite3
import threading
import streamlit as st
import pandas as pd
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional
import json
import logging

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# DB PATH
# ─────────────────────────────────────────────────────────────
DB_DIR  = Path("data")
DB_PATH = DB_DIR / "laptop_assets.db"
DB_DIR.mkdir(exist_ok=True)

# Thread-local storage so each thread gets its own connection
_local = threading.local()


class DatabaseError(Exception):
    pass


# ─────────────────────────────────────────────────────────────
# CONNECTION
# ─────────────────────────────────────────────────────────────

def get_conn() -> sqlite3.Connection:
    """Return (or create) a thread-local SQLite connection."""
    if not hasattr(_local, "conn") or _local.conn is None:
        _local.conn = sqlite3.connect(
            str(DB_PATH),
            check_same_thread=False,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        _local.conn.row_factory = sqlite3.Row
        # WAL mode = concurrent reads while writing
        _local.conn.execute("PRAGMA journal_mode=WAL;")
        _local.conn.execute("PRAGMA foreign_keys=ON;")
        _local.conn.execute("PRAGMA synchronous=NORMAL;")
    return _local.conn


# ─────────────────────────────────────────────────────────────
# SCHEMA INIT
# ─────────────────────────────────────────────────────────────

def init_db():
    """Create all tables if they don't exist. Idempotent."""
    ddl = """
    -- Assets
    CREATE TABLE IF NOT EXISTS assets (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        asset_id         TEXT UNIQUE NOT NULL,
        serial_number    TEXT UNIQUE NOT NULL,
        hostname         TEXT NOT NULL,
        user_id          TEXT NOT NULL,
        model            TEXT,
        department       TEXT,
        condition        TEXT DEFAULT 'Good',
        status           TEXT DEFAULT 'Active',
        location         TEXT,
        warranty_expiry  TEXT,
        scan_date        TEXT NOT NULL,
        eol_date         TEXT,
        eol_status       TEXT DEFAULT 'unknown',
        notes            TEXT,
        created_at       TEXT DEFAULT (datetime('now')),
        updated_at       TEXT DEFAULT (datetime('now'))
    );

    -- Audit log
    CREATE TABLE IF NOT EXISTS audit_log (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        asset_id    TEXT NOT NULL,
        action      TEXT NOT NULL,
        changed_by  TEXT DEFAULT 'system',
        changed_at  TEXT DEFAULT (datetime('now')),
        old_values  TEXT,
        new_values  TEXT
    );

    -- EOL reference
    CREATE TABLE IF NOT EXISTS eol_reference (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        model_keyword TEXT UNIQUE NOT NULL,
        eol_date      TEXT NOT NULL,
        manufacturer  TEXT,
        notes         TEXT,
        updated_at    TEXT DEFAULT (datetime('now'))
    );

    -- Asset counter (thread-safe sequential IDs)
    CREATE TABLE IF NOT EXISTS asset_counter (
        id      INTEGER PRIMARY KEY,
        counter INTEGER NOT NULL DEFAULT 0
    );
    INSERT OR IGNORE INTO asset_counter (id, counter) VALUES (1, 0);

    -- Indexes
    CREATE INDEX IF NOT EXISTS idx_assets_serial     ON assets(serial_number);
    CREATE INDEX IF NOT EXISTS idx_assets_user       ON assets(user_id);
    CREATE INDEX IF NOT EXISTS idx_assets_dept       ON assets(department);
    CREATE INDEX IF NOT EXISTS idx_assets_eol_status ON assets(eol_status);
    CREATE INDEX IF NOT EXISTS idx_assets_status     ON assets(status);
    CREATE INDEX IF NOT EXISTS idx_audit_asset_id    ON audit_log(asset_id);
    CREATE INDEX IF NOT EXISTS idx_audit_changed_at  ON audit_log(changed_at);
    """
    conn = get_conn()
    conn.executescript(ddl)
    conn.commit()
    logger.info("SQLite schema initialised at %s", DB_PATH)


def seed_eol_reference():
    """Populate EOL reference table. Safe to re-run (INSERT OR IGNORE)."""
    EOL_DATA = [
        # Lenovo ThinkPad
        ("ThinkPad T470",         "2023-06-30", "Lenovo"),
        ("ThinkPad T480",         "2024-12-31", "Lenovo"),
        ("ThinkPad T490",         "2025-06-30", "Lenovo"),
        ("ThinkPad T14s",         "2026-12-31", "Lenovo"),
        ("ThinkPad T14",          "2027-12-31", "Lenovo"),
        ("ThinkPad X1 Carbon 7",  "2024-12-31", "Lenovo"),
        ("ThinkPad X1 Carbon 10", "2028-12-31", "Lenovo"),
        ("ThinkPad E580",         "2023-12-31", "Lenovo"),
        # Dell
        ("Latitude 5490",         "2023-09-30", "Dell"),
        ("Latitude 5500",         "2024-06-30", "Dell"),
        ("Latitude 5510",         "2025-12-31", "Dell"),
        ("Latitude 5520",         "2027-06-30", "Dell"),
        ("Latitude 5530",         "2028-06-30", "Dell"),
        ("Latitude 7490",         "2023-09-30", "Dell"),
        ("Latitude 7400",         "2024-09-30", "Dell"),
        ("XPS 15 9570",           "2023-12-31", "Dell"),
        # HP
        ("EliteBook 840 G5",      "2023-12-31", "HP"),
        ("EliteBook 840 G6",      "2025-06-30", "HP"),
        ("EliteBook 840 G7",      "2026-06-30", "HP"),
        ("EliteBook 840 G8",      "2027-12-31", "HP"),
        ("EliteBook 850 G8",      "2027-12-31", "HP"),
        ("ProBook 450 G8",        "2026-12-31", "HP"),
        # Apple
        ("MacBook Pro 2019",      "2024-10-31", "Apple"),
        ("MacBook Pro 2020",      "2025-10-31", "Apple"),
        ("MacBook Pro 2021",      "2026-10-31", "Apple"),
        ("MacBook Pro 2023",      "2028-10-31", "Apple"),
        ("MacBook Air 2020",      "2025-10-31", "Apple"),
        ("MacBook Air M2",        "2028-10-31", "Apple"),
        # Microsoft
        ("Surface Pro 7",         "2024-10-13", "Microsoft"),
        ("Surface Pro 8",         "2026-10-13", "Microsoft"),
        ("Surface Pro 9",         "2028-10-13", "Microsoft"),
        ("Surface Laptop 3",      "2024-10-13", "Microsoft"),
        ("Surface Laptop 4",      "2026-04-10", "Microsoft"),
        # Asus / Acer
        ("ZenBook 14 UX425",      "2024-12-31", "Asus"),
        ("Aspire 5 A515",         "2024-12-31", "Acer"),
    ]
    conn = get_conn()
    conn.executemany(
        "INSERT OR IGNORE INTO eol_reference (model_keyword, eol_date, manufacturer) VALUES (?,?,?)",
        EOL_DATA,
    )
    conn.commit()


# ─────────────────────────────────────────────────────────────
# EOL UTILITIES
# ─────────────────────────────────────────────────────────────

def lookup_eol_from_db(model: str) -> Optional[str]:
    """Find the EOL date for a given model string by keyword match."""
    if not model:
        return None
    conn = get_conn()
    # Fetch all keywords and match in Python (SQLite LIKE is case-insensitive by default for ASCII)
    rows = conn.execute(
        "SELECT model_keyword, eol_date FROM eol_reference ORDER BY LENGTH(model_keyword) DESC"
    ).fetchall()
    model_lower = model.lower()
    for row in rows:
        if row["model_keyword"].lower() in model_lower:
            return row["eol_date"]
    return None


def compute_eol_status(eol_date_str: Optional[str]) -> str:
    if not eol_date_str:
        return "unknown"
    try:
        eol   = date.fromisoformat(eol_date_str[:10])
        today = date.today()
        if eol <= today:
            return "expired"
        elif eol <= today + timedelta(days=180):
            return "warning"
        return "ok"
    except Exception:
        return "unknown"


# ─────────────────────────────────────────────────────────────
# ASSET ID GENERATION
# ─────────────────────────────────────────────────────────────

def next_asset_id() -> str:
    """Atomically increment counter and return next Asset ID."""
    conn = get_conn()
    cur = conn.execute(
        "UPDATE asset_counter SET counter = counter + 1 WHERE id = 1 RETURNING counter"
    )
    row = cur.fetchone()
    conn.commit()
    return f"AST-{row['counter']:04d}"


def peek_next_asset_id() -> str:
    """Preview next Asset ID without incrementing."""
    conn = get_conn()
    row = conn.execute("SELECT counter + 1 AS next FROM asset_counter WHERE id = 1").fetchone()
    return f"AST-{row['next']:04d}"


# ─────────────────────────────────────────────────────────────
# CRUD — ASSETS
# ─────────────────────────────────────────────────────────────

def insert_asset(data: dict, changed_by: str = "system") -> str:
    """Insert a new asset. Returns asset_id. Raises DatabaseError on duplicate."""
    eol_status = compute_eol_status(data.get("eol_date"))
    now = datetime.now().isoformat(timespec="seconds")

    sql = """
        INSERT INTO assets (
            asset_id, serial_number, hostname, user_id, model,
            department, condition, status, location, warranty_expiry,
            scan_date, eol_date, eol_status, notes, created_at, updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """
    params = (
        data["asset_id"],
        data["serial_number"],
        data["hostname"],
        data["user_id"],
        data.get("model") or None,
        data.get("department") or None,
        data.get("condition", "Good"),
        data.get("status", "Active"),
        data.get("location") or None,
        data.get("warranty_expiry") or None,
        data.get("scan_date", date.today().isoformat()),
        data.get("eol_date") or None,
        eol_status,
        data.get("notes") or None,
        now, now,
    )

    conn = get_conn()
    try:
        conn.execute(sql, params)
        conn.execute(
            "INSERT INTO audit_log (asset_id, action, changed_by, new_values, changed_at) VALUES (?,?,?,?,?)",
            (data["asset_id"], "INSERT", changed_by, json.dumps(data), now),
        )
        conn.commit()
        return data["asset_id"]
    except sqlite3.IntegrityError as e:
        conn.rollback()
        msg = str(e)
        if "serial_number" in msg:
            raise DatabaseError(f"Serial number '{data['serial_number']}' already exists.")
        if "asset_id" in msg:
            raise DatabaseError(f"Asset ID '{data['asset_id']}' already exists.")
        raise DatabaseError(f"Integrity error: {e}")
    except Exception as e:
        conn.rollback()
        raise DatabaseError(f"Insert failed: {e}")


def fetch_all_assets(
    search: str = "",
    status_filter: list = None,
    dept_filter: list = None,
    eol_filter: list = None,
) -> pd.DataFrame:
    """Fetch assets with optional filters. Returns a DataFrame."""
    conditions = ["1=1"]
    params = []

    if search:
        conditions.append("""(
            LOWER(asset_id)      LIKE ? OR
            LOWER(serial_number) LIKE ? OR
            LOWER(hostname)      LIKE ? OR
            LOWER(user_id)       LIKE ?
        )""")
        term = f"%{search.lower()}%"
        params += [term, term, term, term]

    if status_filter:
        placeholders = ",".join(["?"] * len(status_filter))
        conditions.append(f"status IN ({placeholders})")
        params += status_filter

    if dept_filter:
        placeholders = ",".join(["?"] * len(dept_filter))
        conditions.append(f"department IN ({placeholders})")
        params += dept_filter

    if eol_filter:
        placeholders = ",".join(["?"] * len(eol_filter))
        conditions.append(f"eol_status IN ({placeholders})")
        params += eol_filter

    sql = f"""
        SELECT
            asset_id       AS "Asset ID",
            serial_number  AS "Serial Number",
            hostname       AS "Hostname",
            user_id        AS "User ID",
            model          AS "Model",
            department     AS "Department",
            condition      AS "Condition",
            status         AS "Status",
            location       AS "Location",
            warranty_expiry AS "Warranty Expiry",
            scan_date      AS "Scan Date",
            eol_date       AS "EOL Date",
            eol_status     AS "EOL Status",
            notes          AS "Notes",
            created_at     AS "Created At",
            updated_at     AS "Last Updated"
        FROM assets
        WHERE {" AND ".join(conditions)}
        ORDER BY created_at DESC
    """
    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


def fetch_asset_by_id(asset_id: str) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
    return dict(row) if row else None


def fetch_asset_by_serial(serial: str) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM assets WHERE LOWER(serial_number) = LOWER(?)", (serial,)
    ).fetchone()
    return dict(row) if row else None


def update_asset(asset_id: str, data: dict, changed_by: str = "system") -> bool:
    old = fetch_asset_by_id(asset_id)
    if not old:
        return False

    eol_status = compute_eol_status(data.get("eol_date"))
    now = datetime.now().isoformat(timespec="seconds")

    sql = """
        UPDATE assets SET
            hostname        = ?,
            user_id         = ?,
            model           = ?,
            department      = ?,
            condition       = ?,
            status          = ?,
            location        = ?,
            warranty_expiry = ?,
            eol_date        = ?,
            eol_status      = ?,
            notes           = ?,
            updated_at      = ?
        WHERE asset_id = ?
    """
    conn = get_conn()
    try:
        conn.execute(sql, (
            data.get("hostname"),
            data.get("user_id"),
            data.get("model") or None,
            data.get("department") or None,
            data.get("condition", "Good"),
            data.get("status", "Active"),
            data.get("location") or None,
            data.get("warranty_expiry") or None,
            data.get("eol_date") or None,
            eol_status,
            data.get("notes") or None,
            now,
            asset_id,
        ))
        conn.execute(
            "INSERT INTO audit_log (asset_id, action, changed_by, old_values, new_values, changed_at) VALUES (?,?,?,?,?,?)",
            (asset_id, "UPDATE", changed_by, json.dumps({k: str(v) for k, v in old.items()}), json.dumps(data), now),
        )
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        raise DatabaseError(f"Update failed: {e}")


def delete_asset(asset_id: str, changed_by: str = "system") -> bool:
    old = fetch_asset_by_id(asset_id)
    if not old:
        return False
    now = datetime.now().isoformat(timespec="seconds")
    conn = get_conn()
    try:
        conn.execute("DELETE FROM assets WHERE asset_id = ?", (asset_id,))
        conn.execute(
            "INSERT INTO audit_log (asset_id, action, changed_by, old_values, changed_at) VALUES (?,?,?,?,?)",
            (asset_id, "DELETE", changed_by, json.dumps({k: str(v) for k, v in old.items()}), now),
        )
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        raise DatabaseError(f"Delete failed: {e}")


def bulk_insert_assets(records: list, changed_by: str = "import") -> tuple:
    """Insert many assets. Returns (success_count, error_list)."""
    success, errors = 0, []
    for rec in records:
        try:
            if not rec.get("asset_id"):
                rec["asset_id"] = next_asset_id()
            if not rec.get("eol_date"):
                rec["eol_date"] = lookup_eol_from_db(rec.get("model", ""))
            insert_asset(rec, changed_by=changed_by)
            success += 1
        except DatabaseError as e:
            errors.append({"serial": rec.get("serial_number", "?"), "error": str(e)})
    return success, errors


# ─────────────────────────────────────────────────────────────
# DASHBOARD STATS
# ─────────────────────────────────────────────────────────────

def fetch_dashboard_stats() -> dict:
    conn = get_conn()
    row = conn.execute("""
        SELECT
            COUNT(*)                                          AS total,
            SUM(CASE WHEN status='Active'    THEN 1 ELSE 0 END) AS active,
            SUM(CASE WHEN status='In Repair' THEN 1 ELSE 0 END) AS in_repair,
            SUM(CASE WHEN status='Retired'   THEN 1 ELSE 0 END) AS retired,
            SUM(CASE WHEN eol_status='expired' THEN 1 ELSE 0 END) AS eol_expired,
            SUM(CASE WHEN eol_status='warning' THEN 1 ELSE 0 END) AS eol_warning,
            SUM(CASE WHEN eol_status='ok'      THEN 1 ELSE 0 END) AS eol_ok
        FROM assets
    """).fetchone()
    return dict(row)


def fetch_dept_breakdown() -> pd.DataFrame:
    conn = get_conn()
    rows = conn.execute("""
        SELECT
            COALESCE(department,'Unknown') AS "Department",
            COUNT(*)                       AS "Total",
            SUM(CASE WHEN status='Active'      THEN 1 ELSE 0 END) AS "Active",
            SUM(CASE WHEN eol_status='expired' THEN 1 ELSE 0 END) AS "EOL Expired",
            SUM(CASE WHEN eol_status='warning' THEN 1 ELSE 0 END) AS "Near EOL"
        FROM assets
        GROUP BY department
        ORDER BY "Total" DESC
    """).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


def fetch_recent_scans(limit: int = 10) -> pd.DataFrame:
    conn = get_conn()
    rows = conn.execute("""
        SELECT asset_id AS "Asset ID", serial_number AS "Serial Number",
               hostname AS "Hostname", user_id AS "User ID",
               model AS "Model", scan_date AS "Scan Date", eol_status AS "EOL Status"
        FROM assets ORDER BY created_at DESC LIMIT ?
    """, (limit,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


def fetch_eol_assets() -> pd.DataFrame:
    conn = get_conn()
    rows = conn.execute("""
        SELECT asset_id AS "Asset ID", serial_number AS "Serial Number",
               hostname AS "Hostname", user_id AS "User ID",
               model AS "Model", department AS "Department",
               status AS "Status", eol_date AS "EOL Date",
               eol_status AS "EOL Status", notes AS "Notes"
        FROM assets
        WHERE eol_status IN ('expired','warning')
        ORDER BY eol_date ASC
    """).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


def fetch_model_breakdown() -> pd.DataFrame:
    conn = get_conn()
    rows = conn.execute("""
        SELECT
            COALESCE(model,'Unknown') AS "Model",
            COUNT(*)                  AS "Count",
            MIN(eol_date)             AS "EOL Date",
            eol_status                AS "EOL Status"
        FROM assets
        GROUP BY model
        ORDER BY "Count" DESC
    """).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


# ─────────────────────────────────────────────────────────────
# AUDIT LOG
# ─────────────────────────────────────────────────────────────

def fetch_audit_log(asset_id: str = None, limit: int = 100) -> pd.DataFrame:
    conn = get_conn()
    if asset_id:
        rows = conn.execute("""
            SELECT asset_id AS "Asset ID", action AS "Action",
                   changed_by AS "Changed By", changed_at AS "Changed At"
            FROM audit_log WHERE asset_id = ?
            ORDER BY changed_at DESC LIMIT ?
        """, (asset_id, limit)).fetchall()
    else:
        rows = conn.execute("""
            SELECT asset_id AS "Asset ID", action AS "Action",
                   changed_by AS "Changed By", changed_at AS "Changed At"
            FROM audit_log ORDER BY changed_at DESC LIMIT ?
        """, (limit,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


# ─────────────────────────────────────────────────────────────
# EOL REFERENCE (admin)
# ─────────────────────────────────────────────────────────────

def fetch_eol_reference() -> pd.DataFrame:
    conn = get_conn()
    rows = conn.execute("""
        SELECT model_keyword AS "Model", manufacturer AS "Manufacturer",
               eol_date AS "EOL Date", updated_at AS "Last Updated"
        FROM eol_reference ORDER BY manufacturer, model_keyword
    """).fetchall()
    return pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()


def upsert_eol_reference(model_keyword: str, eol_date: str, manufacturer: str):
    now = datetime.now().isoformat(timespec="seconds")
    conn = get_conn()
    try:
        conn.execute("""
            INSERT INTO eol_reference (model_keyword, eol_date, manufacturer, updated_at)
            VALUES (?,?,?,?)
            ON CONFLICT(model_keyword) DO UPDATE SET
                eol_date     = excluded.eol_date,
                manufacturer = excluded.manufacturer,
                updated_at   = excluded.updated_at
        """, (model_keyword, eol_date, manufacturer, now))
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise DatabaseError(f"EOL upsert failed: {e}")


# ─────────────────────────────────────────────────────────────
# DB BACKUP (download as file)
# ─────────────────────────────────────────────────────────────

def backup_db() -> bytes:
    """Return a binary copy of the SQLite database file for download."""
    import shutil, io
    buf = io.BytesIO()
    # Use SQLite's backup API for a consistent snapshot
    src = get_conn()
    dst = sqlite3.connect(":memory:")
    src.backup(dst)
    # Write in-memory DB to bytes
    tmp_path = DB_DIR / "_backup_tmp.db"
    dst.backup(sqlite3.connect(str(tmp_path)))
    dst.close()
    buf.write(tmp_path.read_bytes())
    tmp_path.unlink(missing_ok=True)
    return buf.getvalue()
