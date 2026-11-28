import hashlib
import secrets
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, team TEXT NOT NULL, name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE, password TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('manager','employee')), payroll INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS updates (
    id INTEGER PRIMARY KEY, team TEXT NOT NULL, author INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY, team TEXT NOT NULL, assigned_to INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL, due TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY, team TEXT NOT NULL, author INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""
DEMO_USERS = (
    ("Alex Morgan", "alex@staffflow.example", "manager", 0),
    ("Maya Lewis", "maya@staffflow.example", "employee", 0),
    ("Sam Cole", "sam@staffflow.example", "employee", 1),
)
DEMO_PASSWORD = "StaffFlow-Demo-2026"


def digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)


def encode_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + "." + digest(password, salt).hex()


def check_password(password: str, encoded: str) -> bool:
    salt, hashed = encoded.split(".")
    return secrets.compare_digest(digest(password, bytes.fromhex(salt)), bytes.fromhex(hashed))


def connect(path: Path):
    db = sqlite3.connect(path, timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def initialise(path: Path, demo: bool):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = connect(path)
    try:
        db.executescript(SCHEMA)
        if not demo:
            return
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return
        ids = []
        for name, email, role, payroll in DEMO_USERS:
            cursor = db.execute("INSERT INTO users(team,name,email,password,role,payroll) VALUES(?,?,?,?,?,?)",
                                ("Operations", name, email, encode_password(DEMO_PASSWORD), role, payroll))
            ids.append(cursor.lastrowid)
        manager, employee, coordinator = ids
        today = date.today()
        db.execute("INSERT INTO updates(team,author,title,body) VALUES(?,?,?,?)", (
            "Operations", manager, "Friday handover notes",
            "Please record any open jobs in your handover before you finish. Add anything the next shift needs to know."))
        db.executemany("INSERT INTO tasks(team,assigned_to,title,due) VALUES(?,?,?,?)", [
            ("Operations", employee, "Review the handover checklist", today.isoformat()),
            ("Operations", coordinator, "Check the monthly payroll export", (today + timedelta(days=2)).isoformat())])
        db.commit()
    finally:
        db.close()
