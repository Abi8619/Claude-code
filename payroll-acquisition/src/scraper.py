"""
Indeed.nl vacature scraper via Playwright.

Zoekt op opgegeven zoektermen en retourneert Vacancy-objecten.
Let op: Indeed kan captcha's tonen bij te veel requests; gebruik een VPN of langzamere delays indien nodig.
"""

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from urllib.parse import quote_plus

from playwright.async_api import async_playwright, BrowserContext, Page


INDEED_BASE = "https://nl.indeed.com"

BROWSER_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--ignore-certificate-errors",
    "--ignore-ssl-errors",
]


@dataclass
class Vacancy:
    title: str
    company: str
    location: str
    url: str
    search_term: str
    description: str = ""
    scraped_at: str = field(default_factory=lambda: datetime.now().isoformat())


async def _accept_cookies(page: Page) -> None:
    selectors = [
        'button:has-text("Akkoord")',
        'button:has-text("Accepteren")',
        'button:has-text("Accept all")',
        '#onetrust-accept-btn-handler',
    ]
    for sel in selectors:
        try:
            btn = page.locator(sel).first
            if await btn.is_visible(timeout=2000):
                await btn.click()
                await asyncio.sleep(0.8)
                return
        except Exception:
            continue


async def _extract_cards(page: Page, search_term: str) -> list[Vacancy]:
    vacancies: list[Vacancy] = []

    # Wacht tot job-kaarten geladen zijn
    try:
        await page.wait_for_selector('[data-jk], .job_seen_beacon', timeout=10000)
    except Exception:
        return vacancies

    cards = await page.locator('[data-jk]').all()

    for card in cards:
        try:
            # Titel
            title_el = card.locator('h2.jobTitle span[title], h2.jobTitle a span, .jobTitle')
            title = ""
            if await title_el.count() > 0:
                title = (await title_el.first.inner_text()).strip()

            # Bedrijfsnaam
            company_el = card.locator('[data-testid="company-name"], .companyName')
            company = ""
            if await company_el.count() > 0:
                company = (await company_el.first.inner_text()).strip()

            # Locatie
            location_el = card.locator('[data-testid="text-location"], .companyLocation')
            location = ""
            if await location_el.count() > 0:
                location = (await location_el.first.inner_text()).strip()

            # URL
            link_el = card.locator('h2 a, a[data-jk]')
            job_url = ""
            if await link_el.count() > 0:
                href = await link_el.first.get_attribute("href") or ""
                job_url = href if href.startswith("http") else f"{INDEED_BASE}{href}"

            if title and company:
                vacancies.append(Vacancy(
                    title=title,
                    company=company,
                    location=location,
                    url=job_url,
                    search_term=search_term,
                ))
        except Exception:
            continue

    return vacancies


async def get_vacancy_description(url: str) -> str:
    """Haal de volledige vacaturetekst op."""
    if not url:
        return ""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=BROWSER_ARGS)
            page = await browser.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await asyncio.sleep(1)

            desc_el = page.locator(
                '#jobDescriptionText, .jobsearch-jobDescriptionText, [data-testid="jobsearch-JobComponent-description"]'
            )
            text = ""
            if await desc_el.count() > 0:
                text = (await desc_el.first.inner_text()).strip()

            await browser.close()
            return text[:3000]
    except Exception:
        return ""


async def scrape_indeed(search_term: str, max_results: int = 40) -> list[Vacancy]:
    """
    Scrape Indeed.nl op `search_term`.
    Retourneert maximaal `max_results` Vacancy-objecten.
    """
    vacancies: list[Vacancy] = []
    encoded = quote_plus(search_term)
    start_url = f"{INDEED_BASE}/vacatures?q={encoded}&l=nederland&radius=100"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=BROWSER_ARGS)
        context: BrowserContext = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
            locale="nl-NL",
        )
        page = await context.new_page()

        print(f"  → Openen: {start_url}")
        await page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(2)

        # Controleer of netwerk toegankelijk is
        content = await page.content()
        if "Host not in allowlist" in content or "ERR_" in content[:500]:
            print("  [WAARSCHUWING] Indeed.nl niet bereikbaar vanuit deze omgeving.")
            print("  Gebruik 'python run.py --demo' om testdata te laden.")
            await browser.close()
            return []

        await _accept_cookies(page)

        page_num = 0
        while len(vacancies) < max_results:
            batch = await _extract_cards(page, search_term)
            vacancies.extend(batch)
            print(f"  → Pagina {page_num + 1}: {len(batch)} vacatures gevonden")

            if len(vacancies) >= max_results:
                break

            # Volgende pagina
            next_btn = page.locator(
                '[data-testid="pagination-page-next"], a[aria-label="Volgende"]'
            )
            if await next_btn.count() == 0:
                break
            try:
                await next_btn.first.click()
                await asyncio.sleep(3)
                page_num += 1
            except Exception:
                break

        await browser.close()

    # Dedupliceer op bedrijfsnaam (neem eerste per bedrijf)
    seen: set[str] = set()
    unique: list[Vacancy] = []
    for v in vacancies:
        key = v.company.lower().strip()
        if key not in seen:
            seen.add(key)
            unique.append(v)

    return unique[:max_results]
