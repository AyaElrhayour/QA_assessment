"""Read-only SQLite helpers for checking what the app really stored."""

import sqlite3


def connect_ro(db_path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def case_row(db_path, case_id: str) -> dict | None:
    conn = connect_ro(db_path)
    try:
        row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def event_rows(db_path, case_id: str) -> dict[int, dict]:
    conn = connect_ro(db_path)
    try:
        rows = conn.execute("SELECT * FROM events WHERE case_id = ? ORDER BY record_id", (case_id,)).fetchall()
        return {r["record_id"]: dict(r) for r in rows}
    finally:
        conn.close()


def case_count(db_path) -> int:
    conn = connect_ro(db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    finally:
        conn.close()
