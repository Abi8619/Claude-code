# Payroll Acquisitie Systeem

Geautomatiseerd systeem dat vacatures scrapt van Indeed.nl, HR-contactpersonen zoekt via Google/Bing (LinkedIn-profielen), gepersonaliseerde DM-berichten genereert via de Claude API en alles toont in een lokaal Streamlit-dashboard.

---

## Installatie

```bash
cd payroll-acquisition
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env             # vul ANTHROPIC_API_KEY in
```

---

## Gebruik

### Eenmalige setup

```bash
python main.py --init-db
```

### Volledige pipeline

```bash
python main.py --all
```

Voert achtereenvolgens uit:
1. **Indeed.nl scrapen** — zoektermen uit instellingen (standaard: "salarisadministrateur" + "HR medewerker")
2. **LinkedIn contacten zoeken** — via Google + Bing fallback
3. **DM-berichten genereren** — gepersonaliseerd via Claude API

### Losse stappen

```bash
python main.py --scrape           # Alleen scrapen
python main.py --linkedin         # Alleen contacten zoeken
python main.py --generate-dms    # Alleen DMs genereren
python main.py --export           # Exporteer leads naar leads_export.csv
```

### Dashboard

```bash
streamlit run dashboard/app.py
# Opent op http://localhost:8501
```

### Weekelijkse automatische run

```bash
python scheduler.py
# Blijft draaien — stop met Ctrl+C
# Dag en tijdstip instellen via het dashboard > Instellingen
```

---

## Dashboard-functies

| Functie | Beschrijving |
|---|---|
| Statistieken | In zijbalk: totaal / nieuw / benaderd / overgeslagen |
| Zoekbalk | Filter leads op bedrijfsnaam, vacature of contactpersoon |
| DM bewerken | Inline teksteditor per lead |
| DM regenereren | "✨ Regenereer" knop roept Claude API opnieuw aan |
| DM kopiëren | Klik clipboard-icoon in het code-blok |
| Contact bewerken | Naam, functie, LinkedIn URL handmatig aanpassen |
| Status | Benaderd / Sla over / Terugzetten |
| Verwijderen | 🗑️ knop per lead |
| CSV export | Directe download-knop bovenin dashboard |
| **Instellingen** | Bureaunaam, beschrijving, afzendernaam, zoektermen, max. pagina's, weekplanning |

---

## Projectstructuur

```
payroll-acquisition/
├── main.py                  # CLI orchestrator
├── scheduler.py             # Weekelijkse APScheduler run
├── requirements.txt
├── .env.example
├── data/
│   └── leads.db             # SQLite (automatisch aangemaakt)
├── database/
│   └── db.py                # DB-functies + settings-tabel
├── scrapers/
│   ├── indeed_scraper.py    # Playwright scraper met retry + CAPTCHA-detectie
│   └── linkedin_scraper.py  # Google + Bing fallback, geen LinkedIn-login nodig
├── generators/
│   └── dm_generator.py      # Claude API (claude-sonnet-4-5) DM-generator
└── dashboard/
    └── app.py               # Streamlit: dashboard + instellingen-pagina
```

---

## Noten

- **Indeed.nl selectors** kunnen veranderen. Bij 0 resultaten: pas selectors aan in `scrapers/indeed_scraper.py`.
- **LinkedIn**: we zoeken via Google/Bing; geen LinkedIn-login vereist. Niet altijd gevonden — handmatig aanvullen via dashboard.
- **Rate limiting**: ingebouwde delays (2–8 s) + exponential backoff (3 pogingen). Verhoog `DELAY_MIN`/`DELAY_MAX` bij aanhoudende blokkades.
- **Duplicaten**: `UNIQUE(company_name, job_title)` — hetzelfde bedrijf+vacature wordt nooit twee keer opgeslagen.
- **Settings**: alle configuratie is opgeslagen in de SQLite-database (`settings`-tabel) en bewerkbaar via het dashboard.
