-- ════════════════════════════════════════════════════════════
-- LAPTOP ASSET MANAGEMENT SYSTEM — SQLite Schema
-- For reference only. The app creates these tables automatically
-- via database.py init_db() on first run.
-- You can also run this in DB Browser for SQLite to inspect/init.
-- ════════════════════════════════════════════════════════════

-- ── 1. ASSETS ───────────────────────────────────────────────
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
    warranty_expiry  TEXT,          -- stored as YYYY-MM-DD string
    scan_date        TEXT NOT NULL, -- stored as YYYY-MM-DD string
    eol_date         TEXT,          -- stored as YYYY-MM-DD string
    eol_status       TEXT DEFAULT 'unknown', -- expired | warning | ok | unknown
    notes            TEXT,
    created_at       TEXT DEFAULT (datetime('now')),
    updated_at       TEXT DEFAULT (datetime('now'))
);

-- ── 2. AUDIT LOG ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id    TEXT NOT NULL,
    action      TEXT NOT NULL,      -- INSERT | UPDATE | DELETE
    changed_by  TEXT DEFAULT 'system',
    changed_at  TEXT DEFAULT (datetime('now')),
    old_values  TEXT,               -- JSON string
    new_values  TEXT                -- JSON string
);

-- ── 3. EOL REFERENCE ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS eol_reference (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    model_keyword TEXT UNIQUE NOT NULL,
    eol_date      TEXT NOT NULL,
    manufacturer  TEXT,
    notes         TEXT,
    updated_at    TEXT DEFAULT (datetime('now'))
);

-- ── 4. ASSET COUNTER ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS asset_counter (
    id      INTEGER PRIMARY KEY,
    counter INTEGER NOT NULL DEFAULT 0
);
INSERT OR IGNORE INTO asset_counter (id, counter) VALUES (1, 0);

-- ── 5. INDEXES ───────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_assets_serial     ON assets(serial_number);
CREATE INDEX IF NOT EXISTS idx_assets_user       ON assets(user_id);
CREATE INDEX IF NOT EXISTS idx_assets_dept       ON assets(department);
CREATE INDEX IF NOT EXISTS idx_assets_eol_status ON assets(eol_status);
CREATE INDEX IF NOT EXISTS idx_assets_status     ON assets(status);
CREATE INDEX IF NOT EXISTS idx_audit_asset_id    ON audit_log(asset_id);
CREATE INDEX IF NOT EXISTS idx_audit_changed_at  ON audit_log(changed_at);

-- ── 6. SAMPLE DATA (optional — remove before production) ─────
/*
INSERT OR IGNORE INTO asset_counter (id, counter) VALUES (1, 5);

INSERT OR IGNORE INTO assets
    (asset_id, serial_number, hostname, user_id, model, department, condition, status, location, scan_date, eol_date, eol_status, notes)
VALUES
    ('AST-0001','SN-LNV-TH4701','CORP-LT-001','jsmith','ThinkPad T470','Finance','Fair','Active','HQ Floor 2','2025-01-15','2023-06-30','expired','Flagged for replacement'),
    ('AST-0002','SN-DELL-LAT550','CORP-LT-002','mjohnson','Latitude 5500','HR','Good','Active','HQ Floor 3','2025-02-01','2024-06-30','expired',NULL),
    ('AST-0003','SN-HP-EBK840G8','CORP-LT-003','alee','EliteBook 840 G8','Engineering','Excellent','Active','Remote','2025-02-10','2027-12-31','ok','Senior dev machine'),
    ('AST-0004','SN-APL-MBP2020','CORP-MAC-001','rbrown','MacBook Pro 2020','Marketing','Good','Active','Branch Office','2025-01-28','2025-10-31','warning',NULL),
    ('AST-0005','SN-MS-SRFP9','CORP-SRF-001','kwilliams','Surface Pro 9','Sales','Excellent','Active','HQ Floor 1','2025-02-15','2028-10-13','ok','Executive device');
*/

-- ── 7. USEFUL QUERIES ────────────────────────────────────────

-- All expired/near-EOL assets:
-- SELECT * FROM assets WHERE eol_status IN ('expired','warning') ORDER BY eol_date;

-- Department summary:
-- SELECT department, COUNT(*) AS total,
--        SUM(CASE WHEN eol_status='expired' THEN 1 ELSE 0 END) AS eol_expired
-- FROM assets GROUP BY department;

-- Full audit trail for one asset:
-- SELECT * FROM audit_log WHERE asset_id = 'AST-0001' ORDER BY changed_at DESC;

-- Assets scanned today:
-- SELECT * FROM assets WHERE scan_date = date('now');
