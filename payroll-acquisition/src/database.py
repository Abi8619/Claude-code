import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent.parent / "data" / "acquisition.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    website     TEXT,
    created_at  TEXT    DEFAULT CURRENT_TIMESTAMP,
    status      TEXT    DEFAULT 'new'
);

CREATE TABLE IF NOT EXISTS vacancies (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id  INTEGER NOT NULL REFERENCES companies(id),
    title       TEXT    NOT NULL,
    url         TEXT    UNIQUE,
    location    TEXT,
    description TEXT,
    search_term TEXT,
    scraped_at  TEXT    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS contacts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id   INTEGER NOT NULL REFERENCES companies(id),
    name         TEXT,
    title        TEXT,
    linkedin_url TEXT,
    found_at     TEXT    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS leads (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id  INTEGER NOT NULL REFERENCES companies(id),
    vacancy_id  INTEGER REFERENCES vacancies(id),
    contact_id  INTEGER REFERENCES contacts(id),
    dm_message  TEXT,
    status      TEXT    DEFAULT 'pending',
    created_at  TEXT    DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT    DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def get_conn():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def company_exists(name: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM companies WHERE name = ?", (name,)
        ).fetchone()
        return row is not None


def save_company(name: str, website: str = "") -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO companies (name, website) VALUES (?, ?)",
            (name, website),
        )
        if cur.lastrowid:
            return cur.lastrowid
        return conn.execute(
            "SELECT id FROM companies WHERE name = ?", (name,)
        ).fetchone()["id"]


def save_vacancy(company_id: int, title: str, url: str, location: str,
                 description: str, search_term: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT OR IGNORE INTO vacancies
               (company_id, title, url, location, description, search_term)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (company_id, title, url, location, description, search_term),
        )
        if cur.lastrowid:
            return cur.lastrowid
        return conn.execute(
            "SELECT id FROM vacancies WHERE url = ?", (url,)
        ).fetchone()["id"]


def save_contact(company_id: int, name: str, title: str, linkedin_url: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO contacts (company_id, name, title, linkedin_url)
               VALUES (?, ?, ?, ?)""",
            (company_id, name, title, linkedin_url),
        )
        return cur.lastrowid


def save_lead(company_id: int, vacancy_id: int,
              contact_id: Optional[int], dm_message: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO leads (company_id, vacancy_id, contact_id, dm_message)
               VALUES (?, ?, ?, ?)""",
            (company_id, vacancy_id, contact_id, dm_message),
        )
        return cur.lastrowid


def get_all_leads(status_filter: str = "all") -> list[dict]:
    query = """
        SELECT
            l.id,
            l.status,
            l.dm_message,
            l.created_at,
            c.name  AS company_name,
            v.title AS vacancy_title,
            v.url   AS vacancy_url,
            v.location,
            v.search_term,
            ct.name         AS contact_name,
            ct.title        AS contact_title,
            ct.linkedin_url AS contact_linkedin
        FROM leads l
        JOIN companies c ON c.id = l.company_id
        LEFT JOIN vacancies v  ON v.id  = l.vacancy_id
        LEFT JOIN contacts  ct ON ct.id = l.contact_id
    """
    params: tuple = ()
    if status_filter != "all":
        query += " WHERE l.status = ?"
        params = (status_filter,)
    query += " ORDER BY l.created_at DESC"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def update_lead_message(lead_id: int, message: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE leads SET dm_message = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (message, lead_id),
        )


def update_lead_status(lead_id: int, status: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE leads SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, lead_id),
        )


def get_stats() -> dict:
    with get_conn() as conn:
        total     = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        pending   = conn.execute("SELECT COUNT(*) FROM leads WHERE status='pending'").fetchone()[0]
        skipped   = conn.execute("SELECT COUNT(*) FROM leads WHERE status='skipped'").fetchone()[0]
        sent      = conn.execute("SELECT COUNT(*) FROM leads WHERE status='sent'").fetchone()[0]
        companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        return {"total": total, "pending": pending,
                "skipped": skipped, "sent": sent, "companies": companies}
