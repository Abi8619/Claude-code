# Payroll Bureau Acquisitie Systeem

Geautomatiseerd acquisitiesysteem dat vacatures scrapet van Indeed.nl, LinkedIn-contactpersonen opzoekt en gepersonaliseerde DM-berichten genereert via de Claude API.

## Installatie

### 1. Kloon en navigeer naar de projectmap
```bash
cd payroll-acquisition
```

### 2. Virtuele omgeving (aanbevolen)
```bash
python -m venv .venv
source .venv/bin/activate      # Linux/Mac
.venv\Scripts\activate         # Windows
```

### 3. Installeer dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### 4. Configureer je omgevingsvariabelen
```bash
cp .env.example .env
```
Bewerk `.env` en vul in:
```
ANTHROPIC_API_KEY=sk-ant-...
BUREAU_NAAM=Jouw Payroll Bureau B.V.
BUREAU_BESCHRIJVING=een gespecialiseerd payroll bureau dat MKB-bedrijven ontzorgt...
```

## Gebruik

### Pipeline uitvoeren (scraping + DM-generatie)
```bash
python run.py
```

Met opties:
```bash
python run.py --terms "salarisadministrateur" --max 20
python run.py --stats          # Toon statistieken
python run.py --init-db        # Initialiseer alleen de database
```

### Dashboard starten
```bash
streamlit run dashboard.py
```
Opent automatisch op `http://localhost:8501`

## Architectuur

```
payroll-acquisition/
├── src/
│   ├── database.py      # SQLite CRUD-functies
│   ├── scraper.py       # Indeed.nl Playwright-scraper
│   ├── linkedin.py      # LinkedIn-contactzoeker (via DuckDuckGo)
│   ├── dm_generator.py  # Claude API DM-generator
│   └── pipeline.py      # Orchestrator
├── dashboard.py         # Streamlit dashboard
├── run.py               # CLI entry point
└── data/
    └── acquisition.db   # SQLite database (automatisch aangemaakt)
```

## Database schema

| Tabel       | Beschrijving                              |
|-------------|-------------------------------------------|
| `companies` | Unieke bedrijven (deduplicatie)           |
| `vacancies` | Gevonden vacatures van Indeed             |
| `contacts`  | LinkedIn-contactpersonen per bedrijf      |
| `leads`     | Gecombineerde leads met DM-bericht        |

## Dashboard functies

- **Filter** op status: Nieuw / Verzonden / Overgeslagen
- **Zoek** op bedrijfsnaam
- **Bewerk** het DM-bericht direct in de interface
- **Kopieer** het bericht naar klembord met één klik
- **Markeer** als Verzonden of Overgeslagen
- **Regenereer** een nieuw DM-bericht via Claude API
- **Start pipeline** direct vanuit het dashboard

## Beperkingen & Tips

### Indeed.nl
- Indeed kan captcha's tonen bij hoge scraping-frequentie
- Gebruik `--max 20` voor eerste tests
- Voeg extra vertraging toe in `pipeline.py` als je geblokkeerd wordt

### LinkedIn
- Directe LinkedIn-scraping vereist inloggegevens en is tegen hun ToS
- Het systeem gebruikt DuckDuckGo om publieke LinkedIn-profielen te vinden
- Voor handmatig opzoeken: elk lead toont een LinkedIn-zoek-URL

### Claude API
- Gebruikt `claude-sonnet-4-5` met prompt caching (goedkoper bij veel leads)
- Kosten: ~€0,01-0,03 per DM-bericht afhankelijk van lengte

## Eerste run

```bash
# 1. Initialiseer DB
python run.py --init-db

# 2. Test met kleine batch
python run.py --max 5

# 3. Start dashboard
streamlit run dashboard.py
```
