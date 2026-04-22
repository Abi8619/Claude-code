import os

import anthropic
from dotenv import load_dotenv

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.db import get_leads_without_dm, get_lead_by_id, get_setting, update_lead_dm

load_dotenv()

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY niet ingesteld in .env")
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def _bureau_context() -> dict:
    return {
        "name": get_setting("bureau_name") or os.getenv("PAYROLL_BUREAU_NAME", "ons payrollbureau"),
        "description": get_setting("bureau_description") or os.getenv(
            "PAYROLL_BUREAU_DESCRIPTION",
            "een gespecialiseerd payrollbureau dat bedrijven ontzorgt op het gebied van salarisadministratie",
        ),
        "sender": get_setting("sender_name") or os.getenv("SENDER_NAME", ""),
    }


def generate_dms():
    leads = get_leads_without_dm()
    if not leads:
        print("[DM-generator] Geen leads zonder bericht gevonden.")
        return

    print(f"[DM-generator] Berichten genereren voor {len(leads)} leads...")

    for lead in leads:
        lead_dict = dict(lead)
        print(f"\n[DM-generator] {lead_dict['company_name']}")
        try:
            dm = generate_dm_for_lead(lead_dict)
            update_lead_dm(lead_dict["id"], dm)
            print(f"  Bericht gegenereerd ({len(dm)} tekens)")
        except Exception as e:
            print(f"  Fout: {e}")


def regenerate_dm(lead_id: int) -> str:
    """Fetches the lead from DB, generates a fresh DM, saves and returns it."""
    lead = get_lead_by_id(lead_id)
    if not lead:
        raise ValueError(f"Lead {lead_id} niet gevonden")
    dm = generate_dm_for_lead(dict(lead))
    update_lead_dm(lead_id, dm)
    return dm


def generate_dm_for_lead(lead: dict) -> str:
    bureau = _bureau_context()
    prompt = _build_prompt(lead, bureau)

    response = _get_client().messages.create(
        model="claude-sonnet-4-5",
        max_tokens=600,
        system=(
            "Je bent een ervaren acquisitiespecialist voor een Nederlands payrollbureau. "
            "Je schrijft beknopte, vriendelijke en professionele LinkedIn DM-berichten in het Nederlands. "
            "Je berichten zijn persoonlijk, niet opdringerig en altijd gericht op waarde toevoegen."
        ),
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


def _build_prompt(lead: dict, bureau: dict) -> str:
    contact_name = (lead.get("contact_name") or "").strip()
    first_name = contact_name.split()[0] if contact_name else "HR-collega"
    contact_title = (lead.get("contact_title") or "HR Professional").strip()

    return f"""Schrijf een LinkedIn DM-bericht voor de volgende lead.

**Lead-informatie:**
- Bedrijf: {lead["company_name"]}
- Openstaande vacature: {lead["job_title"]}
- Locatie: {lead.get("location") or "Nederland"}
- Contactpersoon: {contact_name or "onbekend"}
- Functie contactpersoon: {contact_title}

**Afzender:**
- Naam: {bureau["sender"] or "de afzender"}
- Bedrijf: {bureau["name"]}
- Diensten: {bureau["description"]}

**Eisen aan het bericht:**
1. Begroeting met voornaam: {first_name}
2. Refereer subtiel aan de vacature voor "{lead["job_title"]}" — toont dat je je huiswerk hebt gedaan
3. Introduceer {bureau["name"]} als partner die HR-lasten verlicht, niet als leverancier
4. Noem één concreet voordeel: tijdsbesparing, altijd compliant, of schaalbare salarisverwerking
5. Sluit af met een lichte call-to-action: vraag of ze openstaan voor een kort gesprek
6. Informeel-professioneel Nederlands (je/jij)
7. Maximaal 180 woorden
8. Geen buzzwords, geen harde verkoop, geen opsommingslijsten

Schrijf uitsluitend het DM-bericht. Geen uitleg, geen opschrift."""
