"""
LinkedIn contact finder via Google (+ Bing fallback).

We search publicly indexed LinkedIn profiles instead of scraping LinkedIn
directly, which would require authentication and violates their ToS.
"""

import asyncio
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

DELAY_MIN = 4.0
DELAY_MAX = 8.0
MAX_RETRIES = 2

_HR_TITLES = (
    '"HR manager" OR "HR directeur" OR "hoofd HRM" OR "HR business partner" '
    'OR "payroll manager" OR "salarisadministrateur" OR "HR adviseur" '
    'OR "hoofd personeelszaken" OR "HRM manager"'
)


def _headless() -> bool:
    import os
    return os.getenv("HEADLESS", "true").lower() == "true"


async def find_linkedin_contacts():
    leads = get_leads_without_contact()
    if not leads:
        print("[LinkedIn] Geen leads zonder contactpersoon gevonden.")
        return

    print(f"[LinkedIn] Contacten zoeken voor {len(leads)} leads...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=_headless())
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

            contact = await _find_contact(page, company)

            # NULL = nog niet gezocht; "" = gezocht maar niets gevonden
            update_lead_contact(
                lead_id=lead["id"],
                contact_name=contact["name"] if contact else "",
                contact_title=contact["title"] if contact else "",
                contact_linkedin_url=contact["linkedin_url"] if contact else "",
            )

            if contact:
                print(f"  Gevonden: {contact['name']} ({contact['title']})")
            else:
                print("  Niet gevonden — handmatig invullen via dashboard")

            await asyncio.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

        await browser.close()


async def _find_contact(page, company_name: str) -> dict | None:
    # Probeer eerst exacte Google-zoekopdracht
    contact = await _search_google(page, company_name, exact=True)
    if contact:
        return contact

    # Versoepelde zoekopdracht (geen aanhalingstekens rond bedrijfsnaam)
    contact = await _search_google(page, company_name, exact=False)
    if contact:
        return contact

    # Bing fallback als Google blokkeert
    contact = await _search_bing(page, company_name)
    return contact


async def _search_google(page, company_name: str, exact: bool) -> dict | None:
    if exact:
        query = f'site:linkedin.com/in "{company_name}" ({_HR_TITLES})'
    else:
        query = f'site:linkedin.com/in {company_name} ({_HR_TITLES})'

    url = f"https://www.google.com/search?q={quote(query)}&hl=nl&num=5"

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await asyncio.sleep(random.uniform(2, 4))
        await _accept_consent(page, engine="google")

        if await _is_captcha(page):
            print("  Google CAPTCHA gedetecteerd, overstappen naar Bing")
            return None

        return await _parse_search_results(page, engine="google")

    except Exception as e:
        print(f"  Google-fout: {e}")
        return None


async def _search_bing(page, company_name: str) -> dict | None:
    query = f'site:linkedin.com/in "{company_name}" ({_HR_TITLES})'
    url = f"https://www.bing.com/search?q={quote(query)}&setlang=nl&count=5"

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await asyncio.sleep(random.uniform(2, 4))
        await _accept_consent(page, engine="bing")

        if await _is_captcha(page):
            print("  Bing CAPTCHA gedetecteerd, overslaan")
            return None

        return await _parse_search_results(page, engine="bing")

    except Exception as e:
        print(f"  Bing-fout: {e}")
        return None


async def _is_captcha(page) -> bool:
    url = page.url.lower()
    title = (await page.title()).lower()
    signals = [
        "sorry" in url and "google" in url,
        "captcha" in url,
        "captcha" in title,
        "verify you are human" in title,
        "unusual traffic" in title,
    ]
    return any(signals)


async def _accept_consent(page, engine: str):
    if engine == "google":
        selectors = [
            "button#L2AGLb",
            "button:has-text('Alles accepteren')",
            "button:has-text('Accept all')",
            "form[action*='consent'] button",
        ]
    else:  # bing
        selectors = [
            "button#bnp_btn_accept",
            "button:has-text('Akkoord')",
            "button:has-text('Accept')",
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


async def _parse_search_results(page, engine: str) -> dict | None:
    if engine == "google":
        result_selectors = ["div.g", "div[data-hveid]", "div.tF2Cxc"]
    else:
        result_selectors = ["li.b_algo", "div.b_algo"]

    results = []
    for sel in result_selectors:
        results = await page.query_selector_all(sel)
        if results:
            break

    for result in results[:5]:
        contact = await _parse_single_result(result)
        if contact:
            return contact

    return None


async def _parse_single_result(result) -> dict | None:
    try:
        link_el = await result.query_selector("a")
        if not link_el:
            return None

        href = await link_el.get_attribute("href") or ""
        if "linkedin.com/in/" not in href:
            return None

        linkedin_url = re.sub(r"\?.*$", "", href)

        title_el = await result.query_selector("h3, h2")
        snippet_el = await result.query_selector(
            ".VwiC3b, .s3v9rd, div[data-sncf='1'], .b_caption p, .b_paractl"
        )

        title_text = (await title_el.inner_text()).strip() if title_el else ""
        snippet_text = (await snippet_el.inner_text()).strip() if snippet_el else ""

        name, job_title = _extract_name_and_title(title_text, snippet_text)
        if not name:
            return None

        return {"name": name, "title": job_title or "HR Professional", "linkedin_url": linkedin_url}

    except Exception:
        return None


def _extract_name_and_title(title_text: str, snippet_text: str) -> tuple[str, str]:
    """
    LinkedIn Google/Bing resultaten:
    'Voornaam Achternaam - Functietitel - Bedrijf | LinkedIn'
    """
    name = ""
    job_title = ""

    clean = re.sub(r"\s*\|\s*LinkedIn\s*$", "", title_text, flags=re.IGNORECASE).strip()

    if " - " in clean:
        parts = [p.strip() for p in clean.split(" - ")]
        name = parts[0]
        job_title = parts[1] if len(parts) > 1 else ""
    elif " | " in clean:
        name = clean.split(" | ")[0].strip()

    name = re.sub(r"\s+", " ", name).strip()

    # Fallback: eerste regel van snippet als die kort genoeg is
    if not name and snippet_text:
        first_line = snippet_text.split("\n")[0].strip()
        if 2 <= len(first_line.split()) <= 4:
            name = first_line

    return name, job_title
