"""
LinkedIn contact finder via Google search.

We use Google to search for LinkedIn profiles instead of scraping LinkedIn
directly. Direct LinkedIn scraping requires authentication and violates their
Terms of Service. This approach finds publicly indexed profiles without logging
in to LinkedIn.
"""

import asyncio
import os
import random
import re
from urllib.parse import quote

from dotenv import load_dotenv
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.db import get_leads_without_contact, update_lead_contact

load_dotenv()

HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
DELAY_MIN = 4.0
DELAY_MAX = 8.0


async def find_linkedin_contacts():
    leads = get_leads_without_contact()
    if not leads:
        print("[LinkedIn] Geen leads zonder contactpersoon gevonden.")
        return

    print(f"[LinkedIn] Contacten zoeken voor {len(leads)} leads...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="nl-NL",
        )
        page = await context.new_page()

        for lead in leads:
            company = lead["company_name"]
            print(f"\n[LinkedIn] Zoeken: {company}")

            contact = await _find_contact_via_google(page, company)

            if contact:
                update_lead_contact(
                    lead_id=lead["id"],
                    contact_name=contact["name"],
                    contact_title=contact["title"],
                    contact_linkedin_url=contact["linkedin_url"],
                )
                print(f"  Gevonden: {contact['name']} ({contact['title']})")
            else:
                # Sla een lege placeholder op zodat de kolom niet leeg blijft
                # en de gebruiker handmatig kan aanvullen via het dashboard
                update_lead_contact(
                    lead_id=lead["id"],
                    contact_name="",
                    contact_title="",
                    contact_linkedin_url="",
                )
                print("  Geen contactpersoon gevonden — handmatig invullen via dashboard")

            await asyncio.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

        await browser.close()


async def _find_contact_via_google(page, company_name: str) -> dict | None:
    query = (
        f'site:linkedin.com/in "{company_name}" '
        '("HR manager" OR "HR directeur" OR "hoofd HRM" OR "HR business partner" '
        'OR "payroll manager" OR "salarisadministrateur" OR "HR adviseur" '
        'OR "hoofd personeelszaken")'
    )
    url = f"https://www.google.com/search?q={quote(query)}&hl=nl&num=5"

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await asyncio.sleep(random.uniform(2, 4))
        await _accept_google_consent(page)

        results = await page.query_selector_all("div.g")
        if not results:
            results = await page.query_selector_all("div[data-hveid]")

        for result in results[:5]:
            contact = await _parse_google_result(result)
            if contact:
                return contact

        return None

    except Exception as e:
        print(f"  Google-fout: {e}")
        return None


async def _accept_google_consent(page):
    selectors = [
        "button#L2AGLb",
        "button:has-text('Alles accepteren')",
        "button:has-text('Accept all')",
        "form[action*='consent'] button",
    ]
    for sel in selectors:
        try:
            btn = await page.query_selector(sel)
            if btn:
                await btn.click(timeout=3000)
                await asyncio.sleep(1)
                return
        except PlaywrightTimeout:
            continue


async def _parse_google_result(result) -> dict | None:
    try:
        link_el = await result.query_selector("a")
        if not link_el:
            return None

        href = await link_el.get_attribute("href") or ""
        if "linkedin.com/in/" not in href:
            return None

        # Strip query params from LinkedIn URL
        linkedin_url = re.sub(r"\?.*$", "", href)

        title_el = await result.query_selector("h3")
        snippet_el = await result.query_selector(".VwiC3b, .s3v9rd, div[data-sncf='1']")

        title_text = (await title_el.inner_text()) if title_el else ""
        snippet_text = (await snippet_el.inner_text()) if snippet_el else ""

        name, job_title = _extract_name_and_title(title_text, snippet_text)
        if not name:
            return None

        return {"name": name, "title": job_title or "HR Professional", "linkedin_url": linkedin_url}

    except Exception:
        return None


def _extract_name_and_title(title_text: str, snippet_text: str) -> tuple[str, str]:
    """
    LinkedIn Google-resultaten hebben typisch dit formaat:
    'Voornaam Achternaam - Functietitel - Bedrijfsnaam | LinkedIn'
    """
    name = ""
    job_title = ""

    clean = title_text.replace(" | LinkedIn", "").strip()

    if " - " in clean:
        parts = [p.strip() for p in clean.split(" - ")]
        name = parts[0]
        job_title = parts[1] if len(parts) > 1 else ""
    elif " | " in clean:
        name = clean.split(" | ")[0].strip()

    name = re.sub(r"\s+", " ", name).strip()

    # Fallback: probeer naam uit snippet te halen
    if not name and snippet_text:
        first_line = snippet_text.split("\n")[0]
        if len(first_line.split()) <= 4:
            name = first_line.strip()

    return name, job_title
