"""PKMGraph Streamlit Dashboard: Organizers & Contestants Title Evaluator."""

from __future__ import annotations

import html

import numpy as np
import pandas as pd
import streamlit as st

from dashboard.pkm_engine import EXAMPLE_TITLES, PKMEngine, SCHEME_DESCRIPTIONS, build_engine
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

# Inline SVG icons (UI/UX Pro Max: SVG icons instead of emojis)
SVG_GRAPH = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#1E40AF" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/>'
    '<line x1="8.2" y1="7.2" x2="15.8" y2="6.3"/><line x1="7.2" y1="8.2" x2="10.8" y2="15.8"/>'
    '<line x1="16.8" y1="8.2" x2="13.2" y2="15.8"/></svg>'
)
SVG_CHECK = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M20 6 9 17l-5-5"/></svg>'
)
SVG_WARN = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M12 9v4"/><path d="M12 17h.01"/>'
    '<path d="M10.3 3.6 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.6a2 2 0 0 0-3.4 0z"/></svg>'
)
SVG_INFO = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>'
)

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

/* Force pure white background and crisp dark ink even if OS/browser prefers dark */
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

/* Force light text across all standard markdown / widget labels */
.stApp p, .stApp li, .stApp label, .stApp span,
[data-testid="stMarkdownContainer"] p,
[data-testid="stCaptionContainer"],
[data-testid="stWidgetLabel"] p {
    color: #0F172A;
}

[data-testid="stCaptionContainer"] p {
    color: #475569 !important;
}

/* Masthead: clean editorial blue & white directly on white canvas */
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

/* Section headings */
.stApp h2, .stApp h3, .stApp h4,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 {
    font-family: "Crimson Pro", Georgia, serif !important;
    color: #1E3A8A !important;
    letter-spacing: -0.01em;
}

/* KPI cards */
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

/* Primary Tabs */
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

/* Radio buttons: override BaseWeb primary red & dark-mode circles */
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

/* Force blue accent on Slider (override BaseWeb StyledInnerTrack red even under cached theme) */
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

/* Force light & blue styling on Inputs, TextAreas, Selectboxes, Popovers, Multiselects */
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

/* Buttons: blue primary, crisp white-and-blue secondary */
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

/* Metrics */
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

/* Expanders */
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

/* Blue notice bar */
.blue-note {
    background: #EFF6FF !important;
    border: 1px solid #BFDBFE;
    border-left: 4px solid #1E40AF;
    border-radius: 6px;
    padding: 0.75rem 1rem;
    font-size: 0.88rem;
    color: #0F172A !important;
    line-height: 1.48;
    margin: 0.75rem 0;
}

/* Verdict panel */
.verdict-panel {
    border-radius: 6px;
    padding: 0.95rem 1.15rem;
    margin: 0.75rem 0 1rem 0;
    border: 1px solid #BFDBFE;
    border-left: 5px solid #1E40AF;
    background: #EFF6FF !important;
}
.verdict-good { border-color: #CBD5E1; border-left-color: #2563EB; background: #F8FAFC !important; }
.verdict-mod  { border-color: #CBD5E1; border-left-color: #475569; background: #F8FAFC !important; }
.verdict-weak { border-color: #93C5FD; border-left-color: #1E3A8A; background: #F8FAFC !important; }

.verdict-title {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-family: "Crimson Pro", Georgia, serif;
    font-size: 1.25rem;
    font-weight: 700;
    color: #1E3A8A !important;
    margin-bottom: 0.22rem;
}
.verdict-desc {
    font-size: 0.91rem;
    color: #0F172A !important;
    line-height: 1.45;
}

/* Diagnostic rows */
.diag-row {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
    padding: 0.58rem 0.75rem;
    border-radius: 6px;
    border: 1px solid #DBEAFE;
    margin-bottom: 0.45rem;
    font-size: 0.87rem;
    line-height: 1.42;
    background: #FFFFFF !important;
    color: #0F172A !important;
}
.diag-success { border-left: 3px solid #1E40AF; background: #EFF6FF !important; }
.diag-warning { border-left: 3px solid #2563EB; background: #F8FAFC !important; }
.diag-info    { border-left: 3px solid #64748B; background: #F8FAFC !important; }
.diag-icon-success { color: #1E40AF; margin-top: 2px; flex-shrink: 0; }
.diag-icon-warning { color: #2563EB; margin-top: 2px; flex-shrink: 0; }
.diag-icon-info    { color: #475569; margin-top: 2px; flex-shrink: 0; }

/* Semantic pills (blue & white / slate only) */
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

/* Custom pure-white & dark-blue HTML tables */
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

/* Vector chart cards */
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


@st.cache_resource(show_spinner="Loading PKMGraph dataset (12,178 projects) and title inference engine...")
def get_engine() -> PKMEngine:
    return build_engine()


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


def _select_top_k_mask(scores: pd.Series, schemes: pd.Series, k: int, proportional: bool) -> pd.Series:
    """Return boolean mask of Top-K selected rows globally or proportionally by scheme."""
    n = len(scores)
    if k >= n:
        return pd.Series(True, index=scores.index)
    if not proportional:
        order = scores.sort_values(ascending=False).index[:k]
        mask = pd.Series(False, index=scores.index)
        mask.loc[order] = True
        return mask

    counts = schemes.value_counts()
    exact = counts / counts.sum() * k
    quotas = np.floor(exact).astype(int)
    remainder = int(k - quotas.sum())
    if remainder > 0:
        fracs = (exact - quotas).sort_values(ascending=False)
        for sch in fracs.index[:remainder]:
            quotas.loc[sch] += 1

    mask = pd.Series(False, index=scores.index)
    for sch, q in quotas.items():
        if q <= 0:
            continue
        sub_idx = scores[schemes == sch].sort_values(ascending=False).index[: int(q)]
        mask.loc[sub_idx] = True
    return mask


def render_organizers_tab(eng: PKMEngine) -> None:
    """Render Tab 1 for PKM/PIMNAS organizers."""
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Funded Projects", "12,178", "2022–2026 · 1,969 finalists (16.2%)", "#1E3A8A")
    with k2:
        render_kpi_card("2026 Evaluation Cohort", "1,001", "365 PIMNAS finalists (36.5%) · 222 campuses", "#1E40AF")
    with k3:
        hgt_row = eng.model_comp.loc[eng.model_comp["Model"] == "HGT"].iloc[0]
        render_kpi_card(
            "Top Graph Model (HGT)",
            f"AP {hgt_row['AP']:.3f}",
            f"ROC-AUC {hgt_row['ROC-AUC']:.3f} vs 0.365 random baseline",
            "#2563EB",
        )
    with k4:
        render_kpi_card(
            "Top-20% Coverage (K=200)",
            f"{int(hgt_row['Hits'])} / 365",
            f"Recall {int(hgt_row['Hits'])/365:.1%} · Precision {int(hgt_row['Hits'])/200:.1%}",
            "#3B82F6",
        )

    st.write("")
    section = st.radio(
        "Organizer Workspace",
        [
            "Review Queue & Top-K Simulator",
            "Finalist Projections & Cohort Trends",
            "Model Benchmark & Graph Ablations",
            "Expertise Routing & 2026 Portfolio",
        ],
        horizontal=True,
        label_visibility="collapsed",
    )

    org26 = eng.organizer_2026_df

    if section == "Review Queue & Top-K Simulator":
        st.subheader("Post-Funding Review Capacity Simulator (2026 Cohort)")
        st.caption(
            "Simulate reviewer allocation under a fixed review budget K, compare model ranking against "
            "institutional track-record baselines, and export the prioritized review queue."
        )

        model_options = {
            "HGT (Heterogeneous Graph Transformer)": "HGT probability",
            "GraphSAGE": "GraphSAGE probability",
            "Context MLP": "Context MLP probability",
            "XGBoost": "XGBoost probability",
            "GCN–GraphSAGE": "GCN–GraphSAGE probability",
            "R-GCN": "R-GCN probability",
            "GCN": "GCN probability",
            "Campus history (Institution Baseline)": "Campus history probability",
            "Logistic regression": "Logistic regression probability",
        }

        c1, c2, c3 = st.columns([2, 2, 1.5])
        with c1:
            selected_label = st.selectbox("Ranking Model", list(model_options.keys()), index=0)
            score_col = model_options[selected_label]
        with c2:
            top_k = st.slider("Review Budget (Top-K of 1,001 projects)", min_value=50, max_value=500, value=200, step=10)
        with c3:
            alloc_mode = st.radio("Allocation Strategy", ["Global Ranking", "Proportional by Scheme"])

        proportional = alloc_mode == "Proportional by Scheme"
        sel_mask = _select_top_k_mask(org26[score_col], org26["scheme"], top_k, proportional)
        hist_mask = _select_top_k_mask(org26["Campus history probability"], org26["scheme"], top_k, proportional)

        actual = org26["pimnas_qualified"].astype(int)
        hits = int(actual[sel_mask].sum())
        hist_hits = int(actual[hist_mask].sum())
        precision_k = hits / top_k
        recall_k = hits / int(actual.sum())
        lift = precision_k / float(actual.mean())
        recovered = int(((sel_mask & ~hist_mask) & (actual == 1)).sum())
        displaced = int(((~sel_mask & hist_mask) & (actual == 1)).sum())

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Finalists Covered (Hits@K)", f"{hits} / {int(actual.sum())}", f"Random: {int(round(top_k * actual.mean()))}")
        m2.metric("Precision@K", f"{precision_k:.1%}", f"+{(precision_k - actual.mean()):.1%} vs random")
        m3.metric("Recall@K", f"{recall_k:.1%}", f"{lift:.2f}x random lift")
        m4.metric("Campus History Baseline", f"{hist_hits} finalists", f"Model delta: {hits - hist_hits:+d}")
        m5.metric("Recovered vs Displaced", f"+{recovered} / -{displaced}", f"Net: {recovered - displaced:+d} finalists")

        sorted_model = org26.sort_values(score_col, ascending=False)["pimnas_qualified"].cumsum().to_numpy()
        sorted_hist = org26.sort_values("Campus history probability", ascending=False)["pimnas_qualified"].cumsum().to_numpy()
        ks = np.arange(1, len(org26) + 1)
        render_gain_curve_chart(
            ks,
            sorted_model,
            sorted_hist,
            ks * float(actual.mean()),
            model_label=selected_label,
            top_k=top_k,
            hits_at_k=hits,
        )

        st.markdown("#### Prioritized Review Queue")
        f1, f2, f3 = st.columns([2, 1.2, 1.3])
        with f1:
            q_search = st.text_input("Search title, institution, or ID", placeholder="e.g., UGM, IoT, disabilitas...", key="org_q")
        with f2:
            q_scheme = st.multiselect("Filter Scheme", eng.schemes, default=[], key="org_sch")
        with f3:
            q_scope = st.selectbox(
                "Scope",
                ["Selected Top-K Only", "All 1,001 Projects (2026)", "Recovered Finalists vs Campus History"],
                key="org_scope",
            )

        queue = org26.copy()
        queue["Model Score"] = queue[score_col]
        queue["Rank"] = queue["Model Score"].rank(ascending=False, method="first").astype(int)
        queue["In Top-K"] = sel_mask
        queue["Recovered"] = sel_mask & (~hist_mask) & (actual == 1)
        queue["Outcome"] = np.where(queue["pimnas_qualified"] == 1, "Qualified (PIMNAS)", "Funded Only")

        if q_scope == "Selected Top-K Only":
            queue = queue[queue["In Top-K"]]
        elif q_scope == "Recovered Finalists vs Campus History":
            queue = queue[queue["Recovered"]]
        if q_scheme:
            queue = queue[queue["scheme"].isin(q_scheme)]
        if q_search.strip():
            kw = q_search.strip().lower()
            queue = queue[
                queue["funding_title"].str.lower().str.contains(kw, na=False)
                | queue["institution_name"].str.lower().str.contains(kw, na=False)
                | queue["project_id"].str.lower().str.contains(kw, na=False)
            ]

        queue = queue.sort_values("Rank")
        show_cols = [
            "Rank",
            "project_id",
            "scheme",
            "institution_name",
            "funding_title",
            "Model Score",
            "Campus history probability",
            "Outcome",
            "Suggested expertise",
        ]
        queue_disp = queue[show_cols].rename(
            columns={
                "project_id": "ID",
                "scheme": "Scheme",
                "institution_name": "Institution",
                "funding_title": "Project Title",
                "Campus history probability": "Campus Score",
                "Suggested expertise": "Reviewer Expertise",
            }
        )
        render_html_table(
            queue_disp,
            columns=[
                {"key": "Rank", "label": "Rank", "align": "right", "kind": "number", "fmt": "{:d}"},
                {"key": "ID", "label": "ID", "kind": "text"},
                {"key": "Scheme", "label": "Scheme", "kind": "text"},
                {"key": "Institution", "label": "Institution", "kind": "text"},
                {"key": "Project Title", "label": "Project Title", "kind": "wrap", "width": "290px"},
                {"key": "Model Score", "label": "Model Score", "kind": "progress", "fmt": "{:.3f}", "max_val": 0.65},
                {"key": "Campus Score", "label": "Campus Score", "align": "right", "kind": "number", "fmt": "{:.3f}"},
                {"key": "Outcome", "label": "Outcome", "kind": "badge"},
                {"key": "Reviewer Expertise", "label": "Reviewer Expertise", "kind": "wrap", "width": "180px"},
            ],
            max_height_px=400,
            max_rows=250,
        )
        csv_bytes = queue[show_cols].to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Export Review Queue (CSV)",
            data=csv_bytes,
            file_name=f"pkmgraph_2026_queue_top{top_k}.csv",
            mime="text/csv",
        )

    elif section == "Finalist Projections & Cohort Trends":
        st.subheader("Annual Prevalence Shift & Finalist Count Forecasting")
        c_left, c_right = st.columns(2)
        with c_left:
            coh = eng.cohorts.sort_values("Year").copy()
            render_grouped_bar_chart(
                groups=[str(int(y)) for y in coh["Year"]],
                series=[
                    ("Projects", coh["Projects"].astype(float).tolist(), "#BFDBFE"),
                    ("Finalists", coh["Finalists"].astype(float).tolist(), "#1E40AF"),
                ],
                title="Funded Projects vs PIMNAS Finalists (2022–2026)",
                subtitle="Official cohorts shift from 9.5% (2023) to 36.5% finalist rate (2026).",
                y_label="Project Count",
                val_fmt="{:,.0f}",
            )

        with c_right:
            proj = eng.count_proj.copy()
            years_p = sorted(proj["Year"].unique().tolist())
            piv = proj.pivot(index="Year", columns="Estimator", values="Absolute error").reindex(years_p)
            render_grouped_bar_chart(
                groups=[str(int(y)) for y in years_p],
                series=[
                    ("Last rate", piv["Last rate"].astype(float).tolist(), "#CBD5E1"),
                    ("Last count", piv["Last count"].astype(float).tolist(), "#60A5FA"),
                    ("Scheme projection", piv["Scheme projection"].astype(float).tolist(), "#1E40AF"),
                ],
                title="Finalist Count Error (Scheme Projection vs Baselines)",
                subtitle="Absolute error |Projected - Observed| across evaluation cohorts.",
                y_label="Absolute Error",
                val_fmt="{:.1f}",
            )

        st.markdown(
            """
            <div class="blue-note">
                <strong>Prevalence Shift &amp; Calibration:</strong> Official finalist prevalence shifted from
                <strong>9.5% (2023)</strong> and <strong>13.3% (2024)</strong> to <strong>24.9% (2025)</strong> and
                <strong>36.5% (2026)</strong>. Static prior-rate calibration (<code>Last rate</code>) underestimates 2026 at
                249.2 finalists (error 115.8), whereas <code>Scheme projection</code> predicts <strong>359.5 vs 365 observed</strong>
                (error <strong>5.5</strong>).
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("#### 2026 Projected vs Observed Finalists by Scheme")
        sp = eng.scheme_plan.copy()
        sp["Observed Rate (%)"] = (sp["Observed"] / sp["Projects"] * 100).round(1)
        sp_disp = sp.rename(
            columns={"scheme": "Scheme", "Projects": "Funded", "Expected": "Projected", "Observed": "Observed", "Residual": "Residual"}
        )
        render_html_table(
            sp_disp,
            columns=[
                {"key": "Scheme", "label": "Scheme", "kind": "text"},
                {"key": "Funded", "label": "Funded", "align": "right", "kind": "number", "fmt": "{:,.0f}"},
                {"key": "Projected", "label": "Projected", "align": "right", "kind": "number", "fmt": "{:.1f}"},
                {"key": "Observed", "label": "Observed", "align": "right", "kind": "number", "fmt": "{:,.0f}"},
                {"key": "Residual", "label": "Residual", "align": "right", "kind": "number", "fmt": "{:+.1f}"},
                {"key": "Observed Rate (%)", "label": "Observed Rate (%)", "align": "right", "kind": "number", "fmt": "{:.1f}%"},
            ],
        )

        st.markdown("#### Institutional Outreach Trade-Off in Top-200")
        out_df = eng.outreach.copy()
        c_o1, c_o2 = st.columns([1.25, 1])
        with c_o1:
            render_line_chart(
                out_df,
                x_col="Campuses",
                y_col="Finalists",
                title="Outreach Floor vs Finalists Covered (Top-200)",
                subtitle="Raising minimum unique campuses represented gradually trades finalist density.",
                x_label="Minimum Campuses Represented",
                y_label="Finalists in Top-200",
            )
        with c_o2:
            render_html_table(
                out_df,
                columns=[
                    {"key": "Minimum", "label": "Min Floor", "align": "right", "kind": "number", "fmt": "{:d}"},
                    {"key": "Campuses", "label": "Campuses", "align": "right", "kind": "number", "fmt": "{:d}"},
                    {"key": "Finalists", "label": "Finalists", "align": "right", "kind": "number", "fmt": "{:d}"},
                    {"key": "New campuses", "label": "New", "align": "right", "kind": "number", "fmt": "{:d}"},
                    {"key": "Change", "label": "Change", "align": "right", "kind": "number", "fmt": "{:+d}"},
                    {"key": "Limited history", "label": "Limited Hist.", "align": "right", "kind": "number", "fmt": "{:d}"},
                ],
                max_height_px=310,
            )

    elif section == "Model Benchmark & Graph Ablations":
        st.subheader("Heterogeneous Graph Models vs Non-Graph Baselines (2026 Test)")
        mc = eng.model_comp.copy()
        c_b1, c_b2 = st.columns([1.15, 1])
        with c_b1:
            render_hbar_chart(
                mc,
                label_col="Model",
                value_col="AP",
                title="Average Precision on 2026 Held-Out Cohort",
                subtitle="Zoomed scale 0.55–0.70 · Random baseline AP = 0.365 · HGT leads at 0.6675.",
                x_label="Average Precision (2026 Test)",
                x_min=0.55,
                x_max=0.70,
                val_fmt="{:.4f}",
                highlight_label="HGT",
                highlight_color="#1E3A8A",
                bar_color="#60A5FA",
                height_px=320,
                left_margin=125,
                tooltip_fn=lambda r: (
                    f"{r['Model']} | AP: {r['AP']:.4f} | ROC-AUC: {r['ROC-AUC']:.4f} | "
                    f"Hits@200: {int(r['Hits'])} | Val AP: {r['Validation AP']:.4f}"
                ),
            )
        with c_b2:
            render_html_table(
                mc,
                columns=[
                    {"key": "Model", "label": "Model", "kind": "text"},
                    {"key": "Validation AP", "label": "Validation AP", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                    {"key": "AP", "label": "AP", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                    {"key": "ROC-AUC", "label": "ROC-AUC", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                    {"key": "Hits", "label": "Hits", "align": "right", "kind": "number", "fmt": "{:d}"},
                ],
                highlight_row_fn=lambda r: str(r.get("Model")) == "HGT",
            )

        st.markdown("#### Ablation Study: Graph Message Passing vs Institutional History")
        ab = eng.ablation.copy()
        render_html_table(
            ab,
            columns=[
                {"key": "Model", "label": "Model", "kind": "text"},
                {"key": "Reference", "label": "Reference", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                {"key": "Extra inputs only", "label": "Extra Inputs Only", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                {"key": "Named edges", "label": "Named Edges", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                {"key": "No campus", "label": "No Campus", "align": "right", "kind": "number", "fmt": "{:.4f}"},
                {"key": "Edge gain", "label": "Edge Gain", "align": "right", "kind": "number", "fmt": "{:+.4f}"},
                {"key": "Campus loss", "label": "Campus Loss", "align": "right", "kind": "number", "fmt": "{:+.4f}"},
            ],
            highlight_row_fn=lambda r: str(r.get("Model")) == "HGT",
        )
        st.caption(
            "Removing institutional identity/history (Campus loss) reduces AP by 0.106–0.170 across neural and tree models, "
            "whereas explicit graph edges add modest positive gains (+0.014 on GCN–GraphSAGE, +0.002 on GraphSAGE, +0.001 on HGT)."
        )

    else:
        st.subheader("Reviewer Expertise Routing, Topics & 2026 Portfolio")
        p1, p2 = st.columns(2)
        with p1:
            dom_df = eng.portfolio_sum.copy()
            render_hbar_chart(
                dom_df,
                label_col="Area",
                value_col="Projects",
                title="Problem Domain Distribution (2026)",
                subtitle="Funded 2026 proposals tagged per domain problem area.",
                x_label="2026 Projects",
                x_min=0.0,
                val_fmt="{:,.0f}",
                highlight_color="#1E40AF",
                bar_color="#1E40AF",
                height_px=380,
                left_margin=145,
                tooltip_fn=lambda r: f"{r['Area']}: {int(r['Projects'])} projects | Rate: {r['Rate']:.1%} | O/E: {r['O/E']:.2f}",
            )

        with p2:
            meth_df = eng.exp_demand[eng.exp_demand["Axis"] == "Method"].copy()
            render_hbar_chart(
                meth_df,
                label_col="Area",
                value_col="Titles",
                title="Reviewer Method Demand (2026)",
                subtitle="Method expertise clusters extracted from 2026 proposal titles.",
                x_label="2026 Projects",
                x_min=0.0,
                val_fmt="{:,.0f}",
                highlight_color="#3B82F6",
                bar_color="#3B82F6",
                height_px=380,
                left_margin=155,
                tooltip_fn=lambda r: f"{r['Area']}: {int(r['Titles'])} titles (Direct: {int(r['Direct'])}, Inferred: {int(r['Inferred only'])})",
            )

        with st.expander("4 Mixed Topic Clusters & 10 Official 2026 Priority Themes"):
            tc_col, th_col = st.columns([1, 1.3])
            with tc_col:
                st.markdown("**Topic Clusters**")
                render_html_table(
                    eng.topic_cards,
                    columns=[
                        {"key": "Group", "label": "Group", "align": "right", "kind": "number", "fmt": "{:d}"},
                        {"key": "Selected keywords", "label": "Selected Keywords", "kind": "wrap", "width": "180px"},
                        {"key": "Projects", "label": "Projects", "align": "right", "kind": "number", "fmt": "{:,.0f}"},
                        {"key": "Low margin", "label": "Low Margin", "align": "right", "kind": "number", "fmt": "{:,.0f}"},
                    ],
                )
            with th_col:
                st.markdown("**2026 Official Belmawa Priority Themes**")
                render_html_table(
                    eng.themes_2026[["Theme ID", "Official theme"]],
                    columns=[
                        {"key": "Theme ID", "label": "Theme ID", "align": "right", "kind": "number", "fmt": "{:d}"},
                        {"key": "Official theme", "label": "Official Theme", "kind": "wrap", "width": "320px"},
                    ],
                )

        st.markdown("#### 2026 Portfolio & Reviewer Routing Explorer")
        e1, e2, e3, e4 = st.columns([1.6, 1, 1.2, 1.2])
        with e1:
            exp_q = st.text_input("Keyword filter", placeholder="Search title, campus, domain...", key="exp_q")
        with e2:
            exp_sch = st.multiselect("Scheme", eng.schemes, default=[], key="exp_sch")
        with e3:
            review_opts = sorted(org26["Review"].dropna().unique().tolist())
            exp_rev = st.multiselect("Evidence Flag", review_opts, default=[], key="exp_rev")
        with e4:
            exp_topic = st.multiselect("Topic Cluster", [1, 2, 3, 4], default=[], key="exp_top")

        filtered = org26.copy()
        if exp_sch:
            filtered = filtered[filtered["scheme"].isin(exp_sch)]
        if exp_rev:
            filtered = filtered[filtered["Review"].isin(exp_rev)]
        if exp_topic:
            filtered = filtered[filtered["Topic"].isin(exp_topic)]
        if exp_q.strip():
            kw = exp_q.strip().lower()
            filtered = filtered[
                filtered["funding_title"].str.lower().str.contains(kw, na=False)
                | filtered["institution_name"].str.lower().str.contains(kw, na=False)
                | filtered["Domains"].fillna("").str.lower().str.contains(kw, na=False)
                | filtered["Methods"].fillna("").str.lower().str.contains(kw, na=False)
            ]

        st.caption(f"Showing {len(filtered):,} of 1,001 funded projects in 2026.")
        disp_cols = [
            "project_id",
            "scheme",
            "institution_name",
            "funding_title",
            "Domains",
            "Methods",
            "theme",
            "Topic",
            "HGT probability",
            "Review",
        ]
        filtered_disp = filtered[disp_cols].rename(
            columns={
                "project_id": "ID",
                "scheme": "Scheme",
                "institution_name": "Institution",
                "funding_title": "Project Title",
                "theme": "Nearest Priority Theme",
                "Topic": "Cluster",
                "HGT probability": "HGT Score",
            }
        )
        render_html_table(
            filtered_disp,
            columns=[
                {"key": "ID", "label": "ID", "kind": "text"},
                {"key": "Scheme", "label": "Scheme", "kind": "text"},
                {"key": "Institution", "label": "Institution", "kind": "text"},
                {"key": "Project Title", "label": "Project Title", "kind": "wrap", "width": "260px"},
                {"key": "Domains", "label": "Domains", "kind": "text"},
                {"key": "Methods", "label": "Methods", "kind": "text"},
                {"key": "Nearest Priority Theme", "label": "Priority Theme", "kind": "wrap", "width": "180px"},
                {"key": "Cluster", "label": "Cluster", "align": "center", "kind": "number", "fmt": "{:d}"},
                {"key": "HGT Score", "label": "HGT Score", "kind": "progress", "fmt": "{:.3f}", "max_val": 0.65},
                {"key": "Review", "label": "Evidence Flag", "kind": "badge"},
            ],
            max_height_px=380,
            max_rows=200,
        )


def render_contestants_tab(eng: PKMEngine) -> None:
    """Render Tab 2 for PKM contestants to test whether their title works."""
    st.subheader("PKM Title Evaluator & PIMNAS Fit Check")
    st.caption(
        "Test your proposal title against 12,178 funded PKM projects (2022–2026). "
        "The evaluator separates pure title signal from combined scheme and institutional context."
    )

    if "con_title" not in st.session_state:
        st.session_state["con_title"] = EXAMPLE_TITLES[0]["title"]
    if "con_scheme" not in st.session_state:
        st.session_state["con_scheme"] = EXAMPLE_TITLES[0]["scheme"]
    if "con_inst" not in st.session_state:
        st.session_state["con_inst"] = EXAMPLE_TITLES[0]["institution"]

    st.markdown("**Quick Sample Titles:**")
    ex_cols = st.columns(len(EXAMPLE_TITLES))
    for i, ex in enumerate(EXAMPLE_TITLES):
        if ex_cols[i].button(ex["label"], key=f"ex_btn_{i}", width="stretch"):
            st.session_state["con_title"] = ex["title"]
            st.session_state["con_scheme"] = ex["scheme"]
            st.session_state["con_inst"] = ex["institution"]

    inst_list = (
        eng.inst_summary.sort_values("n_proyek", ascending=False)["institution_name"].astype(str).tolist()
    )
    inst_options = inst_list + ["Other / New Institution (Cold-Start)"]

    with st.form("contestant_form"):
        title_input = st.text_area(
            "Proposal Title *",
            value=st.session_state["con_title"],
            height=82,
            max_chars=260,
            help="Enter your full Indonesian PKM proposal title (recommended 14–20 words stating problem, method, and target output).",
            placeholder="e.g., Sistem Deteksi Dini Kualitas Air Berbasis IoT dan Machine Learning...",
        )
        fc1, fc2 = st.columns([1, 1.4])
        with fc1:
            scheme_idx = eng.schemes.index(st.session_state["con_scheme"]) if st.session_state["con_scheme"] in eng.schemes else 0
            scheme_input = st.selectbox(
                "PKM Scheme *",
                eng.schemes,
                index=scheme_idx,
                format_func=lambda s: f"{s} — {SCHEME_DESCRIPTIONS[s].split('—')[0].strip()}",
            )
        with fc2:
            inst_idx = inst_options.index(st.session_state["con_inst"]) if st.session_state["con_inst"] in inst_options else 0
            inst_input = st.selectbox("University / Institution *", inst_options, index=inst_idx)

        submitted = st.form_submit_button("Evaluate Title", type="primary", width="stretch")

    if submitted:
        st.session_state["con_title"] = title_input
        st.session_state["con_scheme"] = scheme_input
        st.session_state["con_inst"] = inst_input

    active_title = st.session_state["con_title"].strip()
    if len(active_title.split()) < 2:
        st.warning("Please enter at least 2 words in your proposal title to run the evaluation.")
        return

    res = eng.evaluate_title(
        title=active_title,
        scheme=st.session_state["con_scheme"],
        institution_name=st.session_state["con_inst"],
    )

    ctx_pct = res["context_percentile"]
    txt_pct = res["title_percentile"]
    if ctx_pct >= 80 and txt_pct >= 60:
        v_cls, v_icon = "verdict-panel", SVG_CHECK
        v_title = "Strong Fit — High-Priority Zone (Top 20%)"
        v_desc = (
            "Title specificity, scheme alignment, and institutional context rank inside the top 20% of the 2026 reference cohort."
        )
    elif ctx_pct >= 55 or txt_pct >= 65:
        v_cls, v_icon = "verdict-panel verdict-good", SVG_CHECK
        v_title = "Competitive — Upper-Middle Tier"
        v_desc = (
            "Clear domain and method direction. Sharpening novelty and scheme-specific deliverable phrasing can push this title into the top 20%."
        )
    elif res["word_count"] >= 8 and (res["detected_methods"] or res["detected_domains"]):
        v_cls, v_icon = "verdict-panel verdict-mod", SVG_WARN
        v_title = "Moderate — Needs Sharper Differentiation"
        v_desc = (
            "Ranks in the lower half of the combined baseline or competes in a crowded topic cluster. Clarify your method, target group, or scheme fit."
        )
    else:
        v_cls, v_icon = "verdict-panel verdict-weak", SVG_WARN
        v_title = "Weak / Generic — Revision Recommended"
        v_desc = (
            "Title is too short or lacks explicit domain and method cues. Generic phrasing makes proposals difficult to differentiate during review."
        )

    st.markdown(
        f"""
        <div class="{v_cls}">
            <div class="verdict-title">{v_icon}<span>{html.escape(v_title)}</span></div>
            <div class="verdict-desc">{html.escape(v_desc)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Pure Title Signal",
            f"{txt_pct:.0f}th pct",
            f"Text-only estimate: {res['title_prob_adj']:.1%} (2026 base)",
            "#2563EB",
        )
    with c2:
        render_kpi_card(
            "Combined Context Score",
            f"{ctx_pct:.0f}th pct",
            f"HGT-calibrated 2026: {res['context_prob_2026']:.1%} (Title+Scheme+Campus)",
            "#1E40AF",
        )
    with c3:
        render_kpi_card(
            "Scheme Semantic Fit",
            f"Rank #{res['chosen_scheme_rank']} / 8",
            f"Closest scheme centroid: {res['top_scheme']}",
            "#1E3A8A" if res["chosen_scheme_rank"] <= 2 else "#3B82F6",
        )
    with c4:
        render_kpi_card(
            "Title Structure",
            f"{res['word_count']} words",
            f"{res['char_count']} chars · Finalist median: 18 words",
            "#3B82F6",
        )

    st.markdown(
        """
        <div class="blue-note">
            <strong>Methodology Note:</strong> PKMGraph demonstrates that title text alone carries moderate ranking signal
            (<strong>AP ~0.50</strong>), whereas combining title semantics, PKM scheme, and institutional history reaches
            <strong>AP ~0.66–0.67</strong>. Inspect <em>Pure Title Signal</em> to judge your wording without campus-history bias.
        </div>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1.05, 1])

    with left_col:
        sch_df = pd.DataFrame(res["ranked_schemes"], columns=["Scheme", "Cosine Similarity"])
        render_hbar_chart(
            sch_df,
            label_col="Scheme",
            value_col="Cosine Similarity",
            title="Semantic Alignment Across 8 PKM Schemes",
            subtitle=f"Selected scheme ({st.session_state['con_scheme']}) highlighted in dark blue.",
            x_label="Cosine Similarity to Scheme Centroid",
            x_min=0.0,
            x_max=float(max(0.55, sch_df["Cosine Similarity"].max() * 1.15)),
            val_fmt="{:.3f}",
            highlight_label=st.session_state["con_scheme"],
            highlight_color="#1E40AF",
            bar_color="#CBD5E1",
            height_px=275,
            left_margin=85,
        )

        st.markdown("#### Title Diagnostics & Recommendations")
        diag_html = []
        for level, msg in res["tips"]:
            if level == "success":
                row_cls, icon_cls, svg = "diag-success", "diag-icon-success", SVG_CHECK
            elif level == "warning":
                row_cls, icon_cls, svg = "diag-warning", "diag-icon-warning", SVG_WARN
            else:
                row_cls, icon_cls, svg = "diag-info", "diag-icon-info", SVG_INFO
            diag_html.append(
                f'<div class="diag-row {row_cls}"><span class="{icon_cls}">{svg}</span>'
                f'<div>{html.escape(msg)}</div></div>'
            )
        st.markdown("".join(diag_html), unsafe_allow_html=True)

    with right_col:
        st.markdown("#### Detected Domain, Method & Topic Profile")

        dom_pills = "".join(
            f'<span class="pill pill-domain">Domain: {html.escape(lbl)} ({html.escape(", ".join(hits))})</span>'
            for lbl, hits in res["detected_domains"]
        )
        meth_pills = "".join(
            f'<span class="pill pill-method">Method: {html.escape(lbl)} ({html.escape(", ".join(hits))})</span>'
            for lbl, hits in res["detected_methods"]
        )
        if not dom_pills:
            dom_pills = '<span class="pill pill-neutral">Domain not explicit (Open domain review)</span>'
        if not meth_pills:
            meth_pills = '<span class="pill pill-neutral">Method not explicit</span>'

        st.markdown(f'<div class="pill-wrap">{dom_pills}{meth_pills}</div>', unsafe_allow_html=True)

        st.markdown(
            f"""
            - **PKMGraph Topic Cluster:** Group **{res['topic_id']}** (*{res['topic_keywords']}*) · margin `{res['topic_margin']:.3f}`
            - **Closest 2026 Priority Theme:** **{res['best_priority_theme']}** (cosine `{res['best_priority_sim']:.3f}`)
            - **2026 PIMNAS General Theme Similarity:** `{res['theme_cos_2026']:.3f}` *(historical median ~0.18–0.21)*
            """
        )

        st.markdown("#### Historical Keyword Signals (2022–2024 Log-Odds)")
        pos_df = res["pos_words"]
        neg_df = res["neg_words"]
        word_html = ""
        if len(pos_df) > 0:
            word_html += "".join(
                f'<span class="pill pill-pos">+{html.escape(str(row["word"]))} ({row["log_odds"]:+.2f})</span>'
                for _, row in pos_df.iterrows()
            )
        if len(neg_df) > 0:
            word_html += "".join(
                f'<span class="pill pill-neg">{html.escape(str(row["word"]))} ({row["log_odds"]:+.2f})</span>'
                for _, row in neg_df.iterrows()
            )
        if not word_html:
            word_html = '<span class="pill pill-neutral">No extreme log-odds terms detected in title.</span>'
        st.markdown(f'<div class="pill-wrap">{word_html}</div>', unsafe_allow_html=True)
        st.caption("Word log-odds are descriptive correlations confounded with scheme and year.")

        st.markdown("#### Scheme & Institution Historical Context")
        sch_row = eng.scheme_all_stats.loc[eng.scheme_all_stats["scheme"] == st.session_state["con_scheme"]].iloc[0]
        inst_info = res["inst_info"]
        ic1, ic2 = st.columns(2)
        with ic1:
            st.metric(
                f"{st.session_state['con_scheme']} (2022–2026)",
                f"{sch_row['rate']:.1%} qualified",
                f"{int(sch_row['n_finalis'])}/{int(sch_row['n_proyek'])} projects",
            )
        with ic2:
            if inst_info["is_cold_start"]:
                st.metric("Institution (2022–2026)", "Cold-Start", "No prior history in dataset")
            else:
                st.metric(
                    "Institution (2022–2026)",
                    f"{inst_info['rate']:.1%} qualified",
                    f"{inst_info['n_finalis']}/{inst_info['n_proyek']} projects",
                )

    st.divider()
    st.markdown(
        f"#### Closest Semantic Neighbors in Funded History (2022–2026) · "
        f"Neighbor Qualification Rate: **{res['neighbor_finalist_rate']:.0%}**"
    )
    ntab1, ntab2 = st.tabs(["Top 8 Nearest (All Schemes)", f"Top 5 Nearest ({st.session_state['con_scheme']} Only)"])

    def _render_neighbors_table(df_in: pd.DataFrame) -> None:
        out = df_in.copy()
        out["Status"] = np.where(out["pimnas_qualified"] == 1, "Qualified (PIMNAS)", "Funded Only")
        out["Similarity"] = (out["similarity"] * 100).round(1)
        neigh_disp = out[["year", "scheme", "institution_name", "funding_title", "Similarity", "Status"]].rename(
            columns={
                "year": "Year",
                "scheme": "Scheme",
                "institution_name": "Institution",
                "funding_title": "Funded Project Title",
            }
        )
        render_html_table(
            neigh_disp,
            columns=[
                {"key": "Year", "label": "Year", "align": "center", "kind": "number", "fmt": "{:d}"},
                {"key": "Scheme", "label": "Scheme", "kind": "text"},
                {"key": "Institution", "label": "Institution", "kind": "text"},
                {"key": "Funded Project Title", "label": "Funded Project Title", "kind": "wrap", "width": "320px"},
                {"key": "Similarity", "label": "Similarity (%)", "kind": "progress", "fmt": "{:.1f}%", "max_val": 100.0},
                {"key": "Status", "label": "Status", "kind": "badge"},
            ],
        )

    with ntab1:
        _render_neighbors_table(res["neighbors"])
    with ntab2:
        _render_neighbors_table(res["scheme_neighbors"])


def main() -> None:
    st.markdown(
        f"""
        <div class="pkm-masthead">
            <div class="pkm-eyebrow">{SVG_GRAPH}<span>PKMGraph · Heterogeneous Graph Learning</span></div>
            <h1 class="pkm-title">PIMNAS Qualification Analytics &amp; Title Evaluator</h1>
            <p class="pkm-subtitle">
                Post-funding prioritization workspace for PKM organizers and
                title readiness diagnostics for student contestants.
            </p>
            <div class="pkm-meta-strip">
                <span class="pkm-meta-item">12,178 Funded Projects (2022–2026)</span>
                <span class="pkm-meta-item">1,969 PIMNAS Finalists (16.2%)</span>
                <span class="pkm-meta-item">539 Institutions · 8 Schemes</span>
                <span class="pkm-meta-item">2026 Test HGT AP: 0.667</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    eng = get_engine()

    tab_org, tab_con = st.tabs(["Organizers", "Contestants · Title Evaluator"])
    with tab_org:
        render_organizers_tab(eng)
    with tab_con:
        render_contestants_tab(eng)


if __name__ == "__main__":
    main()
