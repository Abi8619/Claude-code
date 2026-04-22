import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
from database.db import (
    get_all_leads,
    get_stats,
    init_db,
    update_lead_contact,
    update_lead_dm,
    update_lead_status,
)

st.set_page_config(
    page_title="Payroll Acquisitie",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Minimal custom CSS for status badges and copy area
st.markdown("""
<style>
.status-new    { color: #f59e0b; font-weight: 600; }
.status-contacted { color: #10b981; font-weight: 600; }
.status-skipped   { color: #6b7280; font-weight: 600; }
.lead-header { font-size: 1.05rem; }
</style>
""", unsafe_allow_html=True)


def main():
    init_db()
    st.title("💼 Payroll Acquisitie Dashboard")

    _render_stats()
    st.divider()
    _render_leads()


def _render_stats():
    stats = get_stats()
    cols = st.columns(6)
    cols[0].metric("Totaal", stats["total"])
    cols[1].metric("Nieuw", stats["new"])
    cols[2].metric("Benaderd", stats["contacted"])
    cols[3].metric("Overgeslagen", stats["skipped"])
    cols[4].metric("Met contact", stats["with_contact"])
    cols[5].metric("Met DM", stats["with_dm"])


def _render_leads():
    col_filter, col_sort, col_refresh = st.columns([2, 2, 1])

    with col_filter:
        status_choice = st.selectbox(
            "Filter",
            options=["Alle", "new", "contacted", "skipped"],
            format_func=lambda x: {
                "Alle": "Alle leads",
                "new": "🟡 Nieuw",
                "contacted": "🟢 Benaderd",
                "skipped": "🔴 Overgeslagen",
            }.get(x, x),
        )

    with col_sort:
        sort_by = st.selectbox(
            "Sortering",
            options=["Nieuwste eerst", "Bedrijfsnaam A-Z"],
        )

    with col_refresh:
        st.write("")
        if st.button("🔄 Vernieuwen", use_container_width=True):
            st.rerun()

    filter_val = None if status_choice == "Alle" else status_choice
    leads = [dict(r) for r in get_all_leads(status_filter=filter_val)]

    if sort_by == "Bedrijfsnaam A-Z":
        leads.sort(key=lambda x: x["company_name"].lower())

    if not leads:
        st.info(
            "Geen leads gevonden. Voer de scraper uit:\n\n"
            "```bash\npython main.py --all\n```"
        )
        return

    st.caption(f"{len(leads)} lead(s) gevonden")

    for lead in leads:
        _render_lead_card(lead)


def _render_lead_card(lead: dict):
    lead_id = lead["id"]
    status = lead["status"]

    icons = {"new": "🟡", "contacted": "🟢", "skipped": "🔴"}
    icon = icons.get(status, "⚪")
    has_dm = bool(lead.get("dm_message"))
    dm_badge = "✉️" if has_dm else ""

    header = f"{icon} {lead['company_name']} — {lead['job_title']}  {dm_badge}"
    expanded = status == "new"

    with st.expander(header, expanded=expanded):
        left, right = st.columns([1, 1], gap="large")

        # ── Left column: bedrijf + contactpersoon ──────────────────────────
        with left:
            st.markdown("#### Bedrijf & Vacature")
            st.write(f"**Bedrijf:** {lead['company_name']}")
            st.write(f"**Vacature:** {lead['job_title']}")
            st.write(f"**Locatie:** {lead.get('location') or '—'}")
            if lead.get("job_url"):
                st.markdown(f"[🔗 Bekijk vacature op Indeed]({lead['job_url']})")

            st.markdown("---")
            st.markdown("#### Contactpersoon")

            contact_name = (lead.get("contact_name") or "").strip()
            contact_title = (lead.get("contact_title") or "").strip()
            contact_url = (lead.get("contact_linkedin_url") or "").strip()

            if contact_name:
                st.write(f"**Naam:** {contact_name}")
                st.write(f"**Functie:** {contact_title or '—'}")
                if contact_url:
                    st.markdown(f"[🔗 LinkedIn profiel]({contact_url})")
                else:
                    st.caption("Geen LinkedIn URL gevonden")

            # Altijd bewerkbaar zodat gebruiker kan bijstellen
            with st.form(f"contact_{lead_id}", border=False):
                new_name = st.text_input(
                    "Naam (bewerken)",
                    value=contact_name,
                    key=f"cn_{lead_id}",
                    placeholder="Voornaam Achternaam",
                )
                new_title = st.text_input(
                    "Functietitel",
                    value=contact_title,
                    key=f"ct_{lead_id}",
                    placeholder="HR Manager",
                )
                new_url = st.text_input(
                    "LinkedIn URL",
                    value=contact_url,
                    key=f"cu_{lead_id}",
                    placeholder="https://linkedin.com/in/...",
                )
                if st.form_submit_button("💾 Contact opslaan"):
                    update_lead_contact(lead_id, new_name, new_title, new_url)
                    st.success("Contactgegevens opgeslagen!")
                    st.rerun()

        # ── Right column: DM bericht ────────────────────────────────────────
        with right:
            st.markdown("#### DM Bericht")

            dm_text = lead.get("dm_message") or ""

            if not dm_text:
                st.warning(
                    "Nog geen DM gegenereerd.\n\n"
                    "Voer uit: `python main.py --generate-dms`"
                )
                # Optie om handmatig te schrijven
                with st.form(f"manual_dm_{lead_id}", border=False):
                    manual_dm = st.text_area(
                        "Of schrijf zelf een bericht:",
                        height=180,
                        key=f"manual_{lead_id}",
                    )
                    if st.form_submit_button("💾 Opslaan"):
                        if manual_dm.strip():
                            update_lead_dm(lead_id, manual_dm.strip())
                            st.rerun()
            else:
                with st.form(f"dm_form_{lead_id}", border=False):
                    edited = st.text_area(
                        "Bewerk het bericht:",
                        value=dm_text,
                        height=220,
                        key=f"dm_{lead_id}",
                    )
                    save_col, _ = st.columns([1, 2])
                    with save_col:
                        if st.form_submit_button("💾 Opslaan", use_container_width=True):
                            update_lead_dm(lead_id, edited)
                            st.success("Bericht opgeslagen!")
                            st.rerun()

                st.markdown("**Kopieer bericht** (klik het clipboard-icoon rechts boven):")
                st.code(dm_text, language=None)

        # ── Status-knoppen ──────────────────────────────────────────────────
        st.markdown("---")
        btn_cols = st.columns([2, 2, 2, 3])

        with btn_cols[0]:
            if status != "contacted":
                if st.button("✅ Benaderd", key=f"ok_{lead_id}", use_container_width=True):
                    update_lead_status(lead_id, "contacted")
                    st.rerun()

        with btn_cols[1]:
            if status != "skipped":
                if st.button("⏭️ Sla over", key=f"skip_{lead_id}", use_container_width=True):
                    update_lead_status(lead_id, "skipped")
                    st.rerun()

        with btn_cols[2]:
            if status != "new":
                if st.button("↩️ Terugzetten", key=f"reset_{lead_id}", use_container_width=True):
                    update_lead_status(lead_id, "new")
                    st.rerun()

        with btn_cols[3]:
            st.caption(f"Toegevoegd: {lead.get('scraped_at', '—')[:16]}")


if __name__ == "__main__":
    main()
