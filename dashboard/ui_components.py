import base64
import json
from pathlib import Path

import streamlit as st

from dashboard.pkm_engine import (
    CODE,
    COLD,
    EXAMPLE_TITLES,
    OUT,
    SCHEME_DESCRIPTIONS,
    TARGET,
    ranked_indices,
    read_csv,
)

UI = Path(__file__).parent
ASSETS = UI / "assets"


# component assets


def encoded(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def load_ui():
    fonts = ""
    for path in sorted(ASSETS.glob("*.woff2")):
        family, spec = path.stem.split("-latin-")
        fonts += f"@font-face{{font-family:'{family.replace('-', ' ').title()}';font-weight:{spec.split('-')[0]};font-display:swap;src:url(data:font/woff2;base64,{encoded(path)}) format('woff2')}}"
    st.html(f"""<style>{fonts}
    .stApp, [data-testid="stAppViewContainer"] {{background:#f3f6fa}}
    [data-testid="stHeader"],[data-testid="stDecoration"],#MainMenu,footer {{display:none}}
    [data-testid="stMainBlockContainer"] {{padding:0!important;max-width:none!important}}
    [data-testid="stMainBlockContainer"] > div > div {{gap:0}}
    </style>""")
    return st.components.v2.component(
        "pkmgraph_studio",
        html='<div id="studio"></div>',
        css=(UI / "studio.css").read_text(encoding="utf-8")
        + "\n"
        + (UI / "graph.css").read_text(encoding="utf-8"),
        js=(UI / "studio.js").read_text(encoding="utf-8")
        + "\n"
        + (UI / "graph.js").read_text(encoding="utf-8"),
    )


# data preparation


def records(frame):
    return json.loads(frame.to_json(orient="records", double_precision=15))


def snapshot(eng):
    frame = eng.org
    df = eng.df
    metadata = json.loads((OUT / "run_metadata.json").read_text(encoding="utf-8"))
    inventory = read_csv(OUT / "graph_inventory.csv")
    rows = [
        "project_id",
        "funding_title",
        "scheme",
        "Institution",
        CODE,
        TARGET,
        "Topic",
        "Low topic margin",
        "Priority theme",
        "Theme evidence",
        "Domains",
        "Methods",
        "Review",
        "Suggested domains",
        "Suggested methods",
        "Additional tags",
        "Scheme candidates",
        "Scheme flag",
        "Rank",
        "Score selection",
        "Campus scenario",
    ]
    cohorts = []
    for year, group in [(0, df), *df.groupby("year")]:
        counts = group.groupby("scheme")[TARGET].agg(["size", "sum", "mean"]).reset_index()
        campus = group.groupby("institution_code").agg(
            name=("institution_name", "last"), projects=(TARGET, "size"), finalists=(TARGET, "sum")
        )
        lengths = group.funding_title.str.split().str.len()
        cohorts.append(
            {
                "year": int(year),
                "n": len(group),
                "hits": int(group[TARGET].sum()),
                "campuses": len(campus),
                "length": float(lengths.median()),
                "schemes": records(counts),
                "byScheme": {
                    k: records(
                        g.groupby("institution_code")
                        .agg(
                            name=("institution_name", "last"),
                            projects=(TARGET, "size"),
                            finalists=(TARGET, "sum"),
                        )
                        .sort_values("projects", ascending=False)
                        .reset_index()
                    )
                    for k, g in group.groupby("scheme")
                },
                "institutions": records(campus.sort_values("projects", ascending=False).reset_index()),
            }
        )
    return {
        "icons": json.loads((ASSETS / "icons.json").read_text()),
        "year": eng.year,
        "k": eng.k,
        "leader": eng.leader,
        "best": eng.models[0],
        "models": records(eng.results),
        "allResults": eng.results.to_csv(index=False),
        "projects": records(frame[rows]),
        "order": [ranked_indices(frame, m).tolist() for m in eng.models],
        "history": frame[CODE]
        .map(df.loc[df.year.lt(eng.year), CODE].value_counts())
        .fillna(0)
        .astype(int)
        .tolist(),
        "prob": [frame[m + " probability"].tolist() for m in eng.models],
        "score": [frame[m + " score"].tolist() for m in eng.models],
        "cohorts": cohorts,
        "annual": records(eng.cohorts),
        "schemes": eng.schemes,
        "plan": records(eng.plan),
        "reach": records(eng.reach),
        "comparison": eng.comparison.to_dict(),
        "ablation": records(eng.ablation),
        "demand": records(eng.demand),
        "topics": records(eng.cards),
        "uncertainty": records(eng.uncertainty),
        "themes": records(eng.themes),
        "examples": EXAMPLE_TITLES,
        "cold": COLD,
        "descriptions": SCHEME_DESCRIPTIONS,
        "institutions": sorted(df.drop_duplicates(CODE, keep="last").institution_name.unique()),
        "graph": records(inventory.loc[inventory.Year.eq(eng.year)]),
        "seeds": metadata["seeds"],
        "folds": metadata["validation"],
        "neighbors": metadata["semantic_neighbors"],
        "topicView": metadata["topic_view"],
        "votes": metadata["votes_per_view"],
        "near": metadata["neighbors_per_view"],
    }


# title diagnostics


def evaluate(model, request):
    title = str(request.get("title", "")).strip()[:800]
    scheme = str(request.get("scheme", ""))
    name = str(request.get("institution", ""))
    if (
        len(title.split()) < 2
        or scheme not in model.eng.schemes
        or (name not in model.inst and name != COLD)
    ):
        raise ValueError("Enter a title, a valid scheme and an institution from the list.")
    res = model.evaluate(title, scheme, name)
    cols = ["year", "funding_title", "institution_name", "scheme", "similarity", TARGET]
    for key in ["all_neighbors", "same_neighbors"]:
        res[key] = records(res[key][cols])
    res["words"] = records(res["words"])
    res["history"] = res["history"].to_dict() if res["history"] is not None else None
    res["lengths"] = model.lengths.tolist()
    res["stats"] = model.stats.loc[scheme].to_dict()
    res["input"] = {"title": title, "scheme": scheme, "institution": name}
    return json.loads(json.dumps(res, default=lambda v: v.item(), allow_nan=False))
