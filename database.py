"""
database.py
-----------
All the code that talks to the database lives in this file.

There is ONE central database. Everybody, on every site, works in the same
database through the web app, so the data is always live and up to date.
In this prototype the database is SQLite (one file). In a real system it would
be a central database server (for example PostgreSQL) on the company network.

Tables:
  1. equipment  -> the GSE items and where they are now
  2. movements  -> every time an item moves to another site
  3. findings   -> the findings / improvements (from the audit or reported by people)
  4. history    -> a log of every change (who changed what, and when)
"""

import sqlite3
from datetime import date, datetime

DB_PATH = "gse_tracker.db"

# Fixed choices, shown as drop-down lists so everybody enters data the same way.
# "Submitted" = reported by someone, waiting for a reviewer to check it.
STATUSES = ["Submitted", "Open", "In progress", "Done"]
PRIORITIES = ["High", "Medium", "Low"]
CATEGORIES = ["Safety", "Documentation", "Maintenance", "Calibration", "Design", "Procedure"]
GSE_TYPES = ["MGSE (mechanical)", "EGSE (electrical)", "OGSE (optical)", "Other"]
SITES = ["Delft – Integration hall", "Delft – Optics lab", "Delft – Test lab",
         "Noordwijk – Test centre", "External supplier", "In transport"]


def connect():
    """Open the database (created automatically if it does not exist)."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS equipment (
            eq_id        TEXT PRIMARY KEY,      -- e.g. MGSE-01 (also printed on the QR sticker)
            name         TEXT NOT NULL,
            gse_type     TEXT,
            site         TEXT,                  -- where the item is NOW
            responsible  TEXT
        );

        CREATE TABLE IF NOT EXISTS movements (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            eq_id        TEXT REFERENCES equipment(eq_id),
            from_site    TEXT,
            to_site      TEXT,
            moved_at     TEXT,
            moved_by     TEXT,
            note         TEXT
        );

        CREATE TABLE IF NOT EXISTS findings (
            code         TEXT PRIMARY KEY,      -- e.g. F-001
            eq_id        TEXT NOT NULL REFERENCES equipment(eq_id),
            description  TEXT NOT NULL,
            category     TEXT,
            priority     TEXT,
            status       TEXT,
            owner        TEXT,
            due_date     TEXT,                  -- YYYY-MM-DD
            report_ref   TEXT,                  -- section in the audit report (if any)
            source       TEXT,                  -- "Audit report" or "Reported by user"
            reported_by  TEXT,
            site         TEXT,                  -- where the problem was seen
            created      TEXT,
            updated      TEXT,
            updated_by   TEXT
        );

        CREATE TABLE IF NOT EXISTS history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_code TEXT,
            changed_at   TEXT,
            changed_by   TEXT,
            field        TEXT,
            old_value    TEXT,
            new_value    TEXT
        );
    """)
    conn.commit()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- equipment & locations
def list_equipment(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM equipment ORDER BY eq_id")]


def get_equipment(conn, eq_id):
    row = conn.execute("SELECT * FROM equipment WHERE eq_id = ?", (eq_id,)).fetchone()
    return dict(row) if row else None


def add_equipment(conn, eq_id, name, gse_type, site, responsible):
    conn.execute("INSERT INTO equipment VALUES (?, ?, ?, ?, ?)",
                 (eq_id.strip(), name.strip(), gse_type, site, responsible.strip()))
    conn.commit()


def move_equipment(conn, eq_id, to_site, user, note=""):
    """Register that an item moved to another site, and keep the movement history."""
    from_site = get_equipment(conn, eq_id)["site"]
    conn.execute("UPDATE equipment SET site = ? WHERE eq_id = ?", (to_site, eq_id))
    conn.execute("""INSERT INTO movements (eq_id, from_site, to_site, moved_at, moved_by, note)
                    VALUES (?, ?, ?, ?, ?, ?)""", (eq_id, from_site, to_site, now(), user, note))
    conn.commit()


def list_movements(conn):
    rows = conn.execute("""SELECT m.*, e.name FROM movements m JOIN equipment e ON m.eq_id = e.eq_id
                           ORDER BY m.id DESC""")
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- findings
def list_findings(conn):
    rows = conn.execute("""
        SELECT f.*, e.name AS equipment_name, e.gse_type, e.site AS equipment_site
        FROM findings f JOIN equipment e ON f.eq_id = e.eq_id
        ORDER BY f.code
    """)
    return [dict(r) for r in rows]


def next_code(conn):
    row = conn.execute("SELECT code FROM findings ORDER BY code DESC LIMIT 1").fetchone()
    number = int(row["code"].split("-")[1]) + 1 if row else 1
    return f"F-{number:03d}"


def add_finding(conn, data, user):
    """Add a finding. 'data' is a dictionary with the finding fields."""
    record = {"category": "", "priority": "Medium", "status": "Open", "owner": "", "due_date": "",
              "report_ref": "", "source": "Audit report", "reported_by": user, "site": ""}
    record.update(data)
    record["code"] = next_code(conn)
    record["created"] = now()
    record["user"] = user
    conn.execute("""
        INSERT INTO findings (code, eq_id, description, category, priority, status, owner, due_date,
                              report_ref, source, reported_by, site, created, updated, updated_by)
        VALUES (:code, :eq_id, :description, :category, :priority, :status, :owner, :due_date,
                :report_ref, :source, :reported_by, :site, :created, :created, :user)
    """, record)
    log_change(conn, record["code"], user, "created", "", record["description"])
    conn.commit()
    return record["code"]


def update_finding(conn, code, new_data, user):
    """Save changes, and write every changed field to the history."""
    old = dict(conn.execute("SELECT * FROM findings WHERE code = ?", (code,)).fetchone())
    for field, new_value in new_data.items():
        if str(old.get(field) or "") != str(new_value or ""):
            log_change(conn, code, user, field, old.get(field), new_value)
            conn.execute(f"UPDATE findings SET {field} = ? WHERE code = ?", (new_value, code))
    conn.execute("UPDATE findings SET updated = ?, updated_by = ? WHERE code = ?", (now(), user, code))
    conn.commit()


# ---------------------------------------------------------------- history
def log_change(conn, code, user, field, old, new):
    conn.execute("""INSERT INTO history (finding_code, changed_at, changed_by, field, old_value, new_value)
                    VALUES (?, ?, ?, ?, ?, ?)""", (code, now(), user, field, str(old or ""), str(new or "")))


def list_history(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM history ORDER BY id DESC")]


# ---------------------------------------------------------------- data check
def quality_check(conn):
    """Find problems in the data, so the database stays correct and complete."""
    problems = []
    today = date.today().isoformat()
    for f in list_findings(conn):
        if f["status"] == "Submitted":
            problems.append((f["code"], "Reported by a user, still waiting for review"))
            continue
        if not f["owner"]:
            problems.append((f["code"], "No owner: nobody is responsible"))
        if f["source"] == "Audit report" and not f["report_ref"]:
            problems.append((f["code"], "No reference to the audit report"))
        if not f["due_date"]:
            problems.append((f["code"], "High priority but no due date" if f["priority"] == "High" else "No due date"))
        elif f["status"] != "Done" and f["due_date"] < today:
            problems.append((f["code"], f"Overdue: due {f['due_date']}, still '{f['status']}'"))
    return problems
