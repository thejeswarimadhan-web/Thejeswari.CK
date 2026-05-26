"""
Streamlit UI for AI Multi-Agent Trip Planner
=============================================
Run:  streamlit run streamlit_app.py
"""

import os
import sys
import json
import threading
import queue
import time
from datetime import datetime, date, timedelta
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="AI Trip Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Inline CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Global font */
html, body, [class*="css"] { font-family: 'Segoe UI', sans-serif; }

/* Hero banner */
.hero {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    border-radius: 16px;
    padding: 2.5rem 2rem;
    text-align: center;
    margin-bottom: 1.5rem;
}
.hero h1 { color: #e94560; font-size: 2.6rem; margin: 0; }
.hero p  { color: #a8b2d8; font-size: 1.1rem; margin-top: .4rem; }

/* Agent status card */
.agent-card {
    display: flex; align-items: center; gap: 10px;
    padding: 0.55rem 1rem;
    border-radius: 10px;
    margin-bottom: 6px;
    font-size: 0.92rem;
    font-weight: 500;
}
.agent-waiting  { background:#1e1e2e; color:#6b7280; border:1px solid #2d2d3d; }
.agent-running  { background:#1e3a5f; color:#60a5fa; border:1px solid #2563eb;
                  animation: pulse 1.4s infinite; }
.agent-done     { background:#14532d; color:#4ade80; border:1px solid #16a34a; }
.agent-error    { background:#450a0a; color:#f87171; border:1px solid #dc2626; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.6} }

/* Result section */
.result-box {
    background:#111827; border-radius:12px; padding:1.2rem 1.4rem;
    border:1px solid #1f2937; margin-bottom:1rem;
}
.result-box h3 { color:#e94560; margin-top:0; font-size:1.1rem; }

/* Budget table */
.budget-row { display:flex; justify-content:space-between; padding:4px 0;
              border-bottom:1px solid #1f2937; color:#d1d5db; font-size:.9rem; }
.budget-total { color:#4ade80; font-weight:700; font-size:1rem; }

/* Itinerary day */
.day-header { background:#1e3a5f; border-radius:8px; padding:.5rem 1rem;
              color:#93c5fd; font-weight:600; margin:.6rem 0 .3rem; }

/* Pills */
.pill {
    display:inline-block; padding:2px 10px; border-radius:99px;
    font-size:.78rem; margin:2px;
}
.pill-blue   { background:#1e3a5f; color:#93c5fd; }
.pill-green  { background:#14532d; color:#4ade80; }
.pill-yellow { background:#3d2e00; color:#fbbf24; }
.pill-red    { background:#450a0a; color:#f87171; }
</style>
""", unsafe_allow_html=True)

# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
  <h1>✈️ AI Trip Planner</h1>
  <p>Multi-Agent LangGraph System · GPT-4o · FAISS Memory · PDF Report</p>
</div>
""", unsafe_allow_html=True)

# ── Agent metadata ────────────────────────────────────────────────────────────
AGENT_META = {
    "orchestrator":         ("🧠", "Orchestrator"),
    "user_input_agent":     ("🎤", "User Input"),
    "memory_agent":         ("🗄️",  "Memory Retrieval"),
    "weather_agent":        ("🌤️", "Weather"),
    "transport_agent":      ("✈️", "Transport"),
    "hotel_agent":          ("🏨", "Hotels"),
    "places_agent":         ("📍", "Places & Attractions"),
    "budget_agent":         ("💰", "Budget"),
    "itinerary_agent":      ("📅", "Itinerary"),
    "review_agent":         ("✅", "Final Review"),
    "memory_update_agent":  ("💾", "Memory Update"),
    "pdf_generator_agent":  ("📄", "PDF Generator"),
}

# ── Sidebar: Input Form ───────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🗺️ Plan Your Trip")
    st.markdown("---")

    source = st.text_input("🏠 From (Source City)", placeholder="e.g. Delhi, Mumbai")
    destination = st.text_input("📍 To (Destination)", placeholder="e.g. Goa, Manali, Kerala")

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("📆 Start Date", value=date.today() + timedelta(days=7))
    with col2:
        end_date = st.date_input("📆 End Date", value=date.today() + timedelta(days=11))

    col3, col4 = st.columns(2)
    with col3:
        travelers = st.number_input("👥 Travelers", min_value=1, max_value=20, value=2)
    with col4:
        budget = st.number_input("💸 Budget (₹)", min_value=5000, max_value=500000,
                                  value=60000, step=5000)

    travel_type = st.selectbox("🧳 Travel Type",
                                ["Couple", "Solo", "Family", "Friends", "Business"])

    hotel_pref = st.selectbox("🏨 Hotel Preference",
                               ["Budget", "Mid-range", "Luxury", "Hostel", "Resort"])

    food_pref = st.multiselect("🍽️ Food Preference",
                                ["Vegetarian", "Non-Vegetarian", "Seafood", "Vegan",
                                 "Street Food", "Fine Dining"],
                                default=["Non-Vegetarian"])

    transport_pref = st.selectbox("🚀 Preferred Transport",
                                   ["Flight", "Train", "Car", "Bus", "Any"])

    interests = st.multiselect("🎯 Interests",
                                ["Beach", "Adventure", "History", "Nightlife", "Nature",
                                 "Shopping", "Temples", "Wildlife", "Food Tour", "Trekking"],
                                default=["Beach", "Nightlife"])

    luxury_flag = st.toggle("✨ Luxury Mode", value=False)

    st.markdown("---")
    go_button = st.button("🚀 Plan My Trip!", use_container_width=True, type="primary")

# ── Main area: two columns ────────────────────────────────────────────────────
left_col, right_col = st.columns([1, 2], gap="large")

# Left: agent progress
with left_col:
    st.markdown("### 🤖 Agent Pipeline")
    agent_status_placeholder = st.empty()

# Right: results
with right_col:
    st.markdown("### 📊 Trip Plan")
    results_placeholder = st.empty()
    pdf_placeholder = st.empty()

# ── Helper: render agent status panel ────────────────────────────────────────
def render_agent_panel(statuses: dict):
    html = ""
    for agent_id, (icon, label) in AGENT_META.items():
        s = statuses.get(agent_id, "waiting")
        if s == "running":
            css, badge = "agent-running", "⏳ Running"
        elif s == "done":
            css, badge = "agent-done", "✓ Done"
        elif s == "error":
            css, badge = "agent-error", "✗ Error"
        else:
            css, badge = "agent-waiting", "· Waiting"
        html += (f'<div class="agent-card {css}">'
                 f'<span>{icon}</span><span style="flex:1">{label}</span>'
                 f'<span style="font-size:.78rem">{badge}</span></div>')
    agent_status_placeholder.markdown(html, unsafe_allow_html=True)

# ── Helper: render results panel ─────────────────────────────────────────────
def render_results(final_state: dict):
    prefs  = final_state.get("trip_preferences", {})
    weather = final_state.get("weather_data", {})
    hotels  = final_state.get("hotel_data", {})
    trans   = final_state.get("transport_data", {})
    places  = final_state.get("places_data", {})
    budget  = final_state.get("budget_summary", {})
    itin    = final_state.get("itinerary", {})
    review  = final_state.get("review_status", {})

    parts = []

    # ── Trip overview ──
    if prefs:
        dest  = prefs.get("destination", "—")
        src   = prefs.get("source", "—")
        nights = prefs.get("nights", "?")
        ttype = prefs.get("travel_type", "")
        parts.append(f"""
<div class="result-box">
  <h3>🗺️ Trip Overview</h3>
  <b>{src}</b> → <b>{dest}</b> &nbsp;|&nbsp;
  {prefs.get('start_date','?')} → {prefs.get('end_date','?')} &nbsp;|&nbsp;
  {nights} nights &nbsp;|&nbsp; {travelers} traveler(s) &nbsp;|&nbsp; {ttype}
  <br><br>
  <span class="pill pill-yellow">Budget ₹{prefs.get('budget',0):,}</span>
  <span class="pill pill-blue">{prefs.get('hotel_preference','')}</span>
  <span class="pill pill-blue">{prefs.get('transport_preference','')}</span>
  {'<span class="pill pill-yellow">✨ Luxury</span>' if prefs.get('luxury') else ''}
</div>""")

    # ── Weather ──
    if weather:
        forecast = weather.get("forecast", [])
        rows = ""
        for day in forecast[:5]:
            rows += (f'<div class="budget-row">'
                     f'<span>{day.get("date","")}</span>'
                     f'<span>{day.get("condition","")} {day.get("temp_high","??")}°C / {day.get("temp_low","??")}°C</span>'
                     f'</div>')
        alert = weather.get("alert", "")
        alert_html = f'<br><span class="pill pill-red">⚠️ {alert}</span>' if alert else ""
        parts.append(f'<div class="result-box"><h3>🌤️ Weather Forecast</h3>{rows}{alert_html}</div>')

    # ── Transport ──
    if trans:
        options = trans.get("options", [])
        rows = ""
        for i, o in enumerate(options[:3], 1):
            rows += (f'<div class="budget-row">'
                     f'<span>#{i} {o.get("airline", o.get("mode","?"))} &nbsp;'
                     f'{o.get("departure","??")} → {o.get("arrival","??")}</span>'
                     f'<span class="pill pill-green">₹{o.get("price_per_person",0):,}/person</span>'
                     f'</div>')
        parts.append(f'<div class="result-box"><h3>✈️ Transport Options</h3>{rows}</div>')

    # ── Hotels ──
    if hotels:
        options = hotels.get("options", [])
        rows = ""
        for o in options[:3]:
            stars = "⭐" * o.get("stars", 3)
            rows += (f'<div class="budget-row">'
                     f'<span>{o.get("name","?")} {stars}</span>'
                     f'<span class="pill pill-green">₹{o.get("price_per_night",0):,}/night</span>'
                     f'</div>')
        parts.append(f'<div class="result-box"><h3>🏨 Hotel Options</h3>{rows}</div>')

    # ── Places ──
    if places:
        attraction_list = places.get("attractions", [])
        pills = "".join(
            f'<span class="pill pill-blue">📍 {a.get("name","?")}</span>'
            for a in attraction_list[:8]
        )
        parts.append(f'<div class="result-box"><h3>📍 Places to Visit</h3>{pills}</div>')

    # ── Budget ──
    if budget:
        breakdown = budget.get("breakdown", {})
        total = budget.get("total_estimated", 0)
        rows = ""
        for k, v in breakdown.items():
            label = k.replace("_", " ").title()
            rows += f'<div class="budget-row"><span>{label}</span><span>₹{v:,.0f}</span></div>'
        savings = budget.get("savings", 0)
        savings_html = (f'<div class="budget-row budget-total">'
                        f'<span>Savings / Buffer</span><span>₹{savings:,.0f}</span></div>'
                        if savings else "")
        parts.append(f"""<div class="result-box">
  <h3>💰 Budget Breakdown</h3>{rows}
  <div class="budget-row budget-total">
    <span><b>Total Estimated</b></span><span><b>₹{total:,.0f}</b></span>
  </div>{savings_html}</div>""")

    # ── Itinerary ──
    if itin:
        days_data = itin.get("days", [])
        day_html = ""
        for day in days_data:
            day_html += f'<div class="day-header">Day {day.get("day","?")} — {day.get("date","")}</div>'
            activities = day.get("activities", [])
            if isinstance(activities, list):
                for act in activities:
                    if isinstance(act, dict):
                        day_html += (f'<div style="color:#d1d5db;font-size:.88rem;padding:2px 8px">'
                                     f'⏰ {act.get("time","")}&nbsp; '
                                     f'<b>{act.get("activity","")}</b>'
                                     f'{" — " + act.get("notes","") if act.get("notes") else ""}'
                                     f'</div>')
                    else:
                        day_html += f'<div style="color:#d1d5db;font-size:.88rem;padding:2px 8px">• {act}</div>'
            elif isinstance(activities, str):
                day_html += f'<div style="color:#d1d5db;font-size:.88rem;padding:2px 8px">{activities}</div>'
        if day_html:
            parts.append(f'<div class="result-box"><h3>📅 Day-wise Itinerary</h3>{day_html}</div>')

    # ── Review status ──
    if review:
        approved = review.get("approved", False)
        conflicts = review.get("conflicts", [])
        icon = "✅" if approved else "⚠️"
        color = "pill-green" if approved else "pill-red"
        label = "Approved" if approved else "Needs Revision"
        conflict_html = "".join(
            f'<span class="pill pill-red">⚠️ {c}</span>' for c in conflicts
        )
        parts.append(f"""<div class="result-box">
  <h3>{icon} Review Status</h3>
  <span class="pill {color}">{label}</span>
  {conflict_html}
</div>""")

    if parts:
        results_placeholder.markdown("".join(parts), unsafe_allow_html=True)
    else:
        results_placeholder.markdown(
            '<div class="result-box"><p style="color:#6b7280">Processing...</p></div>',
            unsafe_allow_html=True)

# ── Main: run pipeline when button clicked ────────────────────────────────────
if go_button:
    # Validate inputs
    if not source.strip():
        st.error("Please enter a source city.")
        st.stop()
    if not destination.strip():
        st.error("Please enter a destination.")
        st.stop()
    if end_date <= start_date:
        st.error("End date must be after start date.")
        st.stop()

    # Build the natural-language query
    nights = (end_date - start_date).days
    food_str = ", ".join(food_pref) if food_pref else "any food"
    interests_str = ", ".join(interests) if interests else "general sightseeing"
    luxury_str = "luxury experience" if luxury_flag else "value for money"

    user_query = (
        f"Plan a {nights}-day trip to {destination} from {source} for {travelers} "
        f"{'person' if travelers == 1 else 'people'} ({travel_type.lower()} trip). "
        f"Budget: ₹{budget:,}. "
        f"Start date: {start_date.strftime('%d %B %Y')}, End date: {end_date.strftime('%d %B %Y')}. "
        f"Hotel preference: {hotel_pref}. Food: {food_str}. "
        f"Transport: {transport_pref}. Interests: {interests_str}. "
        f"Looking for {luxury_str}."
    )

    st.markdown(f"""
    <div style="background:#1e3a5f;border-radius:10px;padding:.8rem 1.2rem;
                color:#93c5fd;font-size:.9rem;margin-bottom:1rem;">
      <b>📝 Query sent to agents:</b><br>{user_query}
    </div>""", unsafe_allow_html=True)

    # Initialise agent status display
    statuses = {k: "waiting" for k in AGENT_META}
    render_agent_panel(statuses)
    results_placeholder.markdown(
        '<div class="result-box"><p style="color:#6b7280">Agents are working on your plan…</p></div>',
        unsafe_allow_html=True)

    # ── Import trip_planner ──
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        from trip_planner import build_graph, TripState
        from langchain_core.messages import HumanMessage
    except ImportError as e:
        st.error(f"Could not import trip_planner.py: {e}")
        st.stop()
    except SystemExit:
        st.error("OPENAI_API_KEY is missing in your .env file.")
        st.stop()

    # Build graph
    try:
        graph = build_graph()
    except Exception as e:
        st.error(f"Failed to build graph: {e}")
        st.stop()

    # ── Initial state ──
    initial_state: TripState = {
        "messages": [HumanMessage(content=user_query)],
        "user_profile": {},
        "trip_preferences": {},
        "weather_data": {},
        "hotel_data": {},
        "transport_data": {},
        "places_data": {},
        "budget_summary": {},
        "itinerary": {},
        "review_status": {},
        "pdf_path": "",
        "orchestrator_decision": "",
        "retry_count": {},
        "current_agent": "",
        "errors": [],
    }

    # ── Stream graph ──
    latest_state = dict(initial_state)
    pdf_path = ""
    errors = []

    try:
        for chunk in graph.stream(initial_state, config={"recursion_limit": 60}):
            for node_name, node_state in chunk.items():
                # Mark previous running → done
                for k in statuses:
                    if statuses[k] == "running":
                        statuses[k] = "done"

                # Mark current node
                if node_name in statuses:
                    statuses[node_name] = "running"
                render_agent_panel(statuses)

                # Merge state
                if isinstance(node_state, dict):
                    for key, val in node_state.items():
                        if val or key not in latest_state:
                            latest_state[key] = val

                # Show incremental results
                render_results(latest_state)

                # Collect PDF path
                if node_name == "pdf_generator_agent":
                    pdf_path = node_state.get("pdf_path", "")

                # Brief pause so the UI updates are visible
                time.sleep(0.15)

                # Mark done
                if node_name in statuses:
                    statuses[node_name] = "done"
                render_agent_panel(statuses)

    except Exception as e:
        errors.append(str(e))
        for k in statuses:
            if statuses[k] == "running":
                statuses[k] = "error"
        render_agent_panel(statuses)
        st.error(f"Pipeline error: {e}")

    # ── Final render ──
    render_results(latest_state)

    # ── PDF download button ──
    if pdf_path and not pdf_path.startswith("ERROR") and pdf_path != "PDF_SKIPPED":
        pdf_file = Path(pdf_path)
        if pdf_file.exists():
            with open(pdf_file, "rb") as f:
                pdf_bytes = f.read()
            pdf_placeholder.download_button(
                label="📥 Download Trip Report PDF",
                data=pdf_bytes,
                file_name=pdf_file.name,
                mime="application/pdf",
                use_container_width=True,
            )
        else:
            pdf_placeholder.info(f"PDF saved at: `{pdf_path}`")
    elif pdf_path == "PDF_SKIPPED":
        pdf_placeholder.warning("PDF generation skipped (ReportLab not installed). "
                                 "Run: `pip install reportlab`")
    elif pdf_path.startswith("ERROR"):
        pdf_placeholder.error(f"PDF failed: {pdf_path}")

    if errors:
        with st.expander("⚠️ Errors"):
            for e in errors:
                st.code(e)

# ── Empty state ───────────────────────────────────────────────────────────────
else:
    with right_col:
        results_placeholder.markdown("""
<div class="result-box" style="text-align:center;padding:3rem 2rem;">
  <div style="font-size:4rem">✈️</div>
  <h3 style="color:#a8b2d8">Fill in the form and hit <b style="color:#e94560">Plan My Trip!</b></h3>
  <p style="color:#6b7280">
    The AI will coordinate 12 specialized agents to build your complete trip plan,
    day-wise itinerary, and a downloadable PDF report.
  </p>
</div>""", unsafe_allow_html=True)

    with left_col:
        init_statuses = {k: "waiting" for k in AGENT_META}
        render_agent_panel(init_statuses)
