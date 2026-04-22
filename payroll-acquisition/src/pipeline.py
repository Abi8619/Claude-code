"""
Pipeline-orchestrator: scraping → LinkedIn → DM-generatie → opslaan in DB.
"""

import asyncio
import os
from typing import Optional

from dotenv import load_dotenv

from . import database as db
from .scraper import scrape_indeed, get_vacancy_description
from .linkedin import find_linkedin_contact
from .dm_generator import generate_dm

load_dotenv()

SEARCH_TERMS = ["salarisadministrateur", "HR medewerker"]
DEFAULT_MAX_PER_TERM = 30
DELAY_BETWEEN_COMPANIES = 4   # seconden
DELAY_BETWEEN_TERMS = 8       # seconden


async def process_vacancy(vacancy) -> Optional[int]:
    """Verwerk één vacature: sla op, zoek contact, genereer DM."""
    company = vacancy.company.strip()

    if db.company_exists(company):
        print(f"  [SKIP] {company} staat al in de database")
        return None

    print(f"\n[→] Verwerken: {company} – {vacancy.title}")

    # 1. Sla bedrijf & vacature op
    company_id = db.save_company(company)

    # Haal beschrijving op (optioneel, verhoogt scrape-tijd)
    description = ""
    if vacancy.url:
        try:
            description = await get_vacancy_description(vacancy.url)
        except Exception:
            pass

    vacancy_id = db.save_vacancy(
        company_id=company_id,
        title=vacancy.title,
        url=vacancy.url,
        location=vacancy.location,
        description=description,
        search_term=vacancy.search_term,
    )

    # 2. Zoek LinkedIn-contactpersoon
    await asyncio.sleep(2)
    contact = await find_linkedin_contact(company)
    contact_id: Optional[int] = None

    if contact:
        contact_id = db.save_contact(
            company_id=company_id,
            name=contact.name,
            title=contact.title,
            linkedin_url=contact.linkedin_url,
        )

    # 3. Genereer DM-bericht
    print(f"  → DM genereren voor {company}...")
    dm_message = generate_dm(
        company=company,
        vacancy_title=vacancy.title,
        location=vacancy.location,
        contact_name=contact.name if contact else "",
        contact_title=contact.title if contact else "",
    )

    # 4. Sla lead op
    lead_id = db.save_lead(
        company_id=company_id,
        vacancy_id=vacancy_id,
        contact_id=contact_id,
        dm_message=dm_message,
    )

    print(f"  [OK] Lead {lead_id} opgeslagen voor {company}")
    return lead_id


async def run_pipeline(
    search_terms: list[str] = SEARCH_TERMS,
    max_per_term: int = DEFAULT_MAX_PER_TERM,
    fetch_descriptions: bool = False,
) -> dict:
    """
    Voer de volledige acquisitie-pipeline uit.
    Retourneert statistieken over het aantal verwerkte leads.
    """
    db.init_db()
    print("Database geïnitialiseerd.\n")

    stats = {"scrapped": 0, "new_leads": 0, "skipped": 0, "errors": 0}

    for term in search_terms:
        print(f"\n{'='*60}")
        print(f"Zoeken op Indeed: '{term}'")
        print(f"{'='*60}")

        try:
            vacancies = await scrape_indeed(term, max_results=max_per_term)
        except Exception as e:
            print(f"[FOUT] Scraping mislukt voor '{term}': {e}")
            stats["errors"] += 1
            continue

        stats["scrapped"] += len(vacancies)
        print(f"Gevonden: {len(vacancies)} vacatures")

        for vacancy in vacancies:
            try:
                lead_id = await process_vacancy(vacancy)
                if lead_id:
                    stats["new_leads"] += 1
                else:
                    stats["skipped"] += 1
                await asyncio.sleep(DELAY_BETWEEN_COMPANIES)
            except Exception as e:
                print(f"  [FOUT] {vacancy.company}: {e}")
                stats["errors"] += 1

        if term != search_terms[-1]:
            print(f"\nPauze {DELAY_BETWEEN_TERMS}s voor volgende zoekterm...")
            await asyncio.sleep(DELAY_BETWEEN_TERMS)

    print(f"\n{'='*60}")
    print("Pipeline klaar!")
    print(f"  Gevonden vacatures : {stats['scrapped']}")
    print(f"  Nieuwe leads       : {stats['new_leads']}")
    print(f"  Overgeslagen       : {stats['skipped']}")
    print(f"  Fouten             : {stats['errors']}")
    print(f"{'='*60}\n")

    return stats
