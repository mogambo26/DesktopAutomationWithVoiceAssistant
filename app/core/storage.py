"""Local SQLite memory and persistent reminder delivery queue."""
from __future__ import annotations

import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


class Storage:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY, kind TEXT, value TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, enabled INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY, due REAL NOT NULL, label TEXT NOT NULL)')

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level='IMMEDIATE')
        try:
            with db:
                yield db
        finally:
            db.close()

    def enabled(self, key: str, default: bool = False) -> bool:
        with self.transaction() as db:
            row = db.execute('SELECT enabled FROM preferences WHERE key=?', (key,)).fetchone()
            return bool(row[0]) if row else default

    def set_enabled(self, key: str, enabled: bool) -> None:
        with self.transaction() as db:
            db.execute('INSERT OR REPLACE INTO preferences VALUES (?, ?)', (key, int(enabled)))

    def add(self, kind: str, value: str) -> bool:
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT enabled FROM preferences WHERE key='memory'").fetchone()
            if kind == 'fact' and row is not None and not row[0]:
                return False
            db.execute('INSERT INTO entries(kind,value) VALUES (?,?)', (kind,value))
            return True

    def list(self, kind: str, limit: int = 50) -> list[str]:
        with self.transaction() as db:
            return [r[0] for r in db.execute('SELECT value FROM entries WHERE kind=? ORDER BY id DESC LIMIT ?', (kind,limit))]

    def clear(self, kind: str) -> None:
        with self.transaction() as db:
            db.execute('DELETE FROM entries WHERE kind=?', (kind,))

    def cloud_context(self) -> str:
        with self.transaction() as db:
            db.execute('BEGIN')
            flags = dict(db.execute('SELECT key,enabled FROM preferences'))
            if not flags.get('share_memory', False) or not flags.get('memory', True):
                return ''
            return '\n'.join(r[0] for r in db.execute("SELECT value FROM entries WHERE kind='fact' ORDER BY id DESC LIMIT 10"))[:3000]

    def schedule(self, due: float, label: str) -> str:
        item = uuid4().hex
        with self.transaction() as db:
            db.execute('INSERT INTO reminders VALUES (?,?,?)', (item,due,label))
        return item

    def due(self, now: float | None = None) -> list[tuple[str, float, str]]:
        with self.transaction() as db:
            return db.execute('SELECT id,due,label FROM reminders WHERE due<=? ORDER BY due,id', (time.time() if now is None else now,)).fetchall()

    def acknowledge(self, item: str) -> None:
        with self.transaction() as db:
            db.execute('DELETE FROM reminders WHERE id=?', (item,))

    def cancel_all(self) -> int:
        with self.transaction() as db:
            return db.execute('DELETE FROM reminders').rowcount
