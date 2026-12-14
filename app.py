from __future__ import annotations

import html

import numpy as np
import pandas as pd
import streamlit as st

from dashboard.pkm_engine import (
    CODE,
    COLD,
    EXAMPLE_TITLES,
    SCHEME_DESCRIPTIONS,
    TARGET,
    PKMEngine,
    TitleEvaluator,
    clean_title,
    select_queue,
    signature,
)
from dashboard.ui_components import (
    render_gain_curve_chart,
    render_grouped_bar_chart,
    render_hbar_chart,
    render_html_table,
    render_line_chart,
)

st.set_page_config(
    page_title="PKMGraph · PIMNAS Analytics & Title Evaluator",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# dashboard icons
SVG_GRAPH = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#1E40AF" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/>'
    '<line x1="8.2" y1="7.2" x2="15.8" y2="6.3"/><line x1="7.2" y1="8.2" x2="10.8" y2="15.8"/>'
    '<line x1="16.8" y1="8.2" x2="13.2" y2="15.8"/></svg>'
)

# page styles

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Crimson+Pro:wght@600;700&family=Fira+Code:wght@400;500;600&display=swap');

:root {
    color-scheme: light !important;
    --primary-color: #1E40AF;
    --background-color: #FFFFFF;
    --secondary-background-color: #F8FAFC;
    --text-color: #0F172A;
    --pkm-primary: #1E40AF;
    --pkm-navy: #1E3A8A;
    --pkm-cobalt: #2563EB;
    --pkm-sky: #EFF6FF;
    --pkm-tint-border: #BFDBFE;
    --pkm-bg: #FFFFFF;
    --pkm-surface: #F8FAFC;
    --pkm-ink: #0F172A;
    --pkm-muted: #475569;
    --pkm-border: #CBD5E1;
}


html, body, .stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stHeader"],
[data-testid="stToolbar"],
section.main {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    font-family: "Atkinson Hyperlegible", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1360px !important;
}


.stApp p, .stApp li, .stApp label, .stApp span,
[data-testid="stMarkdownContainer"] p,
[data-testid="stCaptionContainer"],
[data-testid="stWidgetLabel"] p {
    color: #0F172A;
}

[data-testid="stCaptionContainer"] p {
    color: #475569 !important;
}


.pkm-masthead {
    background: #FFFFFF !important;
    border-top: 4px solid #1E40AF;
    border-bottom: 1px solid #DBEAFE;
    padding: 1rem 0 1.05rem 0;
    margin-bottom: 1.15rem;
}
.pkm-eyebrow {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.75rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    font-weight: 700;
    color: #1E40AF !important;
    margin-bottom: 0.3rem;
}
.pkm-masthead h1.pkm-title {
    font-family: "Crimson Pro", Georgia, serif !important;
    font-size: 2.15rem !important;
    font-weight: 700 !important;
    line-height: 1.15 !important;
    color: #0F172A !important;
    margin: 0 0 0.3rem 0 !important;
    padding: 0 !important;
}
.pkm-masthead p.pkm-subtitle {
    font-size: 0.96rem !important;
    color: #334155 !important;
    margin: 0 !important;
    line-height: 1.48 !important;
}
.pkm-meta-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 0.65rem;
    margin-top: 0.75rem;
    font-family: "Fira Code", monospace;
    font-size: 0.77rem;
}
.pkm-meta-item {
    background: #EFF6FF !important;
    color: #1E3A8A !important;
    border: 1px solid #BFDBFE;
    padding: 0.22rem 0.6rem;
    border-radius: 4px;
    font-weight: 500;
}


.stApp h2, .stApp h3, .stApp h4,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 {
    font-family: "Crimson Pro", Georgia, serif !important;
    color: #1E3A8A !important;
    letter-spacing: -0.01em;
}


.kpi-card {
    background: #FFFFFF !important;
    border: 1px solid #DBEAFE;
    border-left: 4px solid #1E40AF;
    border-radius: 6px;
    padding: 0.85rem 1rem;
    height: 100%;
}
.kpi-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #475569 !important;
    font-weight: 700;
    margin-bottom: 0.25rem;
}
.kpi-val {
    font-family: "Fira Code", monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.48rem;
    font-weight: 600;
    color: #1E3A8A !important;
    line-height: 1.2;
}
.kpi-sub {
    font-size: 0.81rem;
    color: #475569 !important;
    margin-top: 0.28rem;
    line-height: 1.35;
}


.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem;
    border-bottom: 2px solid #DBEAFE !important;
    background: #FFFFFF !important;
}
.stTabs [data-baseweb="tab"] {
    font-size: 0.96rem !important;
    font-weight: 700 !important;
    color: #475569 !important;
    background: #F8FAFC !important;
    border: 1px solid #CBD5E1 !important;
    border-bottom: none !important;
    border-radius: 6px 6px 0 0 !important;
    padding: 0.6rem 1.25rem !important;
    transition: background-color 150ms ease, color 150ms ease;
}
.stTabs [data-baseweb="tab"]:hover {
    color: #1E40AF !important;
    background: #EFF6FF !important;
}
.stTabs [aria-selected="true"] {
    background: #1E40AF !important;
    color: #FFFFFF !important;
    border-color: #1E40AF !important;
}
.stTabs [aria-selected="true"] p,
.stTabs [aria-selected="true"] span {
    color: #FFFFFF !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background-color: #1E40AF !important;
}


div[data-testid="stRadio"] div[role="radiogroup"] label,
div[data-testid="stRadio"] label[data-baseweb="radio"] {
    color: #0F172A !important;
}
div[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
    background-color: #CBD5E1 !important;
    border: 1.5px solid #94A3B8 !important;
}
div[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child > div {
    background-color: #FFFFFF !important;
}
div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) > div:first-child {
    background-color: #1E40AF !important;
    border-color: #1E40AF !important;
}
div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) > div:first-child > div {
    background-color: #FFFFFF !important;
}
div[data-testid="stRadio"] label[data-baseweb="radio"]:hover > div:first-child {
    border-color: #1E40AF !important;
}


[data-testid="stSlider"] [role="slider"] {
    background-color: #1E40AF !important;
    border: 2px solid #FFFFFF !important;
    box-shadow: 0 1px 4px rgba(30, 58, 138, 0.4) !important;
}
[data-testid="stSlider"] [role="slider"]:focus,
[data-testid="stSlider"] [role="slider"]:focus-visible {
    box-shadow: 0 0 0 0.22rem rgba(30, 64, 175, 0.3) !important;
}
[data-testid="stSlider"] [data-testid="stSliderThumbValue"] {
    color: #1E40AF !important;
    font-family: "Fira Code", monospace;
    font-weight: 700 !important;
}
[data-testid="stSlider"] [data-baseweb="slider"] > div > div > div:nth-child(2),
[data-testid="stSlider"] [data-baseweb="slider"] div:has(> [role="slider"]) + div {
    background: #60A5FA !important;
    height: 4px !important;
    border-radius: 999px !important;
}
[data-testid="stSlider"] [data-testid="stTickBarMin"],
[data-testid="stSlider"] [data-testid="stTickBarMax"] {
    color: #475569 !important;
}


[data-baseweb="input"] > div,
[data-baseweb="textarea"] > div,
[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border-color: #CBD5E1 !important;
}
[data-baseweb="input"]:focus-within > div,
[data-baseweb="textarea"]:focus-within > div,
[data-baseweb="select"]:focus-within > div {
    border-color: #1E40AF !important;
    box-shadow: 0 0 0 1px #1E40AF !important;
}
[data-baseweb="popover"],
[data-baseweb="menu"],
ul[role="listbox"] {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border: 1px solid #CBD5E1 !important;
}
ul[role="listbox"] li,
[data-baseweb="menu"] li {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
}
ul[role="listbox"] li:hover,
ul[role="listbox"] li[aria-selected="true"],
[data-baseweb="menu"] li:hover {
    background-color: #EFF6FF !important;
    color: #1E3A8A !important;
}
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea,
[data-baseweb="select"] span,
[data-baseweb="select"] div {
    color: #0F172A !important;
}
[data-baseweb="tag"] {
    background-color: #EFF6FF !important;
    border: 1px solid #BFDBFE !important;
    color: #1E3A8A !important;
}
[data-baseweb="tag"] span {
    color: #1E3A8A !important;
}


button[kind="primary"],
[data-testid="stFormSubmitButton"] button {
    background-color: #1E40AF !important;
    border-color: #1E40AF !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
}
button[kind="primary"] p,
[data-testid="stFormSubmitButton"] button p {
    color: #FFFFFF !important;
}
button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] button:hover {
    background-color: #1E3A8A !important;
    border-color: #1E3A8A !important;
}
button[kind="secondary"],
[data-testid="stDownloadButton"] button {
    background-color: #FFFFFF !important;
    border: 1px solid #BFDBFE !important;
    color: #1E40AF !important;
    font-weight: 600 !important;
}
button[kind="secondary"] p,
[data-testid="stDownloadButton"] button p {
    color: #1E40AF !important;
}
button[kind="secondary"]:hover,
[data-testid="stDownloadButton"] button:hover {
    background-color: #EFF6FF !important;
    border-color: #1E40AF !important;
}


[data-testid="stMetric"] {
    background: #F8FAFC !important;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 0.7rem 0.85rem;
}
[data-testid="stMetricLabel"] p {
    color: #475569 !important;
    font-weight: 700 !important;
    font-size: 0.78rem !important;
}
[data-testid="stMetricValue"] {
    color: #1E3A8A !important;
    font-family: "Fira Code", monospace;
    font-variant-numeric: tabular-nums;
}
[data-testid="stMetricDelta"] {
    color: #1E40AF !important;
}
[data-testid="stMetricDelta"] svg {
    fill: #1E40AF !important;
}


[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 6px !important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {
    color: #1E3A8A !important;
    font-weight: 700 !important;
}


.pill-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    margin: 0.35rem 0 0.7rem 0;
}
.pill {
    display: inline-block;
    padding: 0.22rem 0.6rem;
    border-radius: 4px;
    font-size: 0.79rem;
    font-weight: 600;
    line-height: 1.3;
}
.pill-domain  { background: #EFF6FF; color: #1E3A8A; border: 1px solid #BFDBFE; }
.pill-method  { background: #FFFFFF; color: #1E40AF; border: 1px solid #2563EB; }
.pill-pos     { background: #EFF6FF; color: #1E40AF; border: 1px solid #93C5FD; font-family: "Fira Code", monospace; }
.pill-neg     { background: #F8FAFC; color: #334155; border: 1px solid #CBD5E1; font-family: "Fira Code", monospace; }
.pill-neutral { background: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; }

button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {
    outline: 2px solid #1E40AF !important;
    outline-offset: 2px !important;
}


.pkm-table-wrap {
    background-color: #FFFFFF !important;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    overflow-x: auto;
    margin-bottom: 0.55rem;
}
.pkm-table {
    width: 100%;
    border-collapse: collapse;
    background-color: #FFFFFF !important;
    font-size: 0.85rem;
    line-height: 1.42;
}
.pkm-table thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    background-color: #1E3A8A !important;
    color: #FFFFFF !important;
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.045em;
    text-transform: uppercase;
    padding: 0.62rem 0.72rem;
    border-bottom: 2px solid #1E40AF;
    white-space: nowrap;
}
.pkm-table tbody tr {
    background-color: #FFFFFF !important;
}
.pkm-table tbody tr:hover td.pkm-td {
    background-color: #F8FAFC !important;
}
.pkm-table tbody td.pkm-td {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    padding: 0.52rem 0.72rem;
    border-bottom: 1px solid #E2E8F0;
    vertical-align: middle;
}
.pkm-table tbody td.pkm-td-wrap {
    white-space: normal;
    word-break: break-word;
    min-width: 220px;
}
.pkm-table tbody td.pkm-td-bold {
    font-weight: 700;
    color: #1E3A8A !important;
}
.pkm-table tbody td.pkm-td-empty {
    background-color: #FFFFFF !important;
    color: #475569 !important;
    text-align: center;
    padding: 1.2rem;
}
.pkm-num {
    font-family: "Fira Code", monospace;
    font-variant-numeric: tabular-nums;
    color: #0F172A !important;
}
.pkm-muted {
    color: #64748B !important;
}
.pkm-prog-wrap {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    min-width: 118px;
}
.pkm-prog-track {
    flex: 1;
    height: 8px;
    background-color: #DBEAFE !important;
    border-radius: 999px;
    overflow: hidden;
}
.pkm-prog-fill {
    height: 100%;
    background-color: #1E40AF !important;
    border-radius: 999px;
}
.pkm-prog-num {
    font-family: "Fira Code", monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.79rem;
    font-weight: 600;
    color: #1E3A8A !important;
    min-width: 44px;
    text-align: right;
}
.pkm-badge {
    display: inline-block;
    padding: 0.14rem 0.5rem;
    border-radius: 4px;
    font-size: 0.75rem;
    font-weight: 600;
    white-space: nowrap;
}
.pkm-badge-hi {
    background-color: #EFF6FF !important;
    color: #1E3A8A !important;
    border: 1px solid #93C5FD;
}
.pkm-badge-lo {
    background-color: #F8FAFC !important;
    color: #475569 !important;
    border: 1px solid #CBD5E1;
}


.pkm-chart-card {
    background-color: #FFFFFF !important;
    border: 1px solid #DBEAFE;
    border-radius: 6px;
    padding: 0.85rem 1rem 0.65rem 1rem;
    margin-bottom: 0.65rem;
}
.pkm-chart-title {
    font-family: "Crimson Pro", Georgia, serif;
    font-size: 1.08rem;
    font-weight: 700;
    color: #1E3A8A !important;
    margin-bottom: 0.15rem;
}
.pkm-chart-sub {
    font-size: 0.81rem;
    color: #475569 !important;
    margin-bottom: 0.45rem;
}
.pkm-chart-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 0.9rem;
    margin-bottom: 0.45rem;
    font-size: 0.79rem;
    color: #0F172A !important;
}
.pkm-chart-legend span {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    color: #0F172A !important;
}
.pkm-chart-legend i {
    display: inline-block;
    width: 11px;
    height: 11px;
    border-radius: 2px;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# shared components


def render_kpi_card(label: str, value: str, sub: str, accent: str = "#1E40AF") -> None:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color:{accent};">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-val">{html.escape(value)}</div>
            <div class="kpi-sub">{html.escape(sub)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource(show_spinner="Checking projects and model outputs…", max_entries=2)
def get_engine(version):
    return PKMEngine()


@st.cache_resource(show_spinner="Preparing title diagnostics…", max_entries=2)
def get_evaluator(version, _engine):
    return TitleEvaluator(_engine)


def download(frame, label, name):
    st.download_button(label, frame.to_csv(index=False).encode("utf-8-sig"), name + ".csv", "text/csv")


def table(frame, formats=None, highlight=None, height=440):
    formats = formats or {}
    columns = []
    for key in frame:
        col = {"key": key, "label": key}
        if key in formats:
            col.update(kind="number", fmt=formats[key], align="right")
        elif key in ("Title", "Official theme", "Selected keywords"):
            col.update(kind="wrap", width="330px")
        elif key in ("Institution", "Suggested domains", "Suggested methods", "Priority theme", "Model"):
            col.update(kind="wrap", width="170px")
        elif key in ("Status", "Review"):
            col.update(kind="badge")
        columns.append(col)
    render_html_table(frame, columns, max_height_px=height, highlight_row_fn=highlight)


def page(frame, key):
    if len(frame) <= 50:
        return frame
    block = st.selectbox(
        "Rows",
        range(0, len(frame), 50),
        key=key,
        format_func=lambda n: f"{n + 1}–{min(n + 50, len(frame))} of {len(frame):,}",
    )
    return frame.iloc[block : block + 50]


def search(frame, query, schemes):
    matched = frame
    if schemes:
        matched = matched[matched.scheme.isin(schemes)]
    if query.strip():
        mask = (
            matched[["project_id", "funding_title", "Institution", "Domains", "Methods", "Priority theme"]]
            .fillna("")
            .apply(lambda col: col.str.contains(query.strip(), case=False, regex=False))
        )
        matched = matched[mask.any(axis=1)]
    return matched


# review simulator


def review(eng):
    st.subheader("Review queue")
    st.caption(
        "Choose a ranking and a review budget. Outcomes are shown retrospectively for funded projects."
    )
    a, b, c = st.columns([1.2, 1.3, 1.2])
    model = a.selectbox("Ranking model", eng.models)
    k = b.slider("Review budget", 1, len(eng.org), eng.k)
    strategy = c.selectbox("Allocation", ["Global ranking", "Minimum campuses", "Proportional by scheme"])
    minimum = 0
    if strategy == "Minimum campuses":
        limit = min(eng.org[CODE].nunique(), k)
        minimum = st.number_input(
            "Minimum number of campuses", 0, int(limit), min(round(0.2 * k), int(limit))
        )
        st.caption(
            "Reserve the highest-ranked project at each of the first distinct campuses, then fill by score."
        )
    elif strategy == "Proportional by scheme":
        st.caption(
            "Exploratory allocation by cohort size, using the largest remainder method for unused slots."
        )
    df = eng.org
    order, selected = select_queue(df, model, k, strategy, minimum)
    baseline, prior = select_queue(df, "Campus history", k, strategy, minimum)
    target = df[TARGET].to_numpy()
    hits, hist = int(target[selected].sum()), int(target[prior].sum())
    gained = selected & ~prior & (target == 1)
    lost = prior & ~selected & (target == 1)
    a, b, c, d, e = st.columns(5)
    a.metric("Finalists covered", f"{hits} / {target.sum()}", f"{hits - hist:+d} vs campus history")
    b.metric("Precision@K", f"{hits / k:.1%}")
    c.metric("Recall@K", f"{hits / target.sum():.1%}")
    d.metric("Campuses", int(df.loc[selected, CODE].nunique()))
    e.metric("Recovered / displaced", f"{gained.sum()} / {lost.sum()}")
    if strategy == "Global ranking":
        ks = np.arange(1, len(df) + 1)
        render_gain_curve_chart(
            ks,
            target[order].cumsum(),
            target[baseline].cumsum(),
            ks * target.mean(),
            model_label=model,
            top_k=k,
            hits_at_k=hits,
        )
    else:
        rows = (
            df.assign(Selected=selected, Covered=selected * target)
            .groupby("scheme")[["Selected", "Covered"]]
            .sum()
        )
        render_grouped_bar_chart(
            rows.index,
            [
                ("Selected", rows.Selected.tolist(), "#93C5FD"),
                ("Finalists", rows.Covered.tolist(), "#1E40AF"),
            ],
            title="Review allocation by scheme",
            subtitle=f"{model} · {strategy}",
        )
    st.markdown("#### Project list")
    a, b, c = st.columns([1.4, 1, 1.2])
    query = a.text_input("Search title, campus or ID", key="queue_search")
    schemes = b.multiselect("Filter scheme", eng.schemes, key="queue_schemes")
    views = {
        "Selected projects": selected,
        "All projects": np.ones(len(df), dtype=bool),
        "Recovered finalists": gained,
        "Displaced finalists": lost,
    }
    view = c.selectbox("Show", list(views))
    queue = df[
        [
            "project_id",
            "scheme",
            "Institution",
            "funding_title",
            "Suggested domains",
            "Suggested methods",
            "Domains",
            "Methods",
            "Priority theme",
            "Review",
        ]
    ].copy()
    queue["Rank"] = np.argsort(order) + 1
    queue["Score"] = df[model + " score"]
    queue["Probability"] = df[model + " probability"]
    queue["Selected"] = selected
    queue["Status"] = np.where(target, "Qualified", "Funded only")
    queue["Model"] = model
    queue["Allocation"] = strategy
    queue["Budget"] = k
    queue["Campus minimum"] = minimum
    queue = search(queue.loc[views[view]], query, schemes).sort_values("Rank")
    queue = queue.rename(columns={"scheme": "Scheme", "funding_title": "Title"})
    st.caption(
        f"{len(queue):,} matching projects · Rank uses the raw model score. Probability is displayed separately."
    )
    cols = ["Rank", "Scheme", "Institution", "Title", "Score", "Probability", "Selected", "Status"]
    table(page(queue[cols], "queue_page"), {"Probability": "{:.2%}", "Score": "{:.4f}"})
    download(queue, "Download filtered queue", f"pkmgraph_{eng.year}_queue_{k}")


# planning scenarios


def planning(eng):
    st.subheader("Cohort trends and scheme planning")
    cohort, plan, reach = eng.cohorts, eng.plan, eng.reach
    expected = plan.Expected.sum()
    observed = int(plan.Observed.sum())
    a, b, c = st.columns(3)
    a.metric("Projected finalists", f"{expected:.1f}")
    b.metric("Observed finalists", observed)
    c.metric("Observed minus projected", f"{observed - expected:+.1f}")
    a, b = st.columns(2)
    with a:
        render_grouped_bar_chart(
            cohort.Year.astype(str).tolist(),
            [
                ("Projects", cohort.Projects.tolist(), "#93C5FD"),
                ("Finalists", cohort.Finalists.tolist(), "#1E40AF"),
            ],
            title="Funded projects and finalists",
            subtitle="Official annual cohorts",
        )
    with b:
        render_grouped_bar_chart(
            plan.scheme.tolist(),
            [
                ("Projected", plan.Expected.tolist(), "#93C5FD"),
                ("Observed", plan.Observed.tolist(), "#1E40AF"),
            ],
            title="Finalists by scheme",
            subtitle=f"{eng.year} · {eng.leader}",
            val_fmt="{:.1f}",
        )
    with st.expander("Annual cohort details"):
        table(cohort, {"Prevalence": "{:.2%}"})
    st.caption(
        "Each projection sums the model probabilities for that scheme. The residual is observed minus expected."
    )
    table(plan.rename(columns={"scheme": "Scheme"}), {"Expected": "{:.2f}", "Residual": "{:+.2f}"})
    st.subheader("Campus coverage")
    st.caption(
        f"{eng.leader} · {eng.k} reviews · Minimum is the campus target. Campuses is the achieved count."
    )
    a, b = st.columns([1, 1.2])
    with a:
        render_line_chart(
            reach,
            x_col="Minimum",
            y_col="Finalists",
            title="Finalists reached by campus target",
            x_label="Minimum campuses",
            y_label="Finalists covered",
        )
    with b:
        table(reach)
    download(reach, "Download campus scenarios", "pkmgraph_campus_scenarios")


# model comparison


def benchmark(eng):
    st.subheader(f"Model comparison · {eng.year}")
    st.caption(
        f"{eng.leader} has the highest average precision on this cohort. Model selection, ablation and simulations use the same projects."
    )
    results = eng.results.copy()
    a, b = st.columns([1, 1.2])
    with a:
        render_hbar_chart(
            results,
            label_col="Model",
            value_col="AP",
            title="Average precision",
            subtitle="Zoomed scale · darker bar marks the highest AP",
            x_label="Average precision",
            x_min=max(0, results.AP.min() - 0.025),
            x_max=results.AP.max() + 0.02,
            highlight_label=eng.leader,
            left_margin=195,
        )
    with b:
        cols = ["Rank", "Model", "AP", "ROC-AUC", "Hits", "P@K", "R@K", "NDCG@K"]
        summary = results[cols].rename(columns=lambda x: x.replace("@K", f"@{eng.k}"))
        table(
            summary,
            {x: "{:.4f}" for x in summary.columns[2:] if x != "Hits"},
            highlight=lambda row: row.Model == eng.leader,
            height=800,
        )
    pair = eng.comparison
    diff = pair["Graph AP"] - pair["Control AP"]
    st.info(
        f"{pair['Graph model']} versus {pair['Control model']} · AP difference {diff:+.4f} · "
        f"95% paired campus bootstrap interval [{pair.Lower:+.4f}, {pair.Upper:+.4f}] over {int(pair.Resamples):,} resamples. "
        + (
            "The interval includes zero."
            if pair.Lower <= 0 <= pair.Upper
            else "The interval excludes zero."
        )
    )
    st.markdown("#### Component ablation")
    table(eng.ablation, {x: "{:.4f}" for x in ["AP", "AP loss", "Lower", "Upper", "ROC-AUC"]})
    st.caption(
        "AP loss is the full model’s AP minus the AP for each condition. Lower and Upper bound the paired interval."
    )
    with st.expander("Full evaluation metrics"):
        st.dataframe(results, hide_index=True, width="stretch")
    download(results, "Download all model metrics", "pkmgraph_final_results")


# reviewer profiles


def routing(eng):
    st.subheader("Reviewer demand and portfolio")
    df = eng.org
    domains, methods = df["Suggested domains"].notna(), df["Suggested methods"].notna()
    for container, label, mask in zip(
        st.columns(4),
        ["Domain assigned", "Method assigned", "Both assigned", "Neither assigned"],
        [domains, methods, domains & methods, ~domains & ~methods],
    ):
        container.metric(label, f"{mask.sum():,} / {len(df):,}")
    st.caption(
        "A project can have multiple tags. Coverage measures the availability of suggestions, not reviewer accuracy."
    )
    for container, axis in zip(st.columns(2), ["Domain", "Method"]):
        with container:
            demand = eng.demand[eng.demand.Axis.eq(axis)]
            render_hbar_chart(
                demand,
                label_col="Area",
                value_col="Titles",
                title=axis + " demand",
                subtitle="Titles with direct or inferred evidence",
                x_label="Titles",
                val_fmt="{:,.0f}",
                left_margin=238,
                highlight_label=demand.iloc[0].Area,
            )
    with st.expander("Topic groups and priority themes"):
        table(eng.cards)
        table(eng.themes[["Theme ID", "Official theme"]])
    with st.expander("Scheme recognition and uncertainty"):
        table(
            eng.uncertainty,
            {x: "{:.3f}" for x in ["Validation recall", "Top1", "Top2", "Coverage", "Mean_size"]},
        )
        st.caption("A scheme flag prompts manual review of the suggested list.")
    st.markdown("#### Reviewer routing explorer")
    a, b, c, d = st.columns([1.5, 1, 1.2, 1])
    query = a.text_input("Search title, domain or method", key="portfolio_search")
    schemes = b.multiselect("Schemes", eng.schemes, key="portfolio_scheme")
    evidence = c.selectbox("Review evidence", ["All", *sorted(df.Review.unique())])
    flagged = d.checkbox("Flagged schemes only")
    view = search(df, query, schemes)
    if evidence != "All":
        view = view[view.Review.eq(evidence)]
    if flagged:
        view = view[view["Scheme flag"]]
    view = view.sort_values("Rank").rename(columns={"scheme": "Scheme", "funding_title": "Title"})
    cols = [
        "Rank",
        "Scheme",
        "Title",
        "Institution",
        "Suggested domains",
        "Suggested methods",
        "Review",
        "Topic",
        "Priority theme",
        "Theme evidence",
        "Scheme candidates",
        "Scheme flag",
        "Qualification probability",
    ]
    st.caption(f"{len(view):,} matching projects · {eng.leader}")
    table(page(view[cols], "routing_page"), {"Qualification probability": "{:.2%}"})
    download(
        view[
            [
                "project_id",
                *cols,
                "Domains",
                "Methods",
                "Additional tags",
                "Model",
                "Score selection",
                "Campus scenario",
            ]
        ],
        "Download filtered portfolio",
        "pkmgraph_portfolio",
    )


# title evaluation


def load_example(example):
    st.session_state.title = example["title"]
    st.session_state.scheme = example["scheme"]
    st.session_state.institution = example["institution"]
    st.session_state.evaluated = (example["title"], example["scheme"], example["institution"])


def contestant(eng, version):
    st.subheader("Title evaluator")
    st.caption(
        "Compare wording and context with funded projects. New titles use lightweight diagnostic models. "
        f"{eng.leader} predictions are available only for the archived {eng.year} cohort."
    )
    if "evaluated" not in st.session_state:
        load_example(EXAMPLE_TITLES[0])
    evaluator = get_evaluator(version, eng)
    for i, (column, example) in enumerate(zip(st.columns(len(EXAMPLE_TITLES)), EXAMPLE_TITLES)):
        column.button(
            example["label"], key=f"example_{i}", on_click=load_example, args=(example,), width="stretch"
        )
    with st.form("title_form"):
        title = st.text_area("Proposal title", key="title", max_chars=800, height=95)
        a, b = st.columns([1, 1.2])
        scheme = a.selectbox(
            "PKM scheme",
            eng.schemes,
            key="scheme",
            format_func=lambda s: s + " · " + SCHEME_DESCRIPTIONS[s].split(" — ")[0],
        )
        institution = b.selectbox(
            "University or institution", [*sorted(evaluator.inst), COLD], key="institution"
        )
        if st.form_submit_button("Evaluate title", type="primary", width="stretch"):
            st.session_state.evaluated = (title, scheme, institution)
    title, scheme, institution = st.session_state.evaluated
    if len(title.split()) < 2:
        st.warning("Enter at least two words.")
        return
    try:
        res = evaluator.evaluate(title, scheme, institution)
    except ValueError as error:
        st.warning(str(error))
        return
    exact = eng.org.loc[eng.org.funding_title.map(clean_title).eq(clean_title(title))]
    if len(exact) == 1:
        archived = exact.iloc[0]
        st.info(
            f"Archived title match · {archived.project_id} · {archived.scheme} · {archived.Institution}. "
            f"{eng.leader} ranked this original project {int(archived.Rank)} of {len(eng.org):,} "
            f"with a recorded probability of {archived['Qualification probability']:.2%}. "
            "Changing the scheme or campus only affects the diagnostics below."
        )
    q1, median, q3 = evaluator.lengths
    cards = [
        ("Title percentile", f"{res['title_pct']:.1f} / 100", "TF-IDF and logistic regression"),
        ("Context percentile", f"{res['context_pct']:.1f} / 100", "Title, scheme and prior campus history"),
        (
            "Scheme alignment",
            f"#{res['rank']} of {len(eng.schemes)}",
            f"Closest scheme · {res['schemes'][0][0]}",
        ),
        ("Title length", f"{len(title.split())} words", f"Historical finalist median · {median:.0f} words"),
    ]
    for col, args in zip(st.columns(4), cards):
        with col:
            render_kpi_card(*args)
    st.caption(
        f"Percentiles compare two logistic models fitted on 2022–{eng.year - 1} with their scores for {eng.year} funded titles. "
        "They do not estimate the probability of qualification. Semantic comparisons use a ridge projection into the archived title embeddings."
    )
    a, b = st.columns(2)
    with a:
        plot = pd.DataFrame(res["schemes"], columns=["Scheme", "Cosine"])
        render_hbar_chart(
            plot,
            label_col="Scheme",
            value_col="Cosine",
            title="Scheme alignment",
            subtitle=f"{scheme} highlighted · cosine similarity to each scheme centroid",
            x_label="Cosine similarity",
            x_min=min(0.0, float(plot.Cosine.min())),
            val_fmt="{:.3f}",
            highlight_label=scheme,
            left_margin=88,
        )
        st.markdown("#### Wording checks")
        st.write(f"**{scheme}** · {SCHEME_DESCRIPTIONS[scheme]}")
        st.write(
            f"The middle half of historical finalist titles contain {q1:.0f}–{q3:.0f} words. "
            "Use this as a reference when editing for clarity."
        )
        if res["rank"] > 2:
            st.info(
                f"Check whether the intended deliverable distinguishes {scheme} from {res['schemes'][0][0]}."
            )
        if not res["tags"]["Method"]:
            st.info(
                "The dictionary found no method cue. Consider naming the approach if it clarifies the proposal."
            )
        if not res["tags"]["Domain"]:
            st.info("Specify the intended audience, application area or partner if it is missing.")
    with b:
        st.markdown("#### Domain and method evidence")
        for axis, tags in res["tags"].items():
            st.markdown("**" + axis + "**")
            if tags:
                pills = "".join(
                    f'<span class="pill pill-{axis.lower()}">{html.escape(label)} · {html.escape(", ".join(hits))}</span>'
                    for label, hits in tags
                )
                st.markdown(f'<div class="pill-wrap">{pills}</div>', unsafe_allow_html=True)
            else:
                st.caption("No explicit dictionary match")
        st.caption(
            "New titles use literal dictionary matches. Archived routing also uses agreement among neighboring titles."
        )
        st.markdown("#### Topic and theme alignment")
        keywords = eng.cards.set_index("Group").loc[res["topic"], "Selected keywords"]
        st.write(f"Closest topic group **{res['topic']}** · {keywords} · margin {res['margin']:.3f}")
        st.write(f"Closest {eng.year} priority theme · **{res['theme']}** · cosine {res['theme_sim']:.3f}")
        st.write(f"Similarity to the {eng.year} PIMNAS theme · {res['general']:.3f}")
        st.markdown("#### Historical context")
        hist = res["history"]
        stats = evaluator.stats.loc[scheme]
        st.write(
            f"{scheme} · {int(stats['sum']):,} finalists from {int(stats['size']):,} projects in 2022–{eng.year}."
        )
        if hist is None:
            st.caption(
                f"No recorded campus history before {eng.year}. The context score uses the pooled prior rate."
            )
        else:
            st.write(
                f"{institution} · {int(hist['sum']):,} finalists from {int(hist['size']):,} projects before {eng.year}."
            )
        st.markdown("#### Keyword associations")
        st.caption(
            f"Descriptive log odds across 2022–{eng.year}. Associations can vary by year and scheme."
        )
        terms = [f"{r.word} ({r.log_odds:+.2f})" for r in res["words"].itertuples()]
        st.write(" · ".join(terms) or "No terms above the absolute log-odds cutoff of 0.35.")
    st.subheader("Similar funded titles")
    for tab, frame in zip(st.tabs(["All schemes", scheme]), [res["all_neighbors"], res["same_neighbors"]]):
        with tab:
            st.caption(
                f"{int(frame[TARGET].sum())} of {len(frame)} neighboring titles qualified for PIMNAS."
            )
            data = frame[["year", "scheme", "institution_name", "funding_title", "similarity"]].copy()
            data.columns = ["Year", "Scheme", "Institution", "Title", "Cosine"]
            data["Status"] = np.where(frame[TARGET], "Qualified", "Funded only")
            table(data, {"Cosine": "{:.3f}"})


# dashboard layout


def organizers(eng):
    df, org, best = eng.df, eng.org, eng.best
    cards = [
        (
            "Funded projects",
            f"{len(df):,}",
            f"{df[TARGET].sum():,} finalists · {df.institution_code.nunique()} institutions",
        ),
        (
            f"{eng.year} cohort",
            f"{len(org):,}",
            f"{org[TARGET].sum()} finalists · {org[CODE].nunique()} campuses",
        ),
        (eng.leader, f"AP {best.AP:.4f}", f"ROC-AUC {best['ROC-AUC']:.4f}"),
        (
            f"Top {eng.k} · AP leader",
            f"{int(best.Hits)} / {org[TARGET].sum()}",
            f"Precision {best['P@K']:.1%} · Recall {best['R@K']:.1%}",
        ),
    ]
    for col, args in zip(st.columns(4), cards):
        with col:
            render_kpi_card(*args)
    sections = {
        "Review queue": review,
        "Cohorts & planning": planning,
        "Model benchmark": benchmark,
        "Reviewer routing": routing,
    }
    section = st.radio("Organizer workspace", list(sections), horizontal=True, label_visibility="collapsed")
    sections[section](eng)


def main():
    try:
        version = signature()
        eng = get_engine(version)
        st.markdown(
            f"""
        <div class="pkm-masthead">
            <div class="pkm-eyebrow">{SVG_GRAPH}<span>PKMGraph · Heterogeneous Graph Learning</span></div>
            <h1 class="pkm-title">PIMNAS Qualification Analytics &amp; Title Evaluator</h1>
            <p class="pkm-subtitle">Explore funded projects, plan review capacity and compare proposal titles.</p>
            <div class="pkm-meta-strip">
                <span class="pkm-meta-item">{eng.df.year.min()}–{eng.year}</span>
                <span class="pkm-meta-item">{len(eng.schemes)} schemes</span>
                <span class="pkm-meta-item">{len(eng.models)} rankings</span>
                <span class="pkm-meta-item">AP leader · {html.escape(eng.leader)}</span>
            </div>
        </div>""",
            unsafe_allow_html=True,
        )
        org, con = st.tabs(["Organizers", "Contestants · Title Evaluator"])
        with org:
            organizers(eng)
        with con:
            contestant(eng, version)
    except (OSError, KeyError, ValueError) as error:
        st.error(f"Check the repository files and the notebook export. {error}")


if __name__ == "__main__":
    main()
