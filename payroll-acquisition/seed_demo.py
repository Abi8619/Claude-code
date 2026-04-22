#!/usr/bin/env python3
"""
Demo-seeder: laadt realistische testdata in de database.
Handig om het dashboard te testen zonder netwerktoegang of API-sleutel.

Gebruik: python seed_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src import database as db

DEMO_LEADS = [
    {
        "company": "Vanderlande Industries",
        "website": "https://vanderlande.com",
        "vacancy_title": "Salarisadministrateur",
        "vacancy_url": "https://nl.indeed.com/vacatures?q=salarisadministrateur",
        "location": "Veghel",
        "search_term": "salarisadministrateur",
        "contact_name": "Marieke van den Berg",
        "contact_title": "HR Manager",
        "contact_linkedin": "https://www.linkedin.com/in/marieke-van-den-berg",
        "dm_message": (
            "Hallo Marieke,\n\n"
            "Ik zag dat Vanderlande Industries op zoek is naar een Salarisadministrateur. "
            "Bij groeiende organisaties zoals jullie merken we dat de salarisadministratie "
            "steeds meer tijd en aandacht vraagt.\n\n"
            "Wij helpen bedrijven in de maakindustrie de volledige payroll uit handen te nemen — "
            "van loonstroken tot cao-compliance — zodat jullie HR-team zich kan focussen "
            "op strategische vraagstukken.\n\n"
            "Zou je openstaan voor een kort gesprek van 15 minuten om te bekijken "
            "of dit aansluit bij jullie situatie?"
        ),
    },
    {
        "company": "Wehkamp",
        "website": "https://wehkamp.nl",
        "vacancy_title": "HR Medewerker Salarisadministratie",
        "vacancy_url": "https://nl.indeed.com/vacatures?q=HR+medewerker",
        "location": "Zwolle",
        "search_term": "HR medewerker",
        "contact_name": "Thomas Bakker",
        "contact_title": "HR Business Partner",
        "contact_linkedin": "https://www.linkedin.com/in/thomas-bakker-hr",
        "dm_message": (
            "Hallo Thomas,\n\n"
            "Ik zag jullie vacature voor een HR Medewerker Salarisadministratie bij Wehkamp. "
            "Het vinden van goede salarisadministrateurs is momenteel een uitdaging op de arbeidsmarkt.\n\n"
            "Wij bieden een alternatief: volledige outsourcing van de salarisadministratie "
            "tegen vaste kosten per medewerker, inclusief alle wet- en regelgeving. "
            "Hierdoor hoef je niet meer afhankelijk te zijn van schaarse specialisten.\n\n"
            "Heb je 15 minuten voor een kennismakingsgesprek?"
        ),
    },
    {
        "company": "Coolblue",
        "website": "https://coolblue.nl",
        "vacancy_title": "Payroll Specialist",
        "vacancy_url": "https://nl.indeed.com/vacatures?q=payroll+specialist",
        "location": "Rotterdam",
        "search_term": "salarisadministrateur",
        "contact_name": "Lisa Smit",
        "contact_title": "Head of People & Culture",
        "contact_linkedin": "https://www.linkedin.com/in/lisa-smit-coolblue",
        "dm_message": (
            "Hallo Lisa,\n\n"
            "Ik zag dat Coolblue een Payroll Specialist zoekt. "
            "Met jullie snelle groei begrijp ik dat een robuuste payroll-infrastructuur "
            "cruciaal is.\n\n"
            "Ons payroll bureau ontzorgt bedrijven als Coolblue volledig: "
            "salarisverwerking, loonaangiften, jaaropgaven en compliance — "
            "schaalbaar mee met jullie groei, zonder eigen specialisten in dienst.\n\n"
            "Zou je openstaan voor een kort kennismakingsgesprek van 15 minuten?"
        ),
    },
    {
        "company": "Jumbo Supermarkten",
        "website": "https://jumbo.com",
        "vacancy_title": "Medewerker Personeelszaken",
        "vacancy_url": "https://nl.indeed.com/vacatures?q=HR+medewerker",
        "location": "Veghel",
        "search_term": "HR medewerker",
        "contact_name": "",
        "contact_title": "",
        "contact_linkedin": "https://www.linkedin.com/company/jumbo-supermarkten/people",
        "dm_message": (
            "Hallo,\n\n"
            "Ik zag jullie vacature voor een Medewerker Personeelszaken bij Jumbo. "
            "Bij organisaties met veel medewerkers in wisselende diensten is de "
            "salarisadministratie vaak complex.\n\n"
            "Wij specialiseren ons in payroll voor retailbedrijven en kennen de "
            "specifieke uitdagingen van cao Levensmiddelenbedrijf, variabele roosters "
            "en seizoenspieken.\n\n"
            "Heeft u 15 minuten voor een vrijblijvend gesprek?"
        ),
    },
    {
        "company": "ASML",
        "website": "https://asml.com",
        "vacancy_title": "Salarisadministrateur International",
        "vacancy_url": "https://nl.indeed.com/vacatures?q=salarisadministrateur",
        "location": "Veldhoven",
        "search_term": "salarisadministrateur",
        "contact_name": "Petra Janssen",
        "contact_title": "HR Director Netherlands",
        "contact_linkedin": "https://www.linkedin.com/in/petra-janssen-asml",
        "dm_message": (
            "Hallo Petra,\n\n"
            "Ik zag jullie vacature voor een Salarisadministrateur International bij ASML. "
            "Internationale payroll, expatregelingen en multi-land salarisverwerking "
            "zijn precies de gebieden waar wij in gespecialiseerd zijn.\n\n"
            "Wij beheren momenteel de payroll voor meerdere technologiebedrijven "
            "met een internationale personeelsbezetting en kennen de complexiteit "
            "van shadow payroll en hypotheekregelingen voor expats.\n\n"
            "Zou je openstaan voor een korte kennismaking van 15 minuten?"
        ),
    },
]


def seed():
    db.init_db()

    inserted = 0
    skipped = 0

    for lead_data in DEMO_LEADS:
        company = lead_data["company"]

        if db.company_exists(company):
            print(f"  [SKIP] {company} staat al in de database")
            skipped += 1
            continue

        cid = db.save_company(company, lead_data.get("website", ""))
        vid = db.save_vacancy(
            company_id=cid,
            title=lead_data["vacancy_title"],
            url=lead_data["vacancy_url"],
            location=lead_data["location"],
            description="",
            search_term=lead_data["search_term"],
        )

        contact_id = None
        if lead_data["contact_name"] or lead_data["contact_linkedin"]:
            contact_id = db.save_contact(
                company_id=cid,
                name=lead_data["contact_name"],
                title=lead_data["contact_title"],
                linkedin_url=lead_data["contact_linkedin"],
            )

        db.save_lead(
            company_id=cid,
            vacancy_id=vid,
            contact_id=contact_id,
            dm_message=lead_data["dm_message"],
        )

        print(f"  [OK] {company} toegevoegd")
        inserted += 1

    stats = db.get_stats()
    print(f"\nDatabase: {stats['companies']} bedrijven, {stats['total']} leads")
    print(f"Nieuw ingevoerd: {inserted} | Overgeslagen: {skipped}")


if __name__ == "__main__":
    print("Demo-data laden...\n")
    seed()
    print("\nKlaar! Start het dashboard met: streamlit run dashboard.py")
