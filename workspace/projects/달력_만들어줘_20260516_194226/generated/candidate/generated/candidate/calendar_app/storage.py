import sqlite3
from pathlib import Path


class EventStorage:
    def __init__(self, db_path='data/calendar_app.sqlite3'):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._connect() as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    memo TEXT DEFAULT ''
                )
            ''')

    def add_event(self, title, event_date, memo=''):
        with self._connect() as conn:
            conn.execute('INSERT INTO events(title, event_date, memo) VALUES (?, ?, ?)', (title, event_date, memo))

    def list_events(self, event_date):
        with self._connect() as conn:
            cur = conn.execute('SELECT id, title, event_date, memo FROM events WHERE event_date=? ORDER BY id DESC', (event_date,))
            return cur.fetchall()

    def delete_event(self, event_id):
        with self._connect() as conn:
            conn.execute('DELETE FROM events WHERE id=?', (event_id,))
