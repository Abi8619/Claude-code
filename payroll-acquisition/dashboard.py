"""
Streamlit acquisitie-dashboard voor het payroll bureau.
Start met: streamlit run dashboard.py
"""

import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path
import sys

# Voeg src toe aan pad
sys.path.insert(0, str(Path(__file__).parent))

from src import database as db

st.set_page_config(
    page_title="Payroll Acquisitie Dashboard",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS ────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.lead-card {
    background: #f8f9fa;
    border-left: 4px solid #0077b5;
    border-radius: 6px;
    padding: 16px;
    margin-bottom: 8px;
}
.status-pending  { color: #f59e0b; font-weight: 600; }
.status-sent     { color: #10b981; font-weight: 600; }
.status-skipped  { color: #6b7280; font-weight: 600; }
.stat-box {
    background: white;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 16px;
    text-align: center;
}
</style>
""", unsafe_allow_html=True)


# ─── Zijbalk ────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("💼 Payroll Acquisitie")
    st.markdown("---")

    status_opties = {
        "Alle leads":    "all",
        "Nieuw (pending)": "pending",
        "Verzonden":     "sent",
        "Overgeslagen":  "skipped",
    }
    gekozen_label = st.radio("Filter op status", list(status_opties.keys()))
    status_filter = status_opties[gekozen_label]

    st.markdown("---")
    zoekterm = st.text_input("Zoek op bedrijfsnaam", placeholder="bijv. Bol.com")

    st.markdown("---")
    st.markdown("**Pipeline uitvoeren**")
    st.caption("Scrapet Indeed + zoekt contacten + genereert DM's")

    if st.button("▶ Start pipeline", type="primary", use_container_width=True):
        with st.spinner("Pipeline bezig... dit kan 10-20 minuten duren."):
            import asyncio
            from src.pipeline import run_pipeline
            stats = asyncio.run(run_pipeline())
            st.success(
                f"Klaar! {stats['new_leads']} nieuwe leads, "
                f"{stats['skipped']} overgeslagen, "
                f"{stats['errors']} fouten."
            )
            st.rerun()

    st.markdown("---")
    st.caption("Claude claude-sonnet-4-5 · SQLite · Playwright")


# ─── Statistieken ────────────────────────────────────────────────────────────
db.init_db()
stats = db.get_stats()

col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    st.metric("Totaal leads",    stats["total"])
with col2:
    st.metric("Nieuw",           stats["pending"])
with col3:
    st.metric("Verzonden",       stats["sent"])
with col4:
    st.metric("Overgeslagen",    stats["skipped"])
with col5:
    st.metric("Bedrijven in DB", stats["companies"])

st.markdown("---")


# ─── Leads ───────────────────────────────────────────────────────────────────
leads = db.get_all_leads(status_filter)

if zoekterm:
    leads = [l for l in leads if zoekterm.lower() in l["company_name"].lower()]

if not leads:
    st.info("Geen leads gevonden. Start de pipeline via de zijbalk om vacatures te scrapen.")
    st.stop()

st.subheader(f"{len(leads)} lead(s) gevonden")

for lead in leads:
    lead_id      = lead["id"]
    company      = lead["company_name"]
    vacancy      = lead["vacancy_title"] or "–"
    location     = lead["location"] or ""
    vac_url      = lead["vacancy_url"] or ""
    contact_name = lead["contact_name"] or ""
    contact_func = lead["contact_title"] or ""
    linkedin_url = lead["contact_linkedin"] or ""
    dm_message   = lead["dm_message"] or ""
    status       = lead["status"]
    created      = lead["created_at"][:10] if lead["created_at"] else ""

    status_label = {"pending": "🟡 Nieuw", "sent": "🟢 Verzonden", "skipped": "⚫ Overgeslagen"}.get(status, status)

    with st.expander(f"**{company}** · {vacancy} · {status_label}", expanded=(status == "pending")):
        left, right = st.columns([1, 1], gap="large")

        # ── Linker kolom: bedrijfsinfo + contactpersoon ──────────────────────
        with left:
            st.markdown("#### Bedrijf & Vacature")
            st.write(f"**Bedrijf:** {company}")
            st.write(f"**Vacature:** {vacancy}")
            if location:
                st.write(f"**Locatie:** {location}")
            if vac_url:
                st.markdown(f"[🔗 Bekijk vacature op Indeed]({vac_url})")
            st.write(f"**Toegevoegd:** {created}")

            st.markdown("#### Contactpersoon")
            if contact_name:
                st.write(f"**Naam:** {contact_name}")
                if contact_func:
                    st.write(f"**Functie:** {contact_func}")
                if linkedin_url:
                    st.markdown(f"[🔗 LinkedIn-profiel]({linkedin_url})")
            else:
                st.warning("Geen contactpersoon automatisch gevonden.")
                if linkedin_url:
                    st.markdown(f"[🔍 Zoek handmatig op LinkedIn]({linkedin_url})")

        # ── Rechter kolom: DM-bericht + acties ───────────────────────────────
        with right:
            st.markdown("#### DM-bericht")

            edited_msg = st.text_area(
                "Bericht (bewerkbaar):",
                value=dm_message,
                height=220,
                key=f"msg_{lead_id}",
                label_visibility="collapsed",
            )

            # Kopieer-knop via JS (werkt in lokale browser)
            escaped = edited_msg.replace("`", "\\`").replace("$", "\\$")
            components.html(
                f"""
                <button onclick="
                    navigator.clipboard.writeText(`{escaped}`)
                    .then(() => this.innerText = '✅ Gekopieerd!')
                    .catch(() => this.innerText = '❌ Kopiëren mislukt');
                    setTimeout(() => this.innerText = '📋 Kopieer DM', 2000);
                " style="
                    background:#0077b5; color:white; border:none;
                    padding:8px 16px; border-radius:5px; cursor:pointer;
                    font-size:14px; width:100%;
                ">📋 Kopieer DM</button>
                """,
                height=48,
            )

            st.markdown("")
            btn_col1, btn_col2, btn_col3 = st.columns(3)

            with btn_col1:
                if st.button("💾 Opslaan", key=f"save_{lead_id}", use_container_width=True):
                    db.update_lead_message(lead_id, edited_msg)
                    st.success("Opgeslagen!")

            with btn_col2:
                if st.button("✅ Markeer verzonden", key=f"sent_{lead_id}", use_container_width=True):
                    db.update_lead_message(lead_id, edited_msg)
                    db.update_lead_status(lead_id, "sent")
                    st.rerun()

            with btn_col3:
                if st.button("⏭ Overslaan", key=f"skip_{lead_id}", use_container_width=True):
                    db.update_lead_status(lead_id, "skipped")
                    st.rerun()

            # Regenereer DM
            if st.button("🔄 Nieuwe DM genereren", key=f"regen_{lead_id}", use_container_width=True):
                with st.spinner("DM genereren..."):
                    from src.dm_generator import generate_dm
                    new_msg = generate_dm(
                        company=company,
                        vacancy_title=vacancy,
                        location=location,
                        contact_name=contact_name,
                        contact_title=contact_func,
                    )
                    db.update_lead_message(lead_id, new_msg)
                st.rerun()
