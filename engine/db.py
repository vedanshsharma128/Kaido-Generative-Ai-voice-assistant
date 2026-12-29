"""SQLite access. Every call opens its own connection, so it is safe from any thread."""
import sqlite3
from contextlib import closing

from engine.config import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sys_command(id integer primary key, name VARCHAR(100), path VARCHAR(1000));
CREATE TABLE IF NOT EXISTS web_command(id integer primary key, name VARCHAR(100), url VARCHAR(1000));
CREATE TABLE IF NOT EXISTS contact(id integer primary key, name VARCHAR(200), mobile_no VARCHAR(255), email VARCHAR(255) NULL);
"""


def _connect(path):
    return closing(sqlite3.connect(path or DB_PATH, timeout=5))


def init_db(path=None):
    with _connect(path) as con:
        con.executescript(_SCHEMA)


def _first(sql, params, path=None):
    with _connect(path) as con:
        row = con.execute(sql, params).fetchone()
    return row[0] if row else None


def find_app(name, path=None):
    return _first("SELECT path FROM sys_command WHERE LOWER(name) = ?", (name.lower(),), path)


def find_url(name, path=None):
    return _first("SELECT url FROM web_command WHERE LOWER(name) = ?", (name.lower(),), path)


def find_contact_number(name, path=None):
    """Best match for a contact: exact name, then prefix, then substring."""
    name = name.strip().lower()
    if not name:
        return None
    escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    with _connect(path) as con:
        # Older databases also have a `contacts` table; search both.
        existing = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for table in ("contact", "contacts"):
            if table not in existing:
                continue
            row = con.execute(
                f"""SELECT mobile_no FROM {table}
                    WHERE LOWER(name) LIKE ? ESCAPE '\\' AND TRIM(IFNULL(mobile_no, '')) != ''
                    ORDER BY LOWER(name) = ? DESC, LOWER(name) LIKE ? ESCAPE '\\' DESC, LENGTH(name)
                    LIMIT 1""",
                (f"%{escaped}%", name, f"{escaped}%"),
            ).fetchone()
            if row:
                return str(row[0])
    return None
