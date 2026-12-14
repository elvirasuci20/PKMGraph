"""Pure-light blue-and-white HTML tables and responsive SVG chart helpers."""

from __future__ import annotations

import html
from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd
import streamlit as st


def _strip_html(markup: str) -> str:
    """Collapse indentation so CommonMark never parses indented HTML/SVG as code."""
    return "\n".join(line.strip() for line in markup.splitlines() if line.strip())


def render_html_table(
    df: pd.DataFrame,
    columns: Sequence[dict[str, Any]],
    *,
    max_height_px: int | None = None,
    max_rows: int | None = None,
    highlight_row_fn: Callable[[pd.Series], bool] | None = None,
) -> None:
    """Render a DataFrame as a white-cell, dark-blue-header HTML table.

    Each entry in `columns` supports:
      - key: column name in `df`
      - label: header text
      - align: 'left' | 'right' | 'center' (default 'left')
      - kind: 'text' | 'number' | 'progress' | 'badge' | 'wrap' (default 'text')
      - fmt: format string for numbers/progress (default '{:.3f}')
      - max_val: denominator for progress bar (default 1.0)
      - width: optional CSS width (e.g. '260px')
    """
    view_df = df.head(max_rows) if max_rows is not None else df

    ths = []
    for col in columns:
        align = col.get("align", "left")
        width_css = f"width:{col['width']};min-width:{col['width']};" if col.get("width") else ""
        ths.append(
            f'<th style="text-align:{align};{width_css}">{html.escape(str(col["label"]))}</th>'
        )

    rows_html = []
    if len(view_df) == 0:
        rows_html.append(
            f'<tr><td colspan="{len(columns)}" class="pkm-td-empty">No matching records for the active filter.</td></tr>'
        )
    else:
        for _, row in view_df.iterrows():
            is_hi = bool(highlight_row_fn(row)) if highlight_row_fn is not None else False
            tds = []
            for col in columns:
                key = col["key"]
                kind = col.get("kind", "text")
                align = col.get("align", "left")
                fmt = col.get("fmt", "{:.3f}")
                raw = row.get(key, "")

                if pd.isna(raw):
                    cell_inner = '<span class="pkm-muted">—</span>'
                elif kind == "progress":
                    val = float(raw)
                    max_val = float(col.get("max_val", 1.0)) or 1.0
                    pct = max(0.0, min(100.0, (val / max_val) * 100.0))
                    val_txt = html.escape(fmt.format(val))
                    cell_inner = (
                        '<div class="pkm-prog-wrap">'
                        f'<div class="pkm-prog-track"><div class="pkm-prog-fill" style="width:{pct:.1f}%;"></div></div>'
                        f'<span class="pkm-prog-num">{val_txt}</span>'
                        "</div>"
                    )
                elif kind == "badge":
                    txt = str(raw)
                    badge_cls = (
                        "pkm-badge-hi"
                        if any(tok in txt for tok in ("Qualified", "Direct", "HGT"))
                        else "pkm-badge-lo"
                    )
                    cell_inner = f'<span class="pkm-badge {badge_cls}">{html.escape(txt)}</span>'
                elif kind == "number":
                    val_txt = fmt.format(raw) if isinstance(raw, (int, float, np.integer, np.floating)) else str(raw)
                    cell_inner = f'<span class="pkm-num">{html.escape(val_txt)}</span>'
                else:
                    txt = str(raw)
                    cell_inner = html.escape(txt)

                cls_list = ["pkm-td"]
                if kind == "wrap":
                    cls_list.append("pkm-td-wrap")
                if is_hi:
                    cls_list.append("pkm-td-bold")
                tds.append(f'<td class="{" ".join(cls_list)}" style="text-align:{align};">{cell_inner}</td>')

            rows_html.append(f"<tr>{''.join(tds)}</tr>")

    wrap_style = f"max-height:{int(max_height_px)}px;overflow-y:auto;" if max_height_px else "overflow-x:auto;"
    table_html = (
        f'<div class="pkm-table-wrap" style="{wrap_style}">'
        '<table class="pkm-table">'
        f'<thead><tr>{"".join(ths)}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        "</table>"
        "</div>"
    )
    st.markdown(_strip_html(table_html), unsafe_allow_html=True)

    if max_rows is not None and len(df) > max_rows:
        st.caption(f"Displaying top {max_rows:,} of {len(df):,} matching records (full filtered set included in CSV export).")


def _chart_card(title: str, subtitle: str, svg_markup: str, legend_html: str = "") -> None:
    """Wrap an inline SVG inside a crisp white-and-blue editorial card."""
    sub_block = f'<div class="pkm-chart-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    leg_block = f'<div class="pkm-chart-legend">{legend_html}</div>' if legend_html else ""
    card = (
        '<div class="pkm-chart-card">'
        f'<div class="pkm-chart-title">{html.escape(title)}</div>'
        f"{sub_block}{leg_block}{svg_markup}"
        "</div>"
    )
    st.markdown(_strip_html(card), unsafe_allow_html=True)


def render_hbar_chart(
    df: pd.DataFrame,
    *,
    label_col: str,
    value_col: str,
    title: str,
    subtitle: str = "",
    x_label: str = "",
    x_min: float = 0.0,
    x_max: float | None = None,
    val_fmt: str = "{:.4f}",
    highlight_label: str | None = None,
    highlight_color: str = "#1E3A8A",
    bar_color: str = "#60A5FA",
    height_px: int = 300,
    left_margin: int = 135,
    tooltip_fn: Callable[[pd.Series], str] | None = None,
) -> None:
    """Render a crisp responsive horizontal bar chart in SVG."""
    plot_df = df.sort_values(value_col, ascending=False).reset_index(drop=True)
    n = len(plot_df)
    if n == 0:
        return

    w = 600
    h = max(height_px, 44 * n + 56)
    pad_l = left_margin
    pad_r = 64
    pad_t = 14
    pad_b = 42
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b

    vals = plot_df[value_col].astype(float).to_numpy()
    hi_val = float(vals.max())
    if x_max is None:
        x_max_use = hi_val * 1.12 if hi_val > 0 else 1.0
    else:
        x_max_use = float(x_max)
    span = max(x_max_use - x_min, 1e-6)

    def sx(v: float) -> float:
        clamped = max(x_min, min(x_max_use, float(v)))
        return pad_l + ((clamped - x_min) / span) * pw

    parts: list[str] = [
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)}" '
        'style="width:100%;height:auto;display:block;background:#FFFFFF;font-family:\'Atkinson Hyperlegible\',sans-serif;">'
    ]

    # Gridlines & X ticks
    ticks = np.linspace(x_min, x_max_use, 5)
    for t in ticks:
        tx = sx(float(t))
        parts.append(f'<line x1="{tx:.1f}" y1="{pad_t}" x2="{tx:.1f}" y2="{pad_t + ph}" stroke="#E2E8F0" stroke-width="1"/>')
        lbl = f"{t:.2f}" if x_max_use <= 1.5 else f"{t:,.0f}"
        parts.append(
            f'<text x="{tx:.1f}" y="{pad_t + ph + 15}" text-anchor="middle" fill="#475569" font-size="10.5">{lbl}</text>'
        )

    parts.append(f'<line x1="{pad_l}" y1="{pad_t + ph}" x2="{pad_l + pw}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    if x_label:
        parts.append(
            f'<text x="{pad_l + pw / 2:.1f}" y="{h - 6}" text-anchor="middle" fill="#1E3A8A" font-size="11.5" font-weight="700">{html.escape(x_label)}</text>'
        )

    slot = ph / n
    bar_h = max(12.0, min(26.0, slot * 0.62))
    for i, row in plot_df.iterrows():
        lbl_raw = str(row[label_col])
        lbl_disp = lbl_raw if len(lbl_raw) <= 21 else lbl_raw[:19] + "…"
        v = float(row[value_col])
        cy = pad_t + slot * (i + 0.5)
        by = cy - bar_h / 2.0
        bx = sx(v)
        bw = max(3.0, bx - pad_l)
        is_hi = highlight_label is not None and lbl_raw == highlight_label
        fill = highlight_color if is_hi else bar_color
        tip = tooltip_fn(row) if tooltip_fn is not None else f"{lbl_raw}: {val_fmt.format(v)}"

        parts.append(
            f'<text x="{pad_l - 8}" y="{cy + 4:.1f}" text-anchor="end" fill="{("#1E3A8A" if is_hi else "#0F172A")}" '
            f'font-size="11.5" font-weight="{("700" if is_hi else "400")}">{html.escape(lbl_disp)}</text>'
        )
        parts.append(
            f'<g><title>{html.escape(tip)}</title>'
            f'<rect x="{pad_l}" y="{by:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" rx="3" fill="{fill}"/>'
            f'</g>'
        )
        val_str = val_fmt.format(v)
        parts.append(
            f'<text x="{bx + 6:.1f}" y="{cy + 4:.1f}" text-anchor="start" fill="{("#1E3A8A" if is_hi else "#334155")}" '
            f'font-size="11" font-family="\'Fira Code\',monospace" font-weight="{("700" if is_hi else "500")}">{html.escape(val_str)}</text>'
        )

    parts.append("</svg>")
    _chart_card(title, subtitle, "".join(parts))


def render_gain_curve_chart(
    ks: np.ndarray,
    model_vals: np.ndarray,
    hist_vals: np.ndarray,
    rand_vals: np.ndarray,
    *,
    model_label: str,
    top_k: int,
    hits_at_k: int,
) -> None:
    """Render the 2026 cumulative finalist gain curve in crisp SVG."""
    w, h = 920, 300
    pad_l, pad_r, pad_t, pad_b = 58, 28, 18, 42
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    max_k = float(ks[-1])
    max_y = max(float(model_vals[-1]), float(hist_vals[-1]), 365.0)

    def sx(k: float) -> float:
        return pad_l + (k / max_k) * pw

    def sy(y: float) -> float:
        return pad_t + ph - (y / max_y) * ph

    # Sample every 5 points so SVG stays crisp and lightweight
    step_idx = np.unique(np.append(np.arange(0, len(ks), 5), len(ks) - 1))

    def poly(arr: np.ndarray) -> str:
        return " ".join(f"{sx(float(ks[i])):.1f},{sy(float(arr[i])):.1f}" for i in step_idx)

    parts: list[str] = [
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Cumulative Finalist Gain Curve (2026)" '
        'style="width:100%;height:auto;display:block;background:#FFFFFF;font-family:\'Atkinson Hyperlegible\',sans-serif;">'
    ]

    for ytick in [0, 100, 200, 300, 365]:
        yy = sy(ytick)
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + pw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" text-anchor="end" fill="#475569" font-size="10.5">{ytick}</text>')

    for xtick in [0, 200, 400, 600, 800, 1001]:
        xx = sx(xtick)
        parts.append(f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + ph}" stroke="#F1F5F9" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{pad_t + ph + 16}" text-anchor="middle" fill="#475569" font-size="10.5">{xtick}</text>')

    parts.append(f'<line x1="{pad_l}" y1="{pad_t + ph}" x2="{pad_l + pw}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    parts.append(f'<text x="{pad_l + pw / 2:.1f}" y="{h - 6}" text-anchor="middle" fill="#1E3A8A" font-size="11.5" font-weight="700">Reviewed Projects (K)</text>')
    parts.append(
        f'<text x="16" y="{pad_t + ph / 2:.1f}" text-anchor="middle" fill="#1E3A8A" font-size="11.5" font-weight="700" '
        f'transform="rotate(-90 16 {pad_t + ph / 2:.1f})">Finalists Covered</text>'
    )

    parts.append(f'<polyline fill="none" stroke="#94A3B8" stroke-width="1.8" stroke-dasharray="3 4" points="{poly(rand_vals)}"/>')
    parts.append(f'<polyline fill="none" stroke="#60A5FA" stroke-width="2.2" stroke-dasharray="7 4" points="{poly(hist_vals)}"/>')
    parts.append(f'<polyline fill="none" stroke="#1E40AF" stroke-width="2.8" points="{poly(model_vals)}"/>')

    # Vertical cutoff rule at Top-K
    kx = sx(float(top_k))
    ky = sy(float(hits_at_k))
    parts.append(f'<line x1="{kx:.1f}" y1="{pad_t}" x2="{kx:.1f}" y2="{pad_t + ph}" stroke="#1E3A8A" stroke-width="1.6" stroke-dasharray="4 4"/>')
    parts.append(f'<circle cx="{kx:.1f}" cy="{ky:.1f}" r="5" fill="#1E40AF" stroke="#FFFFFF" stroke-width="2"><title>K={top_k}: {hits_at_k} finalists covered</title></circle>')
    anchor = "start" if top_k < 750 else "end"
    lbl_x = kx + 8 if top_k < 750 else kx - 8
    parts.append(
        f'<text x="{lbl_x:.1f}" y="{max(pad_t + 14, ky - 8):.1f}" text-anchor="{anchor}" fill="#1E3A8A" '
        f'font-size="11.5" font-weight="700">K={top_k} · {hits_at_k} finalists</text>'
    )

    # Hover dots along model curve every 100 projects
    for k_pt in range(100, int(max_k), 100):
        idx = k_pt - 1
        px, py = sx(float(ks[idx])), sy(float(model_vals[idx]))
        tip = f"K={k_pt}: {model_label}={int(model_vals[idx])}, Campus={int(hist_vals[idx])}, Random={rand_vals[idx]:.0f}"
        parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="#1E40AF" opacity="0.75"><title>{html.escape(tip)}</title></circle>')

    parts.append("</svg>")

    legend = (
        f'<span><i style="background:#1E40AF;"></i>{html.escape(model_label)}</span>'
        '<span><i style="background:#60A5FA;"></i>Campus history (dashed)</span>'
        '<span><i style="background:#94A3B8;"></i>Random baseline (dotted)</span>'
    )
    _chart_card(
        "Cumulative Finalist Gain Curve (2026 Cohort)",
        "Comparison of finalists captured as review capacity K scales from 1 to 1,001 funded projects.",
        "".join(parts),
        legend_html=legend,
    )


def render_grouped_bar_chart(
    groups: Sequence[str],
    series: Sequence[tuple[str, Sequence[float], str]],
    *,
    title: str,
    subtitle: str = "",
    y_label: str = "",
    val_fmt: str = "{:,.0f}",
) -> None:
    """Render a vertical grouped bar chart in crisp SVG."""
    w, h = 580, 300
    pad_l, pad_r, pad_t, pad_b = 56, 20, 22, 42
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b

    all_vals = [float(v) for _, arr, _ in series for v in arr]
    max_v = max(all_vals) if all_vals else 1.0
    y_max = max_v * 1.16 if max_v > 0 else 1.0

    def sy(v: float) -> float:
        return pad_t + ph - (v / y_max) * ph

    parts: list[str] = [
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)}" '
        'style="width:100%;height:auto;display:block;background:#FFFFFF;font-family:\'Atkinson Hyperlegible\',sans-serif;">'
    ]

    for yt in np.linspace(0, y_max, 5):
        yy = sy(float(yt))
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + pw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        lbl = f"{yt:,.0f}" if y_max >= 20 else f"{yt:.1f}"
        parts.append(f'<text x="{pad_l - 7}" y="{yy + 4:.1f}" text-anchor="end" fill="#475569" font-size="10.5">{lbl}</text>')

    parts.append(f'<line x1="{pad_l}" y1="{pad_t + ph}" x2="{pad_l + pw}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    if y_label:
        parts.append(
            f'<text x="15" y="{pad_t + ph / 2:.1f}" text-anchor="middle" fill="#1E3A8A" font-size="11" font-weight="700" '
            f'transform="rotate(-90 15 {pad_t + ph / 2:.1f})">{html.escape(y_label)}</text>'
        )

    ng = len(groups)
    ns = len(series)
    slot_w = pw / max(ng, 1)
    cluster_w = slot_w * 0.74
    bar_w = max(8.0, (cluster_w - (ns - 1) * 4.0) / max(ns, 1))

    for gi, grp in enumerate(groups):
        gx0 = pad_l + gi * slot_w + (slot_w - cluster_w) / 2.0
        parts.append(
            f'<text x="{pad_l + (gi + 0.5) * slot_w:.1f}" y="{pad_t + ph + 18}" text-anchor="middle" '
            f'fill="#0F172A" font-size="11.5" font-weight="700">{html.escape(str(grp))}</text>'
        )
        for si, (s_name, s_vals, s_col) in enumerate(series):
            val = float(s_vals[gi])
            bx = gx0 + si * (bar_w + 4.0)
            by = sy(val)
            bh = max(2.0, (pad_t + ph) - by)
            val_txt = val_fmt.format(val)
            tip = f"{grp} · {s_name}: {val_txt}"
            parts.append(
                f'<g><title>{html.escape(tip)}</title>'
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="{s_col}"/>'
                f'</g>'
            )
            parts.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 5:.1f}" text-anchor="middle" fill="#334155" '
                f'font-size="9.5" font-family="\'Fira Code\',monospace">{html.escape(val_txt)}</text>'
            )

    parts.append("</svg>")
    legend = "".join(f'<span><i style="background:{col};"></i>{html.escape(name)}</span>' for name, _, col in series)
    _chart_card(title, subtitle, "".join(parts), legend_html=legend)


def render_line_chart(
    df: pd.DataFrame,
    *,
    x_col: str,
    y_col: str,
    title: str,
    subtitle: str = "",
    x_label: str = "",
    y_label: str = "",
) -> None:
    """Render a connected scatter/line chart in crisp SVG."""
    plot_df = df.sort_values(x_col).reset_index(drop=True)
    if len(plot_df) == 0:
        return

    w, h = 560, 270
    pad_l, pad_r, pad_t, pad_b = 54, 26, 20, 42
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b

    xs = plot_df[x_col].astype(float).to_numpy()
    ys = plot_df[y_col].astype(float).to_numpy()
    x_min, x_max = float(xs.min()) - 4, float(xs.max()) + 4
    y_min, y_max = max(0.0, float(ys.min()) - 6), float(ys.max()) + 6

    def sx(v: float) -> float:
        return pad_l + ((v - x_min) / max(x_max - x_min, 1e-6)) * pw

    def sy(v: float) -> float:
        return pad_t + ph - ((v - y_min) / max(y_max - y_min, 1e-6)) * ph

    parts: list[str] = [
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)}" '
        'style="width:100%;height:auto;display:block;background:#FFFFFF;font-family:\'Atkinson Hyperlegible\',sans-serif;">'
    ]
    for yt in np.linspace(y_min, y_max, 5):
        yy = sy(float(yt))
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + pw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l - 7}" y="{yy + 4:.1f}" text-anchor="end" fill="#475569" font-size="10.5">{yt:.0f}</text>')

    for xt in np.linspace(float(xs.min()), float(xs.max()), 5):
        xx = sx(float(xt))
        parts.append(f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + ph}" stroke="#F1F5F9" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{pad_t + ph + 16}" text-anchor="middle" fill="#475569" font-size="10.5">{xt:.0f}</text>')

    parts.append(f'<line x1="{pad_l}" y1="{pad_t + ph}" x2="{pad_l + pw}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + ph}" stroke="#CBD5E1" stroke-width="1.2"/>')
    if x_label:
        parts.append(f'<text x="{pad_l + pw / 2:.1f}" y="{h - 6}" text-anchor="middle" fill="#1E3A8A" font-size="11.5" font-weight="700">{html.escape(x_label)}</text>')
    if y_label:
        parts.append(
            f'<text x="16" y="{pad_t + ph / 2:.1f}" text-anchor="middle" fill="#1E3A8A" font-size="11" font-weight="700" '
            f'transform="rotate(-90 16 {pad_t + ph / 2:.1f})">{html.escape(y_label)}</text>'
        )

    pts = " ".join(f"{sx(float(x)):.1f},{sy(float(y)):.1f}" for x, y in zip(xs, ys))
    parts.append(f'<polyline fill="none" stroke="#1E40AF" stroke-width="2.6" points="{pts}"/>')

    for i, row in plot_df.iterrows():
        px, py = sx(float(row[x_col])), sy(float(row[y_col]))
        tip = f"Min={row.get('Minimum', '')} | Campuses={int(row[x_col])} | Finalists={int(row[y_col])}"
        parts.append(
            f'<g><title>{html.escape(tip)}</title>'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="#1E40AF" stroke="#FFFFFF" stroke-width="2"/>'
            f'</g>'
        )
        if i in (0, len(plot_df) - 1, len(plot_df) // 2):
            parts.append(
                f'<text x="{px:.1f}" y="{py - 9:.1f}" text-anchor="middle" fill="#1E3A8A" '
                f'font-size="10" font-family="\'Fira Code\',monospace">{int(row[x_col])}, {int(row[y_col])}</text>'
            )

    parts.append("</svg>")
    _chart_card(title, subtitle, "".join(parts))
