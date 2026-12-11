"""Durable desktop reminders with at-least-once notification on restart."""
from __future__ import annotations

import threading
import time
from uuid import uuid4

from app.core.storage import Storage


class Scheduler:
    def __init__(self, store, bus, *, clock=time.time):
        self.store, self.bus, self.clock = store, bus, clock
        self.db = Storage(store.base / 'reminders.sqlite3')
        self._lock = threading.RLock()
        self._timer = None
        self._closed = False
        with self.db.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS desktop_reminders(id TEXT PRIMARY KEY, due REAL, label TEXT, period INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS reminder_migration(id TEXT PRIMARY KEY)')
            for item in store.timers.items:
                try:
                    key, due, label = str(item['id']), float(item['end']), str(item.get('label',''))
                    if db.execute('INSERT OR IGNORE INTO reminder_migration VALUES (?)',(key,)).rowcount:
                        db.execute('INSERT INTO desktop_reminders VALUES (?,?,?,0)',(key,due,label))
                except (ValueError, TypeError, KeyError):
                    continue

    def restore(self):
        """Arm delivery after subscribers have been attached."""
        with self._lock:
            self._arm_locked()

    def add(self, seconds: int, label: str = '', *, repeat_seconds: int = 0) -> str:
        if not 0 < seconds <= 365 * 86400 or not 0 <= repeat_seconds <= 365 * 86400:
            raise ValueError('Invalid reminder interval')
        if repeat_seconds and repeat_seconds < 60:
            raise ValueError('Recurrence must be at least one minute')
        key = uuid4().hex
        with self._lock:
            with self.db.transaction() as db:
                db.execute('INSERT INTO desktop_reminders VALUES (?,?,?,?)',(key,self.clock()+seconds,label,repeat_seconds))
            self._arm_locked()
        return key

    def _arm_locked(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        if self._closed:
            return
        with self.db.transaction() as db:
            due, = db.execute('SELECT min(due) FROM desktop_reminders').fetchone()
        if due is not None:
            self._timer = threading.Timer(max(.05,min(30,due-self.clock())), self._tick)
            self._timer.daemon = True
            self._timer.start()

    def _tick(self):
        with self._lock:
            if self._closed:
                return
            try:
                self.deliver_due()
            finally:
                self._arm_locked()

    def deliver_due(self) -> int:
        with self._lock:
            if self._closed:
                return 0
            now = self.clock()
            with self.db.transaction() as db:
                rows = db.execute('SELECT * FROM desktop_reminders WHERE due<=? ORDER BY due,id',(now,)).fetchall()
            for key, due, label, period in rows:
                self.bus.emit('timer_fired', label=label)
                with self.db.transaction() as db:
                    if period:
                        next_due = due + (int((now-due)//period)+1)*period
                        db.execute('UPDATE desktop_reminders SET due=? WHERE id=? AND due=?',(next_due,key,due))
                    else:
                        db.execute('DELETE FROM desktop_reminders WHERE id=? AND due=?',(key,due))
            return len(rows)

    def cancel_all(self) -> int:
        with self._lock:
            with self.db.transaction() as db:
                count = db.execute('DELETE FROM desktop_reminders').rowcount
            self._arm_locked()
            return count

    def pending(self) -> list[dict]:
        with self.db.transaction() as db:
            return [dict(id=i,end=e,label=l,repeat=p) for i,e,l,p in db.execute('SELECT * FROM desktop_reminders ORDER BY due')]

    def close(self):
        with self._lock:
            self._closed = True
            self._arm_locked()
