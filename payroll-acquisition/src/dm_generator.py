"""
Gepersonaliseerde LinkedIn DM-generator via Claude API (claude-sonnet-4-5).
Gebruikt prompt caching voor het system-prompt om API-kosten te verlagen.
"""

import os
from typing import Optional

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 400

SYSTEM_PROMPT = """Je bent een acquisitie-expert voor een Nederlands payroll bureau.
Je schrijft korte, professionele LinkedIn DM-berichten in het Nederlands.

Stijlregels:
- Professioneel maar persoonlijk (gebruik voornaam van contactpersoon indien beschikbaar)
- Vermijd generieke openingszinnen zoals "Ik zag uw profiel"
- Refereer specifiek aan de vacature die je hebt gevonden
- Max 120 woorden
- Eindig altijd met een concrete vraag of call-to-action
- Geen emoji's
- Geen alinea met "Ik hoop dat dit bericht u goed treft"

Schrijf uitsluitend het DM-bericht, geen extra toelichting."""


def _build_user_prompt(
    company: str,
    vacancy_title: str,
    location: str,
    contact_name: str,
    contact_title: str,
    bureau_naam: str,
    bureau_beschrijving: str,
) -> str:
    aanspreking = contact_name.split()[0] if contact_name else "u"
    contact_info = f"{contact_name} ({contact_title})" if contact_name else "de HR-afdeling"

    return f"""Schrijf een LinkedIn DM-bericht voor de volgende situatie:

Payroll bureau: {bureau_naam}
Omschrijving bureau: {bureau_beschrijving}

Doelbedrijf: {company} ({location})
Gevonden vacature: {vacancy_title}
Contactpersoon: {contact_info}
Aanspreking: {aanspreking}

Het bericht moet:
1. Openen met een persoonlijke begroeting aan {aanspreking}
2. Vermelden dat we de vacature "{vacancy_title}" bij {company} hebben gezien
3. Uitleggen hoe {bureau_naam} kan helpen (outsourcing salarisadministratie / payroll / HR-ontzorging)
4. Eindigen met een vraag voor een kort kennismakingsgesprek (15 min)

Schrijf nu het DM-bericht:"""


def generate_dm(
    company: str,
    vacancy_title: str,
    location: str = "",
    contact_name: str = "",
    contact_title: str = "",
) -> str:
    """
    Genereer een gepersonaliseerd LinkedIn DM-bericht.
    Retourneert de gegenereerde tekst of een fallback bij API-fouten.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY niet gevonden in .env")

    bureau_naam = os.getenv("BUREAU_NAAM", "ons payroll bureau")
    bureau_beschrijving = os.getenv(
        "BUREAU_BESCHRIJVING",
        "een gespecialiseerd payroll bureau dat bedrijven ontzorgt op het gebied van "
        "salarisadministratie en HR-compliance",
    )

    client = anthropic.Anthropic(api_key=api_key)

    user_prompt = _build_user_prompt(
        company=company,
        vacancy_title=vacancy_title,
        location=location,
        contact_name=contact_name,
        contact_title=contact_title,
        bureau_naam=bureau_naam,
        bureau_beschrijving=bureau_beschrijving,
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                # Prompt caching: system-prompt wordt gecached na eerste aanroep
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_prompt}],
    )

    return response.content[0].text.strip()


def generate_dm_batch(leads: list[dict]) -> list[str]:
    """Genereer DM-berichten voor een lijst leads. Retourneert berichten in dezelfde volgorde."""
    messages: list[str] = []
    for lead in leads:
        try:
            msg = generate_dm(
                company=lead.get("company", ""),
                vacancy_title=lead.get("vacancy_title", ""),
                location=lead.get("location", ""),
                contact_name=lead.get("contact_name", ""),
                contact_title=lead.get("contact_title", ""),
            )
            messages.append(msg)
        except Exception as e:
            messages.append(f"[Fout bij genereren: {e}]")
    return messages
