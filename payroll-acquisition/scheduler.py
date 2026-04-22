#!/usr/bin/env python3
"""
Weekelijkse automatische pipeline.

Gebruik:
  python scheduler.py

Het script blijft draaien en voert de volledige pipeline uit op het
geconfigureerde moment (zie Instellingen in het dashboard).

Stop met Ctrl+C.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from database.db import get_setting, init_db


def _parse_time(time_str: str) -> tuple[int, int]:
    try:
        h, m = time_str.split(":")
        return int(h), int(m)
    except Exception:
        return 8, 0


def run_pipeline():
    print("\n[Scheduler] Geautomatiseerde pipeline gestart...")
    from scrapers.indeed_scraper import scrape_indeed
    from scrapers.linkedin_scraper import find_linkedin_contacts
    from generators.dm_generator import generate_dms

    async def _run():
        await scrape_indeed()
        await find_linkedin_contacts()
        generate_dms()

    asyncio.run(_run())
    print("[Scheduler] Pipeline voltooid.")


def main():
    init_db()

    day = get_setting("schedule_day") or "monday"
    time_str = get_setting("schedule_time") or "08:00"
    hour, minute = _parse_time(time_str)

    day_nl = {
        "monday": "maandag", "tuesday": "dinsdag", "wednesday": "woensdag",
        "thursday": "donderdag", "friday": "vrijdag", "saturday": "zaterdag",
        "sunday": "zondag",
    }

    print(f"[Scheduler] Gestart — pipeline draait elke {day_nl.get(day, day)} om {time_str}")
    print("[Scheduler] Stop met Ctrl+C\n")

    scheduler = BlockingScheduler(timezone="Europe/Amsterdam")
    scheduler.add_job(
        run_pipeline,
        trigger=CronTrigger(day_of_week=day, hour=hour, minute=minute, timezone="Europe/Amsterdam"),
        id="weekly_pipeline",
        name="Payroll acquisitie pipeline",
        misfire_grace_time=3600,
    )

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\n[Scheduler] Gestopt.")


if __name__ == "__main__":
    main()
