import csv
import io
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "leads.db"

_DEFAULT_SETTINGS = {
    "search_terms": json.dumps(["salarisadministrateur", "HR medewerker"]),
    "bureau_name": "PayrollPro Nederland",
    "bureau_description": (
        "een gespecialiseerd payrollbureau dat bedrijven volledig ontzorgt op het gebied van "
        "salarisadministratie, loonadministratie, cao-verwerking en HR-services"
    ),
    "sender_name": "",
    "max_pages": "5",
    "schedule_enabled": "false",
    "schedule_day": "monday",
    "schedule_time": "08:00",
}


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

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # Insert defaults only if missing
        for key, value in _DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )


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


# ── Settings ──────────────────────────────────────────────────────────────────

def get_setting(key: str) -> str:
    with get_connection() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else _DEFAULT_SETTINGS.get(key, "")


def set_setting(key: str, value: str):
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (key, value),
        )


def get_search_terms() -> list[str]:
    raw = get_setting("search_terms")
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return ["salarisadministrateur", "HR medewerker"]


def save_search_terms(terms: list[str]):
    set_setting("search_terms", json.dumps(terms))


# ── Leads CRUD ────────────────────────────────────────────────────────────────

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


def delete_lead(lead_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))


# ── Queries ───────────────────────────────────────────────────────────────────

def get_all_leads(status_filter: str | None = None, search: str = "") -> list:
    with get_connection() as conn:
        base = "SELECT * FROM leads"
        conditions = []
        params: list = []

        if status_filter:
            conditions.append("status = ?")
            params.append(status_filter)
        if search:
            conditions.append("(company_name LIKE ? OR job_title LIKE ? OR contact_name LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])

        if conditions:
            base += " WHERE " + " AND ".join(conditions)
        base += " ORDER BY scraped_at DESC"
        return conn.execute(base, params).fetchall()


def get_lead_by_id(lead_id: int):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()


def get_leads_without_contact() -> list:
    """Returns leads not yet processed by the LinkedIn scraper (NULL = never tried)."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM leads WHERE contact_name IS NULL AND status = 'new' ORDER BY scraped_at DESC"
        ).fetchall()


def get_leads_without_dm() -> list:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM leads WHERE dm_message IS NULL AND status = 'new' ORDER BY scraped_at DESC"
        ).fetchall()


def get_stats() -> dict:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        new = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'new'").fetchone()[0]
        contacted = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'contacted'").fetchone()[0]
        skipped = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'skipped'").fetchone()[0]
        with_dm = conn.execute("SELECT COUNT(*) FROM leads WHERE dm_message IS NOT NULL").fetchone()[0]
        with_contact = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE contact_name IS NOT NULL AND contact_name != ''"
        ).fetchone()[0]
        return {
            "total": total,
            "new": new,
            "contacted": contacted,
            "skipped": skipped,
            "with_dm": with_dm,
            "with_contact": with_contact,
        }


# ── Export ────────────────────────────────────────────────────────────────────

def export_leads_csv() -> str:
    """Returns all leads as a UTF-8 CSV string."""
    leads = get_all_leads()
    if not leads:
        return ""

    buf = io.StringIO()
    fieldnames = [
        "id", "company_name", "job_title", "location", "job_url",
        "contact_name", "contact_title", "contact_linkedin_url",
        "dm_message", "status", "scraped_at", "updated_at",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for lead in leads:
        writer.writerow(dict(lead))

    return buf.getvalue()
