#!/usr/bin/env python3
"""
CLI entry point voor de payroll acquisitie-pipeline.

Gebruik:
    python run.py                           # Volledige pipeline
    python run.py --terms salarisadministrateur  # Specifieke zoekterm
    python run.py --max 10                  # Max 10 vacatures per term
    python run.py --init-db                 # Alleen database initialiseren
    python run.py --stats                   # Toon statistieken
    python run.py --demo                    # Laad demo-testdata
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src import database as db
from src.pipeline import run_pipeline, SEARCH_TERMS


def show_stats():
    db.init_db()
    s = db.get_stats()
    print("\n── Database statistieken ──────────────────")
    print(f"  Bedrijven in DB : {s['companies']}")
    print(f"  Totaal leads    : {s['total']}")
    print(f"  Nieuw (pending) : {s['pending']}")
    print(f"  Verzonden       : {s['sent']}")
    print(f"  Overgeslagen    : {s['skipped']}")
    print("───────────────────────────────────────────\n")


def main():
    parser = argparse.ArgumentParser(
        description="Payroll bureau acquisitie-pipeline"
    )
    parser.add_argument(
        "--terms", nargs="+", default=SEARCH_TERMS,
        help="Zoektermen voor Indeed (standaard: salarisadministrateur 'HR medewerker')",
    )
    parser.add_argument(
        "--max", type=int, default=30,
        help="Maximum vacatures per zoekterm (standaard: 30)",
    )
    parser.add_argument(
        "--init-db", action="store_true",
        help="Initialiseer de database en stop",
    )
    parser.add_argument(
        "--stats", action="store_true",
        help="Toon databasestatistieken en stop",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Laad demo-testdata (geen netwerk of API-sleutel nodig)",
    )
    args = parser.parse_args()

    if args.init_db:
        db.init_db()
        print("Database geïnitialiseerd.")
        return

    if args.stats:
        show_stats()
        return

    if args.demo:
        from seed_demo import seed
        print("Demo-data laden...\n")
        seed()
        show_stats()
        return

    print("Payroll Acquisitie Pipeline")
    print(f"Zoektermen : {args.terms}")
    print(f"Max/term   : {args.max}")
    print()

    asyncio.run(run_pipeline(search_terms=args.terms, max_per_term=args.max))
    show_stats()


if __name__ == "__main__":
    main()
