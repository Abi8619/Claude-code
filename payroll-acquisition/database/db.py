import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).parent.parent / "data" / "leads.db"


def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                job_title TEXT NOT NULL,
                job_url TEXT,
                location TEXT,
                contact_name TEXT,
                contact_title TEXT,
                contact_linkedin_url TEXT,
                dm_message TEXT,
                status TEXT DEFAULT 'new',
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(company_name, job_title)
            );
        """)


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_lead(company_name: str, job_title: str, job_url: str, location: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO leads (company_name, job_title, job_url, location) VALUES (?, ?, ?, ?)",
            (company_name, job_title, job_url, location),
        )
        return cur.rowcount > 0


def update_lead_contact(lead_id: int, contact_name: str, contact_title: str, contact_linkedin_url: str):
    with get_connection() as conn:
        conn.execute(
            """UPDATE leads
               SET contact_name = ?, contact_title = ?, contact_linkedin_url = ?,
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (contact_name, contact_title, contact_linkedin_url, lead_id),
        )


def update_lead_dm(lead_id: int, dm_message: str):
    with get_connection() as conn:
        conn.execute(
            "UPDATE leads SET dm_message = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (dm_message, lead_id),
        )


def update_lead_status(lead_id: int, status: str):
    with get_connection() as conn:
        conn.execute(
            "UPDATE leads SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, lead_id),
        )


def get_all_leads(status_filter: str | None = None) -> list:
    with get_connection() as conn:
        if status_filter:
            return conn.execute(
                "SELECT * FROM leads WHERE status = ? ORDER BY scraped_at DESC",
                (status_filter,),
            ).fetchall()
        return conn.execute("SELECT * FROM leads ORDER BY scraped_at DESC").fetchall()


def get_lead_by_id(lead_id: int):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()


def get_leads_without_contact() -> list:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM leads WHERE contact_name IS NULL AND status = 'new' ORDER BY scraped_at DESC"
        ).fetchall()


def get_leads_without_dm() -> list:
    with get_connection() as conn:
        return conn.execute(
            """SELECT * FROM leads
               WHERE dm_message IS NULL AND status = 'new'
               ORDER BY scraped_at DESC"""
        ).fetchall()


def get_stats() -> dict:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        new = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'new'").fetchone()[0]
        contacted = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'contacted'").fetchone()[0]
        skipped = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'skipped'").fetchone()[0]
        with_dm = conn.execute("SELECT COUNT(*) FROM leads WHERE dm_message IS NOT NULL").fetchone()[0]
        with_contact = conn.execute("SELECT COUNT(*) FROM leads WHERE contact_name IS NOT NULL").fetchone()[0]
        return {
            "total": total,
            "new": new,
            "contacted": contacted,
            "skipped": skipped,
            "with_dm": with_dm,
            "with_contact": with_contact,
        }
