from __future__ import annotations

import argparse
import json
import sys
import textwrap
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from dashboard.pkm_engine import (
    CODE,
    EMB,
    OUT,
    TARGET,
    PKMEngine,
    ranked_indices,
    read_csv,
    require,
)

REFERENCE = ROOT / "data/reference/project_reference_alignment.csv"
LIVE = ROOT / "dashboard/live"
EXAMPLE = "PKM-2026-0921"
DEFAULT_PNG = OUT / "classification_subgraph.png"

# graph reconstruction


def nearest(vectors, k):
    n = len(vectors)
    require(n > k, "Insufficient projects in this year")
    vectors = vectors.astype(np.float64)
    indices = np.empty((n, k), np.int32)
    cosines = np.empty((n, k), np.float64)
    for start in range(0, n, 192):
        ids = np.arange(start, min(n, start + 192))
        sim = vectors[ids] @ vectors.T
        sim[np.arange(len(ids)), ids] = -np.inf
        keys = np.argsort(-sim, axis=1, kind="stable")[:, :k]
        indices[ids] = keys
        cosines[ids] = np.take_along_axis(sim, keys, axis=1)
    return indices, cosines


def audit_models(eng):
    actual = eng.org[TARGET].to_numpy(bool)
    for row in eng.results.itertuples():
        probability = eng.org[row.Model + " probability"].to_numpy()
        require(np.all((probability >= 0) & (probability <= 1)), "Invalid probability")
        pred = probability >= row.Threshold
        observed = tuple(
            int(mask.sum()) for mask in (actual & pred, ~actual & pred, ~actual & ~pred, actual & ~pred)
        )
        require(observed == (row.TP, row.FP, row.TN, row.FN), f"Class counts differ for {row.Model}")


def graph_data(eng, years=None):
    audit_models(eng)
    years = list(years) if years is not None else sorted(eng.df.year.unique().tolist())
    inventory = read_csv(OUT / "graph_inventory.csv")
    selection = json.loads((OUT / "model_selection.json").read_text(encoding="utf-8"))
    k = selection["neighbors"]
    reference = read_csv(REFERENCE).set_index("Project ID", verify_integrity=True).loc[eng.df.project_id]
    require(np.array_equal(reference.Year, eng.df.year), "Reference years differ")
    features = LIVE / "features.npz"
    digest = json.loads((LIVE / "manifest.json").read_text(encoding="utf-8"))[features.name]
    require(sha256(features.read_bytes()).hexdigest() == digest, "Graph feature checksum differs")
    with np.load(features, allow_pickle=False) as raw:
        require(np.array_equal(raw["ids"], eng.df.project_id), "Feature IDs differ")
        test_edges = raw["edges"]
        test_topics = raw["topic"] + 1
        project = raw["project"]
        history = raw["history"]
        centers = raw["themes"]
        authority = raw["authority"]
        scheme_id = raw["scheme"]
    with np.load(EMB / "project_title_embeddings.npz", allow_pickle=False) as archive:
        ids = pd.Index(archive["project_ids"].astype(str))
        positions = ids.get_indexer(eng.df.project_id)
        require(ids.is_unique and (positions >= 0).all(), "Unmatched embedding IDs")
        text = normalize(archive["vectors"][positions].astype("f"))
    ids_for_scheme = dict(zip(eng.df.scheme, scheme_id))
    require(np.array_equal(eng.df.scheme.map(ids_for_scheme), scheme_id), "Inconsistent scheme indices")
    annual = {}
    for y in years:
        rows = eng.df.loc[eng.df.year.eq(y)]
        require(len(rows) > 0, f"Unknown year {y}")
        ix = rows.index.to_numpy()
        members = eng.members.iloc[ix]
        require(np.array_equal(members.project_id, rows.project_id), "Membership IDs differ")
        topics = members.Topic.to_numpy(int)
        codes, campuses = pd.factorize(rows[CODE], sort=False)
        n = len(rows)
        with threadpool_limits(limits=1, user_api="blas"):
            peers, sim = nearest(text[ix], k)
        if y == eng.year:
            require(np.array_equal(rows.project_id, eng.org.project_id), "Prediction order differs")
            require(np.array_equal(test_edges, peers), "Semantic graph differs from exported graph")
            require(np.array_equal(test_topics, topics), "Topic edges differ")
        counts = {
            "project": n,
            "institution": len(campuses),
            "scheme": len(ids_for_scheme),
            "topic": len(centers),
        }
        expected = {
            (a, b, c): (counts[a], counts[c], n * k if a == c else n) for a, b, c in selection["edge_types"]
        }
        observed = {
            (r.Source, r.Relation, r.Target): (r.Source_nodes, r.Target_nodes, r.Edges)
            for r in inventory.loc[inventory.Year.eq(y)].itertuples()
        }
        require(observed == expected and len(expected) == 7, f"Graph inventory differs for {y}")
        require(np.all((topics >= 1) & (topics <= len(centers))), "Topic index outside graph")
        past = (
            eng.df[eng.df.year.lt(y)]
            .groupby(CODE)[TARGET]
            .agg(["size", "sum"])
            .reindex(campuses, fill_value=0)
        )
        campus_names = (
            rows.drop_duplicates(CODE, keep="last").set_index(CODE).loc[campuses].institution_name
        )
        values = reference.iloc[ix][["Own scheme cosine", "Own scheme margin", "Last PIMNAS theme cosine"]]
        refs = values.round(6).astype(object).where(values.notna(), None).values.tolist()
        names = rows.funding_title.to_list()
        campus_rows = [
            [str(c), name, int(t), int(h)] for c, name, (t, h) in zip(campuses, campus_names, past.values)
        ]
        data = {
            "ids": rows.project_id.tolist(),
            "titles": names,
            "scheme": rows.scheme.tolist(),
            "campus": codes.tolist(),
            "institutions": campus_rows,
            "authority": authority[ix].tolist(),
            "topic": topics.tolist(),
            "second": members.Second.astype(int).tolist(),
            "weights": members.Primary_weight.round(6).tolist(),
            "margins": members.Margin.round(6).tolist(),
            "actual": rows[TARGET].astype(int).tolist(),
            "alignment": refs,
            "hasTheme": reference.iloc[ix]["Last PIMNAS theme available"].fillna(0).astype(int).tolist(),
            "peers": peers.tolist(),
            "similarity": sim.round(6).tolist(),
            "counts": counts,
            "edges": sum(t[2] for t in observed.values()),
        }
        if y == eng.year:
            data["inputs"] = project.astype(float).round(6).tolist()
            data["campusInputs"] = (
                pd.DataFrame(history).groupby(codes).mean().to_numpy(float).round(6).tolist()
            )
        annual[int(y)] = data
    return {
        "years": annual,
        "schemeIds": {k: int(v) for k, v in ids_for_scheme.items()},
        "centers": centers.astype(float).round(6).tolist(),
        "sample": EXAMPLE,
    }


# notebook styling

COLORS = {
    "ink": "#173052",
    "blue": "#2C65A7",
    "teal": "#00877F",
    "gold": "#B76721",
    "muted": "#62748B",
    "light": "#E6EDF6",
    "paper": "#FFFFFF",
}

STYLE = {
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "font.family": "DejaVu Sans",
    "font.size": 12,
    "axes.titlesize": 16,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.labelcolor": COLORS["ink"],
    "text.color": COLORS["ink"],
    "xtick.color": COLORS["muted"],
    "ytick.color": COLORS["muted"],
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": COLORS["light"],
    "grid.color": COLORS["light"],
    "axes.axisbelow": True,
    "legend.frameon": False,
    "figure.dpi": 110,
    "savefig.dpi": 160,
}


# classification figure


def render(eng, project_id, model, output):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import FancyArrowPatch
    from matplotlib.ticker import PercentFormatter

    y = eng.year
    data = graph_data(eng, [y])["years"][y]
    if project_id not in data["ids"]:
        raise ValueError(f"Choose an ID from predictions.csv for {y}")
    i = data["ids"].index(project_id)
    row = eng.results.set_index("Model").loc[model]
    p = eng.org[model + " probability"].to_numpy()
    predicted = p >= row.Threshold
    rank = ranked_indices(eng.org, model).tolist().index(i) + 1
    actual = data["actual"]
    peers = data["peers"][i]
    campus = data["institutions"][data["campus"][i]]
    group = data["topic"][i]
    words = eng.cards.set_index("Group").loc[group, "Selected keywords"]
    signals = data["alignment"][i]
    ink, blue, teal, gold, muted, light, paper = (
        COLORS[key] for key in ("ink", "blue", "teal", "gold", "muted", "light", "paper")
    )

    def outcome(flag):
        return "Finalist" if flag else "Funded only"

    def score(value):
        return "n/a" if value is None else f"{value:.3f}"

    def short_id(j):
        return data["ids"][j].split("-")[-1]

    def node(pos, j, size):
        graph.scatter(
            *pos,
            s=size**2,
            facecolor=blue if predicted[j] else paper,
            edgecolor=blue,
            linewidth=1.8,
            zorder=4,
        )
        if actual[j]:
            graph.scatter(
                *pos, s=76 if j == i else 40, color=gold, edgecolor=paper, linewidth=1.1, zorder=6
            )

    def connect(pos, color, both=False):
        graph.add_patch(
            FancyArrowPatch(
                pos,
                center,
                arrowstyle="<|-|>" if both else "-|>",
                shrinkA=17 if both else 12,
                shrinkB=39,
                mutation_scale=13,
                color=color,
                lw=1.6 if both else 1.25,
                alpha=0.92 if both else 0.55,
            )
        )

    with plt.rc_context(STYLE):
        fig, (graph, chart) = plt.subplots(
            1, 2, figsize=(15, 8.35), gridspec_kw={"width_ratios": [1.58, 1]}
        )
        fig.subplots_adjust(left=0.025, right=0.922, top=0.772, bottom=0.185, wspace=0.055)
        fig.suptitle(
            f"PIMNAS {y} node classification for {project_id}",
            x=0.031,
            y=0.977,
            fontsize=19,
            weight="bold",
            ha="left",
        )
        fig.text(0.97, 0.957, model, ha="right", va="center", color=blue, fontsize=14, weight="bold")
        title = textwrap.fill(data["titles"][i], width=120, max_lines=2, placeholder="…")
        fig.text(0.031, 0.92, title, color=muted, va="top", fontsize=11, linespacing=1.38, parse_math=False)
        n = len(peers)
        ys = np.arange(n)[::-1]
        mid = (n - 1) / 2
        center = (5.32, mid)
        graph.set(xlim=(0, 10), ylim=(-0.55, n - 0.45))
        graph.axis("off")
        graph.set_title("Project neighborhood", x=0.012, pad=15)
        chart.set_title("Neighbor predictions", pad=15)
        for j, yp in zip(peers, ys):
            pos = (8.78, yp)
            connect(pos, blue)
            node(pos, j, 18)
            graph.text(
                9.08, yp, short_id(j), va="center", fontsize=11, weight="bold" if predicted[j] else "normal"
            )
        graph.text(7.36, n - 0.48, "Similar titles", ha="center", color=muted, fontsize=11)
        scheme = data["scheme"][i]
        theme = score(signals[2]) if data["hasTheme"][i] else "n/a"
        hubs = [
            (
                "Institution",
                textwrap.fill(campus[1], 19, max_lines=3, placeholder="…"),
                "s",
                teal,
                "submitted by",
                mid + 3.45,
            ),
            ("Scheme", scheme, "H", ink, "belongs to", mid),
            (
                f"Topic {group}",
                textwrap.fill(words, 19, max_lines=4, placeholder="…"),
                "D",
                gold,
                "addresses",
                mid - 3.45,
            ),
        ]
        for name, caption, marker, color, relation, yp in hubs:
            pos = (2.45, yp)
            connect(pos, color, True)
            graph.scatter(*pos, s=405, marker=marker, facecolor=color, edgecolor=paper, lw=1.2, zorder=4)
            graph.text(2.1, yp + 0.09, name, ha="right", va="bottom", weight="bold", color=color)
            graph.text(2.1, yp - 0.08, caption, ha="right", va="top", fontsize=10.5, parse_math=False)
            ratio = 0.415
            graph.text(
                pos[0] + ratio * (center[0] - pos[0]),
                yp + ratio * (mid - yp),
                relation,
                fontsize=10.5,
                color=color,
                va="center",
                ha="center",
                bbox={"facecolor": paper, "edgecolor": "none", "pad": 1.6},
            )
        node(center, i, 70)
        for dy, txt, sz in ((0.36, short_id(i), 14), (-0.38, f"{p[i]:.2%}", 10.5)):
            graph.text(
                center[0],
                mid + dy,
                txt,
                ha="center",
                va="center",
                weight="bold",
                fontsize=sz,
                color=paper if predicted[i] else ink,
                zorder=7,
            )
        graph.text(
            center[0], mid + 1.35, "Target project", weight="bold", ha="center", va="bottom", fontsize=11.5
        )
        graph.text(
            center[0],
            mid - 1.33,
            outcome(predicted[i]),
            ha="center",
            va="top",
            fontsize=12,
            weight="bold",
            color=blue,
        )
        graph.text(
            center[0],
            mid - 1.86,
            f"Rank {rank:,} of {len(p):,}",
            ha="center",
            va="top",
            fontsize=10.5,
            color=muted,
        )
        cap = min(1, max(0.5, np.ceil((max(p[peers].max(), row.Threshold) + 0.035) * 10) / 10))
        step = 0.1 if cap <= 0.65 else 0.2
        chart.set_ylim(graph.get_ylim())
        chart.set_xlim(0, cap)
        chart.set_xticks(np.arange(0, cap + 0.001, step))
        chart.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        chart.tick_params(axis="x", labelsize=10, length=0, pad=6)
        chart.grid(axis="x")
        chart.set_yticks([])
        chart.barh(
            ys,
            p[peers],
            height=0.48,
            color=[blue if predicted[j] else light for j in peers],
            edgecolor=blue,
            linewidth=0.85,
        )
        chart.axvline(row.Threshold, color=ink, linestyle=(0, (4, 3)), lw=1.4)
        chart.annotate(
            f"Threshold {row.Threshold:.1%}",
            (row.Threshold, 1.015),
            xycoords=("data", "axes fraction"),
            ha="center"
            if 0.2 * cap < row.Threshold < 0.82 * cap
            else ("left" if row.Threshold <= 0.2 * cap else "right"),
            va="bottom",
            color=muted,
            fontsize=10.5,
        )
        for j, yp in zip(peers, ys):
            chart.text(
                1.14,
                yp,
                f"{p[j]:.1%}",
                transform=chart.get_yaxis_transform(),
                va="center",
                ha="right",
                weight="bold",
                fontsize=11,
                color=blue if predicted[j] else muted,
            )
        chart.set_xlabel("Predicted probability of qualifying", labelpad=7)
        legend = [
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                markerfacecolor=fill,
                markeredgecolor=edge,
                markersize=sz,
                label=txt,
            )
            for fill, edge, sz, txt in [
                (blue, blue, 11, "Predicted finalist"),
                (paper, blue, 11, "Predicted funded only"),
                (gold, gold, 7, "Actual finalist"),
            ]
        ]
        graph.legend(
            handles=legend,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.055),
            fontsize=10.8,
            ncol=3,
            handletextpad=0.25,
            columnspacing=1.2,
        )
        fig.add_artist(Line2D([0.03, 0.97], [0.09, 0.09], color=light, transform=fig.transFigure))
        fig.text(
            0.03,
            0.053,
            f"Observed outcome   {outcome(actual[i])}     ·     Prior campus projects   {campus[2]}     ·     Topic weight   {data['weights'][i]:.1%}     ·     Guideline cosine   {score(signals[0])}     ·     Prior theme cosine   {theme}",
            fontsize=11,
            weight="bold",
        )
        fig.text(
            0.03,
            0.016,
            "Neighbors are ordered by title similarity, highest first. Double arrows show membership in both directions. Project labels use the last four ID digits.",
            fontsize=10.5,
            color=muted,
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, bbox_inches="tight", pad_inches=0.22)
        plt.close(fig)


# command line

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Plot the incoming neighborhood of a tested PKM project.")
    parser.add_argument("--project", default=EXAMPLE)
    parser.add_argument("--model", default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_PNG)
    args = parser.parse_args()
    eng = PKMEngine()
    if args.model and args.model not in eng.models:
        parser.error("Unknown model. See final_results.csv")
    render(eng, args.project, args.model or eng.leader, args.output)
    print(args.output)
