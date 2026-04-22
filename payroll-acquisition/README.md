# Payroll Acquisitie Systeem

Geautomatiseerd systeem dat vacatures scrapt van Indeed.nl, HR-contactpersonen zoekt via LinkedIn (Google-gebaseerd), gepersonaliseerde DM-berichten genereert via de Claude API en alles toont in een lokaal Streamlit-dashboard.

---

## Installatie

### 1. Python-omgeving aanmaken

```bash
cd payroll-acquisition
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Omgevingsvariabelen instellen

```bash
cp .env.example .env
```

Vul `.env` in:

```env
ANTHROPIC_API_KEY=sk-ant-...
PAYROLL_BUREAU_NAME=PayrollPro Nederland
PAYROLL_BUREAU_DESCRIPTION=een gespecialiseerd payrollbureau dat bedrijven ontzorgt op het gebied van salarisadministratie en HR-services
SENDER_NAME=Jan de Vries
MAX_PAGES=5
HEADLESS=true
```

### 3. Database initialiseren

```bash
python main.py --init-db
```

---

## Gebruik

### Volledige pipeline (aanbevolen eerste keer)

```bash
python main.py --all
```

Dit doet achtereenvolgens:
1. **Indeed.nl scrapen** — zoekt vacatures voor "salarisadministrateur" en "HR medewerker"
2. **LinkedIn contacten zoeken** — vindt HR-managers via Google
3. **DM-berichten genereren** — schrijft gepersonaliseerde berichten via Claude API

### Losse stappen

```bash
python main.py --scrape           # Alleen scrapen
python main.py --linkedin         # Alleen contacten zoeken
python main.py --generate-dms    # Alleen DMs genereren
```

### Dashboard starten

```bash
streamlit run dashboard/app.py
```

Opent op `http://localhost:8501`

---

## Dashboard-functies

| Functie | Beschrijving |
|---|---|
| Statistieken | Totaal / nieuw / benaderd / overgeslagen / met DM |
| Filteren | Op status (nieuw / benaderd / overgeslagen) |
| DM bewerken | Inline teksteditor per lead |
| DM kopiëren | Klik het clipboard-icoon in het code-blok |
| Contact bewerken | Naam, functie en LinkedIn URL handmatig aanpassen |
| Status bijhouden | Benaderd / Sla over / Terugzetten |

---

## Projectstructuur

```
payroll-acquisition/
├── main.py                  # Orchestratie-script
├── requirements.txt
├── .env.example
├── data/
│   └── leads.db             # SQLite database (automatisch aangemaakt)
├── database/
│   └── db.py                # DB-functies
├── scrapers/
│   ├── indeed_scraper.py    # Indeed.nl scraper (Playwright)
│   └── linkedin_scraper.py  # LinkedIn contact finder (via Google)
├── generators/
│   └── dm_generator.py      # Claude API DM-generator
└── dashboard/
    └── app.py               # Streamlit dashboard
```

---

## Belangrijke noten

- **Indeed.nl** — de DOM-structuur kan veranderen. Als er geen results gevonden worden, pas dan de selectors aan in `scrapers/indeed_scraper.py`.
- **LinkedIn** — we zoeken profielen via Google om directe LinkedIn-scraping (ToS-schending) te vermijden. Niet alle contacten worden gevonden; je kunt ze handmatig invullen via het dashboard.
- **Rate limiting** — er zijn ingebouwde delays (2-8 seconden) tussen requests om blokkades te voorkomen. Verhoog `DELAY_MIN`/`DELAY_MAX` in de scraper-bestanden als je geblokkeerd wordt.
- **Duplicaten** — de database heeft een `UNIQUE(company_name, job_title)` constraint; hetzelfde bedrijf+vacature wordt nooit twee keer toegevoegd.
