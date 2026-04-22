"""
Streamlit frontend for NL Dashboard.

Run with:
    streamlit run frontend/app.py
"""

import streamlit as st
import requests
import plotly.express as px
import pandas as pd

API_URL = "http://localhost:8000"


# ── Widget renderer ────────────────────────────────────────────────────
# Defined FIRST — Streamlit executes top-to-bottom on every run,
# so functions must be defined before they are called.
def _render_widget(widget: dict):
    w_type  = widget.get("type", "")
    title   = widget.get("title", "")
    w_data  = widget.get("data", [])
    mapping = widget.get("mapping", {})

    if w_type == "kpi":
        kpi_val = widget.get("value", "—")
        # Safety: if the raw DB string leaked through, clean it up client-side
        if isinstance(kpi_val, str) and ("Decimal" in kpi_val or "[(" in kpi_val):
            import re as _re
            nums = _re.findall(r"[\d.]+", kpi_val)
            kpi_val = "{:,.0f}".format(float(nums[0])) if nums else kpi_val
        st.metric(label=title, value=kpi_val)

    elif w_type == "bar_chart":
        df   = pd.DataFrame(w_data)
        x, y = mapping.get("x"), mapping.get("y")
        if x and y and x in df.columns and y in df.columns:
            fig = px.bar(df, x=x, y=y, title=title, text_auto=True)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning(f"Bar chart: columns '{x}'/'{y}' not found in result.")
            st.dataframe(df)

    elif w_type == "line_chart":
        df   = pd.DataFrame(w_data)
        x, y = mapping.get("x"), mapping.get("y")
        if x and y and x in df.columns and y in df.columns:
            fig = px.line(df, x=x, y=y, title=title, markers=True)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning(f"Line chart: columns '{x}'/'{y}' not found in result.")
            st.dataframe(df)

    elif w_type == "insight_card":
        st.subheader(title)
        for point in w_data:
            st.markdown(f"- {point}")

    elif w_type == "table":
        st.subheader(title)
        st.dataframe(pd.DataFrame(w_data), use_container_width=True)

    else:
        st.subheader(title or w_type)
        st.json(widget)


# ── Page setup ─────────────────────────────────────────────────────────
st.set_page_config(page_title="NL Dashboard", layout="wide")
st.title("Natural Language Dashboard")


# ── Sidebar — DB + LLM configuration ──────────────────────────────────
with st.sidebar:
    st.header("Configuration")

    try:
        cfg = requests.get(f"{API_URL}/config", timeout=5).json()
        st.success("API connected")
        st.caption(
            f"DB: `{cfg.get('db_dialect', '?')}`  |  "
            f"LLM: `{cfg.get('llm_provider', '?')}`"
        )
    except Exception:
        st.error("Cannot reach API at http://localhost:8000")
        cfg = {}

    st.divider()

    st.subheader("Database")
    st.caption("Supports SQLite, PostgreSQL, MySQL, MSSQL")
    db_url = st.text_input(
        "Connection URL",
        placeholder="postgresql://user:pass@host:5432/dbname",
        help=(
            "SQLite:     sqlite:///./mydb.db\n"
            "PostgreSQL: postgresql://user:pass@host:5432/dbname\n"
            "MySQL:      mysql+pymysql://user:pass@host/dbname"
        ),
    )

    st.subheader("LLM Provider")
    provider = st.selectbox(
        "Provider",
        options=["(keep current)", "gemini", "openai", "anthropic", "ollama"],
    )

    model_override = st.text_input(
        "Model name (optional)",
        placeholder="Leave blank for provider default",
        help=(
            "Gemini:    models/gemini-2.0-flash\n"
            "OpenAI:    gpt-4o  /  gpt-4-turbo\n"
            "Anthropic: claude-sonnet-4-6\n"
            "Ollama:    llama3  /  mistral"
        ),
    )

    if st.button("Apply configuration", type="primary"):
        payload = {}
        if db_url.strip():
            payload["db_url"] = db_url.strip()
        if provider != "(keep current)":
            payload["provider"] = provider
        if model_override.strip():
            payload["model"] = model_override.strip()

        if not payload:
            st.warning("Nothing to change — fill in at least one field.")
        else:
            with st.spinner("Applying..."):
                try:
                    resp = requests.post(
                        f"{API_URL}/config", json=payload, timeout=15
                    )
                    if resp.status_code == 200:
                        st.success(resp.json().get("message", "Updated"))
                        st.rerun()
                    else:
                        st.error(
                            f"Error {resp.status_code}: "
                            f"{resp.json().get('detail', resp.text)}"
                        )
                except Exception as e:
                    st.error(f"Could not reach API: {e}")

    st.divider()
    st.caption("Restart the API to revert to `.env` defaults.")


# ── Main — question mode (existing) ───────────────────────────────────
st.caption("Ask a question about your database in plain English.")

question = st.text_input(
    label="Your question",
    placeholder="e.g. Show me total revenue by region",
)

if st.button("Run Question", type="primary") and question.strip():
    with st.spinner("Generating SQL and insights..."):
        try:
            res  = requests.post(
                f"{API_URL}/query",
                json={"question": question},
                timeout=60,
            )
            data = res.json()
        except Exception as e:
            st.error(f"Could not reach the API: {e}")
            st.stop()

    if "error" in data:
        st.error(data["error"])
        if "sql" in data:
            st.code(data["sql"], language="sql")
        st.stop()

    with st.expander("Generated SQL", expanded=False):
        st.code(data.get("sql", ""), language="sql")

    widgets = data.get("dashboard", {}).get("widgets", [])
    if not widgets:
        st.warning("No widgets returned.")
        st.json(data)
    else:
        for widget in widgets:
            _render_widget(widget)


# ── Main — plug-and-play auto dashboard mode ─────────────────────────
st.divider()
st.subheader("Auto Generate Dashboard")
st.caption("Generate a full multi-widget dashboard from schema with no manual query.")

objective = st.text_input(
    label="Dashboard objective",
    value="Generate a weekly operations dashboard with KPI, trend, breakdown, and detail table",
)

if st.button("Auto Generate Dashboard"):
    with st.spinner("Generating dashboard from schema..."):
        try:
            res = requests.post(
                f"{API_URL}/dashboard/generate",
                json={"objective": objective.strip()},
                timeout=120,
            )
            data = res.json()
        except Exception as e:
            st.error(f"Could not reach the API: {e}")
            st.stop()

    if "error" in data:
        st.error(data["error"])
        st.json(data)
        st.stop()

    stats = data.get("stats", {})
    if stats:
        st.caption(
            "Widgets executed: "
            f"{stats.get('widgets_executed', 0)} / {stats.get('widgets_requested', 0)}"
        )

    if data.get("assumptions"):
        with st.expander("Assumptions", expanded=False):
            for item in data.get("assumptions", []):
                st.markdown(f"- {item}")

    if data.get("risks"):
        with st.expander("Risks", expanded=False):
            for item in data.get("risks", []):
                st.markdown(f"- {item}")

    widgets = data.get("dashboard", {}).get("widgets", [])
    if not widgets:
        st.warning("No widgets returned.")
        st.json(data)
    else:
        for widget in widgets:
            if widget.get("sql"):
                with st.expander(f"SQL - {widget.get('title', 'Widget')}", expanded=False):
                    st.code(widget.get("sql", ""), language="sql")
            _render_widget(widget)

    if data.get("nextPrompts"):
        st.subheader("Suggested follow-up prompts")
        for item in data.get("nextPrompts", []):
            st.markdown(f"- {item}")