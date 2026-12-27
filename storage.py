from contextlib import contextmanager
from pathlib import Path
import sqlite3

from processing import local_summary
from train import ROOT, classify


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def lookup(conn, case_id):
        row = conn.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if row is None:
            raise LookupError("Case not found. Refresh the queue.")
        return dict(row)

    def all(self):
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM cases ORDER BY id DESC")]

    def get(self, case_id):
        with self.connect() as conn:
            return self.lookup(conn, case_id)

    def submit(self, model, source, text):
        label, score = classify(model, text)
        with self.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO cases(source,body,prediction,confidence,summary) VALUES(?,?,?,?,?)",
                (source, text, label, score, local_summary(text)))
            return self.lookup(conn, cursor.lastrowid)

    def review(self, case_id, decision, notes):
        with self.connect() as conn:
            conn.execute("UPDATE cases SET decision=?, notes=?, reviewed=CURRENT_TIMESTAMP WHERE id=?",
                         (decision, notes, case_id))
            return self.lookup(conn, case_id)

    def update_summary(self, case_id, summary, method):
        with self.connect() as conn:
            conn.execute("UPDATE cases SET summary=?, method=? WHERE id=?", (summary, method, case_id))
            return self.lookup(conn, case_id)
