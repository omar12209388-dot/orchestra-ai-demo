import sqlite3, os, threading
DB_PATH = os.environ.get("ORCHESTRA_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "orchestra.db"))
_lock = threading.RLock()
SCHEMA = [
"""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, full_name TEXT, role TEXT NOT NULL, pw_hash TEXT NOT NULL, salt TEXT NOT NULL, active INTEGER DEFAULT 1, failed INTEGER DEFAULT 0, locked_until REAL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, expires REAL)""",
"""CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts TEXT, user_id INTEGER, username TEXT, action TEXT, entity TEXT, entity_id TEXT, detail TEXT, prev_hash TEXT, hash TEXT)""",
"""CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY, name TEXT UNIQUE, location TEXT, status TEXT DEFAULT 'available', supervisor_id INTEGER)""",
"""CREATE TABLE IF NOT EXISTS equipment(id INTEGER PRIMARY KEY, room_id INTEGER, kind TEXT, name TEXT, serial TEXT, status TEXT DEFAULT 'available', last_inspected TEXT, next_maintenance TEXT)""",
"""CREATE TABLE IF NOT EXISTS consumables(id INTEGER PRIMARY KEY, room_id INTEGER, name TEXT, qty INTEGER, min_qty INTEGER)""",
"""CREATE TABLE IF NOT EXISTS checklist_templates(id INTEGER PRIMARY KEY, name TEXT UNIQUE, protocol_ref TEXT, items TEXT)""",
"""CREATE TABLE IF NOT EXISTS checklist_runs(id INTEGER PRIMARY KEY, template_id INTEGER, room_id INTEGER, created_at TEXT, due_at TEXT, status TEXT DEFAULT 'open')""",
"""CREATE TABLE IF NOT EXISTS checklist_items(id INTEGER PRIMARY KEY, run_id INTEGER, idx INTEGER, text TEXT, required INTEGER DEFAULT 1, assigned_to INTEGER, done INTEGER DEFAULT 0, done_by INTEGER, done_at TEXT, note TEXT)""",
"""CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, ts TEXT, level TEXT, message TEXT, target_user INTEGER, ack INTEGER DEFAULT 0, source TEXT)""",
]
def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c
def init():
    with _lock:
        c = conn()
        for s in SCHEMA: c.execute(s)
        c.commit(); c.close()
def q(sql, args=(), one=False):
    with _lock:
        c = conn(); cur = c.execute(sql, args); rows = [dict(r) for r in cur.fetchall()]; c.commit(); c.close()
    return (rows[0] if rows else None) if one else rows
def x(sql, args=()):
    with _lock:
        c = conn(); cur = c.execute(sql, args); c.commit(); lid = cur.lastrowid; c.close()
    return lid
