"""
LinkedIn contactpersoon zoeker.

Strategie: zoek via DuckDuckGo naar LinkedIn-profielen die gekoppeld zijn
aan het bedrijf en een HR/salarisadministratie-functie hebben.
Dit werkt zonder LinkedIn-inloggegevens en is minder agressief dan directe scraping.

Let op: LinkedIn's ToS verbiedt geautomatiseerde toegang. Gebruik dit systeem
verantwoordelijk en respecteer rate limits.
"""

import asyncio
import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import quote_plus

from playwright.async_api import async_playwright, Page


HR_TITLES = [
    "HR manager", "HR directeur", "HR business partner",
    "hoofd salarisadministratie", "salarisadministrateur",
    "people manager", "HR officer", "personeelszaken",
    "payroll manager", "HR adviseur",
]


@dataclass
class LinkedInContact:
    name: str
    title: str
    linkedin_url: str
    company: str


def _build_search_query(company: str) -> str:
    hr_terms = ' OR '.join(f'"{t}"' for t in HR_TITLES[:5])
    return f'site:linkedin.com/in/ "{company}" ({hr_terms})'


async def _search_duckduckgo(page: Page, query: str) -> list[str]:
    """Voer DuckDuckGo-zoekopdracht uit, retourneer LinkedIn-URLs."""
    encoded = quote_plus(query)
    url = f"https://duckduckgo.com/?q={encoded}&kl=nl-nl"

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(2)

        # Accepteer cookies indien aanwezig
        try:
            consent = page.locator('button:has-text("Accept"), #onetrust-accept-btn-handler')
            if await consent.count() > 0:
                await consent.first.click()
                await asyncio.sleep(1)
        except Exception:
            pass

        # Haal resultaat-links op
        links = await page.locator('a[href*="linkedin.com/in/"]').all()
        urls: list[str] = []
        for link in links:
            href = await link.get_attribute("href") or ""
            # DuckDuckGo omhulst URLs soms in redirects
            match = re.search(r'linkedin\.com/in/[^&\s"\'?]+', href)
            if match:
                clean = "https://www." + match.group(0)
                if clean not in urls:
                    urls.append(clean)

        return urls[:5]
    except Exception:
        return []


async def _extract_profile_info(page: Page, profile_url: str,
                                company: str) -> Optional[LinkedInContact]:
    """Bezoek een LinkedIn-profiel en extraheer naam + functietitel."""
    try:
        await page.goto(profile_url, wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(2)

        # Naam
        name_el = page.locator('h1.text-heading-xlarge, h1[class*="heading"]')
        name = ""
        if await name_el.count() > 0:
            name = (await name_el.first.inner_text()).strip()

        # Huidige functietitel
        title_el = page.locator(
            '.text-body-medium.break-words, '
            '[data-generated-suggestion-target] .text-body-medium'
        )
        title = ""
        if await title_el.count() > 0:
            title = (await title_el.first.inner_text()).strip()

        if name:
            return LinkedInContact(
                name=name,
                title=title or "HR Professional",
                linkedin_url=profile_url,
                company=company,
            )
    except Exception:
        pass
    return None


async def find_linkedin_contact(company: str,
                                headless: bool = True) -> Optional[LinkedInContact]:
    """
    Zoek de meest relevante HR-contactpersoon voor `company` via DuckDuckGo.
    Retourneert een LinkedInContact of None als niets gevonden wordt.
    """
    query = _build_search_query(company)
    print(f"  → LinkedIn zoekopdracht: {query[:80]}...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--ignore-certificate-errors",
                "--ignore-ssl-errors",
            ],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="nl-NL",
        )
        page = await context.new_page()

        profile_urls = await _search_duckduckgo(page, query)

        if not profile_urls:
            print(f"  → Geen LinkedIn-profielen gevonden voor {company}")
            await browser.close()
            return None

        # Probeer het eerste profiel
        contact = await _extract_profile_info(page, profile_urls[0], company)

        # Als dat mislukt, probeer het tweede
        if not contact and len(profile_urls) > 1:
            await asyncio.sleep(2)
            contact = await _extract_profile_info(page, profile_urls[1], company)

        await browser.close()

    if contact:
        print(f"  → Gevonden: {contact.name} ({contact.title})")
    else:
        # Retourneer een placeholder zodat we toch een lead aanmaken
        contact = LinkedInContact(
            name="",
            title="",
            linkedin_url=f"https://www.linkedin.com/company/{company.lower().replace(' ', '-')}",
            company=company,
        )

    return contact


def build_linkedin_search_url(company: str) -> str:
    """Genereer een LinkedIn People Search URL voor handmatig zoeken."""
    encoded = quote_plus(company)
    return (
        f"https://www.linkedin.com/search/results/people/"
        f"?keywords={encoded}&titleFreeText=HR&origin=GLOBAL_SEARCH_HEADER"
    )
