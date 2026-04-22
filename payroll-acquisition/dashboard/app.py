import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
from database.db import (
    delete_lead,
    export_leads_csv,
    get_all_leads,
    get_search_terms,
    get_setting,
    get_stats,
    init_db,
    save_search_terms,
    set_setting,
    update_lead_contact,
    update_lead_dm,
    update_lead_status,
)

st.set_page_config(
    page_title="Payroll Acquisitie",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
[data-testid="stSidebar"] { min-width: 220px; max-width: 220px; }
.block-container { padding-top: 1.5rem; }
</style>
""", unsafe_allow_html=True)


def main():
    init_db()

    with st.sidebar:
        st.title("💼 Acquisitie")
        st.markdown("---")
        page = st.radio(
            "Navigatie",
            options=["Dashboard", "Instellingen"],
            label_visibility="collapsed",
        )
        st.markdown("---")
        _sidebar_quick_stats()

    if page == "Dashboard":
        _page_dashboard()
    else:
        _page_settings()


# ── Sidebar ────────────────────────────────────────────────────────────────────

def _sidebar_quick_stats():
    stats = get_stats()
    st.caption("**Statistieken**")
    st.markdown(f"Totaal: **{stats['total']}**")
    st.markdown(f"🟡 Nieuw: **{stats['new']}**")
    st.markdown(f"🟢 Benaderd: **{stats['contacted']}**")
    st.markdown(f"🔴 Overgeslagen: **{stats['skipped']}**")
    st.caption(f"Met DM: {stats['with_dm']} | Met contact: {stats['with_contact']}")


# ── Dashboard page ─────────────────────────────────────────────────────────────

def _page_dashboard():
    st.title("Dashboard")

    # Top row: filter, search, sort, export
    col_filter, col_search, col_sort, col_export = st.columns([2, 3, 2, 2])

    with col_filter:
        status_choice = st.selectbox(
            "Status",
            options=["Alle", "new", "contacted", "skipped"],
            format_func=lambda x: {
                "Alle": "Alle leads",
                "new": "🟡 Nieuw",
                "contacted": "🟢 Benaderd",
                "skipped": "🔴 Overgeslagen",
            }.get(x, x),
            label_visibility="collapsed",
        )

    with col_search:
        search_text = st.text_input(
            "Zoeken",
            placeholder="Zoek op bedrijf, vacature of contactpersoon...",
            label_visibility="collapsed",
        )

    with col_sort:
        sort_by = st.selectbox(
            "Sortering",
            options=["Nieuwste eerst", "Bedrijfsnaam A-Z"],
            label_visibility="collapsed",
        )

    with col_export:
        csv_data = export_leads_csv()
        st.download_button(
            label="⬇️ Exporteer CSV",
            data=csv_data.encode("utf-8"),
            file_name="leads.csv",
            mime="text/csv",
            disabled=not csv_data,
            use_container_width=True,
        )

    filter_val = None if status_choice == "Alle" else status_choice
    leads = [dict(r) for r in get_all_leads(status_filter=filter_val, search=search_text)]

    if sort_by == "Bedrijfsnaam A-Z":
        leads.sort(key=lambda x: x["company_name"].lower())

    if not leads:
        st.info(
            "Geen leads gevonden.\n\n"
            "Voer de scraper uit: `python main.py --all`"
        )
        return

    st.caption(f"{len(leads)} lead(s)")

    for lead in leads:
        _render_lead_card(lead)


def _render_lead_card(lead: dict):
    lead_id = lead["id"]
    status = lead["status"]

    icons = {"new": "🟡", "contacted": "🟢", "skipped": "🔴"}
    icon = icons.get(status, "⚪")
    dm_badge = "✉️ " if lead.get("dm_message") else ""
    header = f"{icon} {dm_badge}{lead['company_name']} — {lead['job_title']}"

    with st.expander(header, expanded=(status == "new" and not lead.get("dm_message"))):
        left, right = st.columns([1, 1], gap="large")

        # ── Links: bedrijf + contact ───────────────────────────────────────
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
                    st.caption("Geen LinkedIn URL bekend")

            with st.form(f"contact_{lead_id}", border=False):
                new_name = st.text_input("Naam", value=contact_name, placeholder="Voornaam Achternaam", key=f"cn_{lead_id}")
                new_title = st.text_input("Functietitel", value=contact_title, placeholder="HR Manager", key=f"ct_{lead_id}")
                new_url = st.text_input("LinkedIn URL", value=contact_url, placeholder="https://linkedin.com/in/...", key=f"cu_{lead_id}")
                if st.form_submit_button("💾 Contact opslaan"):
                    update_lead_contact(lead_id, new_name, new_title, new_url)
                    st.success("Opgeslagen!")
                    st.rerun()

        # ── Rechts: DM bericht ─────────────────────────────────────────────
        with right:
            st.markdown("#### DM Bericht")
            dm_text = lead.get("dm_message") or ""

            if not dm_text:
                st.warning("Nog geen DM gegenereerd.")
                regen_col, _ = st.columns([1, 2])
                with regen_col:
                    if st.button("✨ Genereer DM", key=f"gen_{lead_id}", use_container_width=True):
                        _run_regenerate(lead_id)

                with st.form(f"manual_dm_{lead_id}", border=False):
                    manual = st.text_area("Of schrijf zelf:", height=150, key=f"manual_{lead_id}")
                    if st.form_submit_button("💾 Opslaan"):
                        if manual.strip():
                            update_lead_dm(lead_id, manual.strip())
                            st.rerun()
            else:
                with st.form(f"dm_form_{lead_id}", border=False):
                    edited = st.text_area(
                        "Bewerk bericht:",
                        value=dm_text,
                        height=220,
                        key=f"dm_{lead_id}",
                    )
                    char_count = len(edited)
                    save_col, regen_col = st.columns([1, 1])
                    with save_col:
                        if st.form_submit_button("💾 Opslaan", use_container_width=True):
                            update_lead_dm(lead_id, edited)
                            st.success("Opgeslagen!")
                            st.rerun()
                    with regen_col:
                        regenerate_clicked = st.form_submit_button("✨ Regenereer", use_container_width=True)

                st.caption(f"{char_count} tekens")

                if regenerate_clicked:
                    _run_regenerate(lead_id)

                st.markdown("**Kopieer** (klik clipboard-icoon):")
                st.code(dm_text, language=None)

        # ── Status-knoppen ─────────────────────────────────────────────────
        st.markdown("---")
        btn_cols = st.columns([2, 2, 2, 1, 3])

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
            if st.button("🗑️", key=f"del_{lead_id}", help="Verwijder lead", use_container_width=True):
                delete_lead(lead_id)
                st.rerun()

        with btn_cols[4]:
            st.caption(f"Toegevoegd: {(lead.get('scraped_at') or '')[:16]}")


def _run_regenerate(lead_id: int):
    with st.spinner("DM genereren via Claude API..."):
        try:
            from generators.dm_generator import regenerate_dm
            regenerate_dm(lead_id)
            st.success("Nieuw bericht gegenereerd!")
            st.rerun()
        except Exception as e:
            st.error(f"Fout: {e}")


# ── Settings page ──────────────────────────────────────────────────────────────

def _page_settings():
    st.title("Instellingen")

    # ── Bureau-gegevens ────────────────────────────────────────────────────
    st.markdown("### Bureaugegevens")
    with st.form("bureau_form"):
        bureau_name = st.text_input(
            "Naam payrollbureau",
            value=get_setting("bureau_name"),
        )
        bureau_desc = st.text_area(
            "Omschrijving diensten",
            value=get_setting("bureau_description"),
            height=100,
        )
        sender_name = st.text_input(
            "Jouw naam (afzender)",
            value=get_setting("sender_name"),
            placeholder="Jan de Vries",
        )
        if st.form_submit_button("💾 Bureaugegevens opslaan"):
            set_setting("bureau_name", bureau_name)
            set_setting("bureau_description", bureau_desc)
            set_setting("sender_name", sender_name)
            st.success("Opgeslagen!")

    st.markdown("---")

    # ── Zoektermen ─────────────────────────────────────────────────────────
    st.markdown("### Zoektermen (Indeed.nl)")
    st.caption("Elke term wordt apart gezocht op Indeed.nl.")

    terms = get_search_terms()

    # Toon bestaande termen met verwijderknop
    to_remove = []
    for i, term in enumerate(terms):
        col_term, col_del = st.columns([5, 1])
        with col_term:
            st.text(term)
        with col_del:
            if st.button("✕", key=f"del_term_{i}", help=f"Verwijder '{term}'"):
                to_remove.append(term)

    if to_remove:
        updated = [t for t in terms if t not in to_remove]
        save_search_terms(updated)
        st.rerun()

    # Nieuwe term toevoegen
    with st.form("add_term_form"):
        new_term = st.text_input("Nieuwe zoekterm", placeholder="bijv. payroll specialist")
        if st.form_submit_button("➕ Toevoegen"):
            if new_term.strip() and new_term.strip() not in terms:
                terms.append(new_term.strip())
                save_search_terms(terms)
                st.success(f"'{new_term.strip()}' toegevoegd!")
                st.rerun()

    st.markdown("---")

    # ── Scraper-instellingen ───────────────────────────────────────────────
    st.markdown("### Scraper-instellingen")
    with st.form("scraper_form"):
        max_pages = st.number_input(
            "Max. pagina's per zoekterm",
            min_value=1, max_value=20,
            value=int(get_setting("max_pages") or 5),
        )
        if st.form_submit_button("💾 Opslaan"):
            set_setting("max_pages", str(max_pages))
            st.success("Opgeslagen!")

    st.markdown("---")

    # ── Weekplanning ───────────────────────────────────────────────────────
    st.markdown("### Weekplanning (automatisch uitvoeren)")
    st.caption(
        "Start `python scheduler.py` in een terminal om de automatische wekelijkse run in te schakelen. "
        "De instellingen hieronder worden daarvoor gebruikt."
    )

    with st.form("schedule_form"):
        days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        day_labels = ["Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag", "Zaterdag", "Zondag"]

        current_day = get_setting("schedule_day") or "monday"
        current_time = get_setting("schedule_time") or "08:00"

        selected_day = st.selectbox(
            "Dag van de week",
            options=days,
            index=days.index(current_day) if current_day in days else 0,
            format_func=lambda x: day_labels[days.index(x)],
        )
        selected_time = st.text_input("Tijdstip (HH:MM)", value=current_time)

        if st.form_submit_button("💾 Planning opslaan"):
            set_setting("schedule_day", selected_day)
            set_setting("schedule_time", selected_time)
            st.success("Planning opgeslagen! Herstart scheduler.py om de wijziging te activeren.")

    st.markdown("---")

    # ── Database-acties ────────────────────────────────────────────────────
    st.markdown("### Database")
    col_dl, col_warn = st.columns([2, 3])
    with col_dl:
        csv_data = export_leads_csv()
        st.download_button(
            label="⬇️ Download alle leads (CSV)",
            data=(csv_data or "").encode("utf-8"),
            file_name="leads_export.csv",
            mime="text/csv",
            disabled=not csv_data,
            use_container_width=True,
        )
    with col_warn:
        stats = get_stats()
        st.caption(f"Database bevat {stats['total']} leads.")


if __name__ == "__main__":
    main()
