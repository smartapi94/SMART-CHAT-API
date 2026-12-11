import hashlib
import os
import secrets
import sqlite3
from pathlib import Path

DB_PATH = os.getenv('DATABASE_PATH', '/tmp/smart_chat.db')


def connect():
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path))
    db.row_factory = sqlite3.Row
    return db


def initialize_db():
    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS api_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL,
            key_hash TEXT NOT NULL UNIQUE,
            key_prefix TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )''')


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create_api_key(label: str) -> str:
    raw = 'smart_' + secrets.token_urlsafe(32)
    with connect() as db:
        db.execute('INSERT INTO api_keys(label,key_hash,key_prefix) VALUES(?,?,?)', (label, hash_key(raw), raw[:13]))
    return raw


def get_key_record(raw: str):
    with connect() as db:
        row = db.execute('SELECT id,label FROM api_keys WHERE key_hash=?', (hash_key(raw),)).fetchone()
    return dict(row) if row else None


def list_api_keys():
    with connect() as db:
        rows = db.execute('SELECT id,label,key_prefix,created_at FROM api_keys ORDER BY id DESC').fetchall()
    return [dict(row) for row in rows]


def delete_api_key(key_id: int) -> bool:
    with connect() as db:
        cur = db.execute('DELETE FROM api_keys WHERE id=?', (key_id,))
        return cur.rowcount > 0


def verify_admin_token(candidate: str | None) -> bool:
    expected = os.getenv('SMART_ADMIN_TOKEN', '')
    return bool(expected and candidate and secrets.compare_digest(candidate, expected))
