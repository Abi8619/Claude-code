import asyncio
import random
from urllib.parse import quote_plus

from dotenv import load_dotenv
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.db import get_search_terms, get_setting, insert_lead

load_dotenv()

BASE_URL = "https://nl.indeed.com"
DELAY_MIN = 2.5
DELAY_MAX = 5.0
MAX_RETRIES = 3


def _headless() -> bool:
    import os
    return os.getenv("HEADLESS", "true").lower() == "true"


async def scrape_indeed() -> int:
    search_terms = get_search_terms()
    max_pages = int(get_setting("max_pages") or 5)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=_headless())
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="nl-NL",
            viewport={"width": 1280, "height": 800},
            extra_http_headers={"Accept-Language": "nl-NL,nl;q=0.9,en;q=0.8"},
        )
        page = await context.new_page()

        total_new = 0
        for term in search_terms:
            print(f"\n[Indeed] Zoekterm: '{term}'")
            new = await _scrape_term(page, term, max_pages)
            total_new += new
            print(f"  {new} nieuwe leads toegevoegd")
            await asyncio.sleep(random.uniform(3, 6))

        await browser.close()
        print(f"\n[Indeed] Totaal {total_new} nieuwe leads")
        return total_new


async def _scrape_term(page, search_term: str, max_pages: int) -> int:
    new_leads = 0

    for page_num in range(max_pages):
        offset = page_num * 10
        url = f"{BASE_URL}/vacatures?q={quote_plus(search_term)}&l=Nederland&start={offset}"

        jobs = await _fetch_page_with_retry(page, url, page_num + 1)
        if jobs is None:
            # Blocked or unrecoverable — stop this term
            break
        if not jobs:
            print(f"  Pagina {page_num + 1}: geen resultaten, stoppen")
            break

        for job in jobs:
            added = insert_lead(
                company_name=job["company"],
                job_title=job["title"],
                job_url=job["url"],
                location=job["location"],
            )
            if added:
                new_leads += 1
                print(f"  + {job['company']} — {job['title']} ({job['location']})")

        print(f"  Pagina {page_num + 1}: {len(jobs)} vacatures verwerkt")
        await asyncio.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    return new_leads


async def _fetch_page_with_retry(page, url: str, page_num: int) -> list[dict] | None:
    """
    Returns list of jobs, empty list for 'no results', or None if blocked/failed.
    Retries up to MAX_RETRIES with exponential backoff.
    """
    delay = 2.0
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            await asyncio.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
            await _dismiss_cookie_banner(page)

            if await _is_blocked(page):
                print(f"  Pagina {page_num}: geblokkeerd door Indeed (poging {attempt}/{MAX_RETRIES})")
                if attempt == MAX_RETRIES:
                    return None
                await asyncio.sleep(delay)
                delay *= 2
                continue

            return await _extract_jobs(page)

        except PlaywrightTimeout:
            print(f"  Pagina {page_num}: timeout (poging {attempt}/{MAX_RETRIES})")
        except Exception as e:
            print(f"  Pagina {page_num}: fout — {e} (poging {attempt}/{MAX_RETRIES})")

        if attempt < MAX_RETRIES:
            await asyncio.sleep(delay)
            delay *= 2

    return None


async def _is_blocked(page) -> bool:
    url = page.url.lower()
    title = (await page.title()).lower()
    blocked_signals = [
        "sorry" in url,
        "captcha" in url,
        "captcha" in title,
        "verify you are human" in title,
        "klopt dit?" in title,
        "access denied" in title,
    ]
    return any(blocked_signals)


async def _dismiss_cookie_banner(page):
    selectors = [
        "button#onetrust-accept-btn-handler",
        "button[id*='cookie'][id*='accept']",
        "button:has-text('Accepteer')",
        "button:has-text('Accept all')",
        "button:has-text('Alle cookies')",
    ]
    for sel in selectors:
        try:
            btn = await page.query_selector(sel)
            if btn:
                await btn.click(timeout=2000)
                await asyncio.sleep(0.5)
                return
        except PlaywrightTimeout:
            continue


async def _extract_jobs(page) -> list[dict]:
    jobs = []

    card_selectors = [
        ".job_seen_beacon",
        "[data-testid='job-card']",
        "li.css-5lfssm",
        ".resultContent",
        "div.job_seen_beacon",
    ]

    cards = []
    for sel in card_selectors:
        cards = await page.query_selector_all(sel)
        if cards:
            break

    for card in cards:
        try:
            title = await _first_text(card, [
                "h2.jobTitle span[title]",
                "h2.jobTitle a span",
                "[data-testid='jobTitle'] span",
                "h2 a span[title]",
                "h2 a",
            ])
            company = await _first_text(card, [
                "[data-testid='company-name']",
                "span.companyName",
                "div[class*='companyName']",
                "a[data-testid='company-name']",
            ])
            location = await _first_text(card, [
                "[data-testid='text-location']",
                "div.companyLocation",
                "div[class*='companyLocation']",
            ])

            href = ""
            for link_sel in ["h2.jobTitle a", "[data-testid='jobTitle'] a", "h2 a"]:
                el = await card.query_selector(link_sel)
                if el:
                    href = await el.get_attribute("href") or ""
                    if href:
                        break

            job_url = f"{BASE_URL}{href}" if href.startswith("/") else href

            if title and company:
                jobs.append({
                    "title": title.strip(),
                    "company": company.strip(),
                    "location": location.strip() if location else "",
                    "url": job_url,
                })
        except Exception:
            continue

    return jobs


async def _first_text(element, selectors: list[str]) -> str:
    for sel in selectors:
        try:
            el = await element.query_selector(sel)
            if el:
                title_attr = await el.get_attribute("title")
                if title_attr and title_attr.strip():
                    return title_attr.strip()
                text = await el.inner_text()
                if text.strip():
                    return text.strip()
        except Exception:
            continue
    return ""
