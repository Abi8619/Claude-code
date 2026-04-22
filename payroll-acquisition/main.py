#!/usr/bin/env python3
"""
Payroll Acquisitie Systeem — hoofdscript

Gebruik:
  python main.py --all              Volledige pipeline (scrape + linkedin + DMs)
  python main.py --scrape           Alleen Indeed.nl scrapen
  python main.py --linkedin         Alleen LinkedIn contacten zoeken
  python main.py --generate-dms    Alleen DM-berichten genereren via Claude
  python main.py --export           Leads exporteren naar leads_export.csv
  python main.py --init-db          Database aanmaken / defaults resetten

  streamlit run dashboard/app.py   Dashboard starten
  python scheduler.py              Weekelijkse automatische run
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def main():
    parser = argparse.ArgumentParser(
        description="Payroll Acquisitie Systeem",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--scrape", action="store_true", help="Indeed.nl scrapen")
    parser.add_argument("--linkedin", action="store_true", help="LinkedIn contacten zoeken")
    parser.add_argument("--generate-dms", action="store_true", dest="dms", help="DM-berichten genereren")
    parser.add_argument("--all", action="store_true", help="Volledige pipeline")
    parser.add_argument("--export", action="store_true", help="Exporteer leads naar CSV")
    parser.add_argument("--init-db", action="store_true", help="Database initialiseren")

    args = parser.parse_args()

    if not any(vars(args).values()):
        parser.print_help()
        sys.exit(0)

    from database.db import init_db
    init_db()

    if args.init_db:
        print("Database geïnitialiseerd.")
        return

    if args.export:
        _export_csv()
        return

    asyncio.run(_pipeline(
        do_scrape=args.scrape or args.all,
        do_linkedin=args.linkedin or args.all,
        do_dms=args.dms or args.all,
    ))


async def _pipeline(do_scrape: bool, do_linkedin: bool, do_dms: bool):
    if do_scrape:
        _header("Stap 1 / 3 — Indeed.nl scrapen")
        from scrapers.indeed_scraper import scrape_indeed
        await scrape_indeed()

    if do_linkedin:
        _header("Stap 2 / 3 — LinkedIn contacten zoeken")
        from scrapers.linkedin_scraper import find_linkedin_contacts
        await find_linkedin_contacts()

    if do_dms:
        _header("Stap 3 / 3 — DM-berichten genereren")
        from generators.dm_generator import generate_dms
        generate_dms()

    print("\n" + "=" * 55)
    print("Pipeline voltooid!")
    print("Start het dashboard met:")
    print("  streamlit run dashboard/app.py")
    print("=" * 55)


def _export_csv():
    from database.db import export_leads_csv
    csv_data = export_leads_csv()
    if not csv_data:
        print("Geen leads om te exporteren.")
        return
    out = Path("leads_export.csv")
    out.write_text(csv_data, encoding="utf-8")
    print(f"Geëxporteerd naar {out.resolve()}")


def _header(title: str):
    print("\n" + "=" * 55)
    print(f"  {title}")
    print("=" * 55)


if __name__ == "__main__":
    main()
