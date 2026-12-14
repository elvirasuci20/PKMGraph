from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

# repository paths

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "PKMGraph_output"
MASTER = ROOT / "data/raw/PKMGraph_Master_2022_2026.csv"
EMB = ROOT / "data/embeddings"
WORDS = ROOT / "eda/tables/04_kata_pembeda_logodds.csv"
TARGET = "pimnas_qualified"
CODE = "institution_code_source"
COLD = "Other / New Institution (Cold-Start)"
SCHEME_DESCRIPTIONS = {
    "PKM-RE": "Exact Sciences Research — experimental or laboratory scientific inquiry",
    "PKM-RSH": "Social Sciences & Humanities Research — social, cultural, legal, or behavioral study",
    "PKM-K": "Entrepreneurship — commercial product or service innovation for market entry",
    "PKM-PM": "Community Service — empowerment or applied solutions for non-profit partners",
    "PKM-PI": "Technology Application — science and engineering transfer for SMEs or industry",
    "PKM-KC": "Constructive Creation — functional prototype, hardware, or software system design",
    "PKM-KI": "Innovative Work — market-ready functional product or scalable technological work",
    "PKM-VGK": "Constructive Idea Video — strategic national or SDG-aligned concept visualization",
}


EXAMPLE_TITLES = [
    {
        "label": "PKM-KC · IoT & ML Water Monitoring",
        "title": "Sistem Monitoring Kualitas Air Tambak Udang Vaname Terintegrasi IoT dan Machine Learning untuk Deteksi Dini Penurunan Oksigen Terlarut",
        "scheme": "PKM-KC",
        "institution": "Institut Teknologi Sepuluh Nopember",
    },
    {
        "label": "PKM-RE · Nanocomposite Hydrogel",
        "title": "Sintesis Hidrogel Biodegradable Nanokomposit Kitosan-Ekstrak Daun Kelor untuk Penghantaran Obat Luka Diabetik Terintegrasi",
        "scheme": "PKM-RE",
        "institution": "Universitas Gadjah Mada",
    },
    {
        "label": "PKM-PM · Inclusive Tactile Literacy",
        "title": "Pendampingan Kemandirian Literasi Numerasi Anak Tunanetra melalui Media Pembelajaran Taktil Interaktif di Panti Asuhan",
        "scheme": "PKM-PM",
        "institution": "Universitas Negeri Surabaya",
    },
    {
        "label": "PKM-K · Generic Short Title (Test)",
        "title": "Permen Gizi Tepung Daun Sehat",
        "scheme": "PKM-K",
        "institution": "Other / New Institution (Cold-Start)",
    },
]


# data checks


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path):
    return pd.read_csv(path, dtype={CODE: str, "institution_code": str}, float_precision="round_trip")


def aligned(frame, ids, name):
    indexed = frame.set_index("project_id", verify_integrity=True)
    require(len(indexed) == len(ids) and ids.isin(indexed.index).all(), f"Project IDs differ in {name}")
    return indexed.loc[ids].reset_index()


def signature():
    files = [MASTER, WORDS, EMB / "project_title_embeddings.npz", EMB / "theme_embeddings.npz"]
    files.extend(sorted(OUT.glob("*.csv")))
    files.extend(sorted(OUT.glob("*.json")))
    files.extend(sorted(p for p in (ROOT / "dashboard/live").rglob("*") if p.is_file()))
    return tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files)


# review selection


def ranked_indices(frame, model):
    return np.lexsort((frame["_tie"].to_numpy(), -frame[model + " score"].to_numpy()))


def select_queue(frame, model, k, strategy="Global ranking", minimum=0):
    require(1 <= k <= len(frame), "Review budget outside cohort")
    order = ranked_indices(frame, model)
    ranked = frame.iloc[order]
    if strategy == "Minimum campuses":
        first = np.flatnonzero(~ranked[CODE].duplicated().to_numpy())
        require(0 <= minimum <= min(k, len(first)), "Invalid campus target")
        reserved = order[first[:minimum]]
        chosen = np.r_[reserved, order[~np.isin(order, reserved)][: k - minimum]]
    elif strategy == "Proportional by scheme":
        counts = ranked.groupby("scheme").size()
        exact = counts * k / len(frame)
        quota = np.floor(exact).astype(int)
        extra = (exact - quota).sort_values(ascending=False, kind="stable").head(k - int(quota.sum()))
        quota.loc[extra.index] += 1
        chosen = order[(ranked.groupby("scheme").cumcount() < ranked.scheme.map(quota)).to_numpy()]
    else:
        require(strategy == "Global ranking", "Unknown strategy")
        chosen = order[:k]
    mask = np.zeros(len(frame), dtype=bool)
    mask[chosen] = True
    require(mask.sum() == k, "Review budget mismatch")
    return order, mask


# organizer results


class PKMEngine:
    def __init__(self):
        def table(name):
            return read_csv(OUT / (name + ".csv"))

        selection = json.loads((OUT / "analysis_selection.json").read_text(encoding="utf-8"))
        self.leader = selection["model"]
        self.year = int(selection["year"])
        self.results = table("final_results").sort_values("Rank").reset_index(drop=True)
        self.models = self.results.Model.tolist()
        self.best = self.results.iloc[0]
        self.k = int(self.best.K)
        require(
            self.best.Model == self.leader
            and self.best.AP == self.results.AP.max()
            and np.isclose(self.best.AP, selection["AP"]),
            "Inconsistent AP leader",
        )
        self.df = read_csv(MASTER).sort_values(["year", "project_id"]).reset_index(drop=True)
        require(self.df.project_id.is_unique and self.df[TARGET].isin([0, 1]).all(), "Invalid master")
        self.schemes = sorted(self.df.scheme.unique())
        self.cohorts = table("02_cohorts").sort_values("Year")
        observed = self.df.groupby("year")[TARGET].agg(["size", "sum"])
        require(
            np.array_equal(observed.index, self.cohorts.Year)
            and np.array_equal(observed.values, self.cohorts[["Projects", "Finalists"]].values),
            "Master and cohort totals differ",
        )
        test = self.df.loc[self.df.year.eq(self.year)].reset_index(drop=True)
        ids = test.project_id
        pred = aligned(table("predictions"), ids, "predictions")
        portfolio = aligned(table("organizer_portfolio"), ids, "organizer_portfolio")
        routing = aligned(table("reviewer_routing"), ids, "reviewer_routing")
        require(portfolio[routing.columns].equals(routing), "Reviewer profiles differ from portfolio")
        require(
            test[["scheme", CODE, TARGET]].equals(pred[["scheme", CODE, TARGET]])
            and portfolio.Model.eq(self.leader).all()
            and portfolio.Institution.equals(test.institution_name)
            and portfolio.funding_title.equals(test.funding_title)
            and portfolio.scheme.equals(test.scheme),
            "Portfolio, master and predictions differ",
        )
        columns = [m + suffix for m in self.models for suffix in (" score", " probability")]
        require(np.isfinite(pred[columns]).all().all(), "Missing prediction values")
        self.org = pd.concat([portfolio, pred[[CODE, TARGET] + columns]], axis=1)
        self.org["_tie"] = ids.map(lambda v: hashlib.sha256(v.encode()).hexdigest())
        order, chosen = select_queue(self.org, self.leader, self.k)
        require(
            np.array_equal(self.org.Rank.iloc[order], np.arange(1, len(ids) + 1))
            and np.array_equal(chosen, self.org["Score selection"])
            and np.allclose(self.org["Qualification probability"], pred[self.leader + " probability"]),
            "Rank or probability differs from organizer portfolio",
        )
        for row in self.results.itertuples():
            indices = ranked_indices(self.org, row.Model)[: row.K]
            require(test[TARGET].iloc[indices].sum() == row.Hits, f"Top-K mismatch for {row.Model}")
        self.plan = table("scheme_planning")
        self.uncertainty = table("scheme_uncertainty")
        self.reach = table("outreach_leader")
        self.ablation = table("component_ablation")
        self.comparison = table("family_comparison").iloc[0]
        self.demand = table("reviewer_demand")
        self.cards = table("topic_cards")
        self.members = aligned(table("topic_memberships"), self.df.project_id, "topic_memberships")
        self.themes = table("annual_theme_sources")
        self.themes = self.themes[self.themes.Year.eq(self.year)].sort_values("Theme ID")
        self.taxonomy = table("taxonomy")
        self.dictionary = json.loads((OUT / "dictionary.json").read_text(encoding="utf-8"))
        require(
            self.ablation.Model.eq(self.leader).all()
            and self.leader in (self.comparison["Graph model"], self.comparison["Control model"]),
            "Model comparison and selection differ",
        )
        actual_plan = self.org.groupby("scheme").agg(
            Projects=("project_id", "size"),
            Expected=("Qualification probability", "sum"),
            Observed=(TARGET, "sum"),
        )
        require(
            np.allclose(
                actual_plan, self.plan.set_index("scheme").loc[actual_plan.index, actual_plan.columns]
            ),
            "Scheme totals differ from predictions",
        )
        require(
            np.array_equal(self.members.Topic[self.df.year.eq(self.year)], self.org.Topic),
            "Topic labels differ from portfolio",
        )
        expected_minimum = self.reach.iloc[(self.reach.Minimum - self.k * 0.2).abs().argmin()].Minimum
        for row in self.reach.itertuples():
            _, selected = select_queue(self.org, self.leader, self.k, "Minimum campuses", row.Minimum)
            if row.Minimum == expected_minimum:
                require(
                    np.array_equal(selected, self.org["Campus scenario"]),
                    "Campus selection differs from portfolio",
                )
            require(
                self.org.loc[selected, TARGET].sum() == row.Finalists
                and self.org.loc[selected, CODE].nunique() == row.Campuses,
                "Outreach mismatch",
            )


# title features


def clean_title(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def tag_matches(title, dictionary, codes):
    matches = []
    for code in codes:
        _, label, terms = dictionary[code]
        phrases = sorted(set(terms.split()), key=lambda x: (-len(x), x))
        pattern = "|".join(re.escape(x.replace("_", " ")).replace(r"\ ", r"[\s-]+") for x in phrases)
        found = re.findall(r"\b(?:" + pattern + r")\b", title)
        if found:
            matches.append((label, list(dict.fromkeys(found))))
    return matches


def historical_features(df, year):
    prior = df[df.year < year]
    base = float(prior[TARGET].mean()) if len(prior) else 0.5
    inst = prior.groupby(CODE)[TARGET].agg(["size", "sum"])
    scheme = prior.groupby("scheme")[TARGET].agg(["size", "sum"])
    return base, inst, scheme


def center(vectors):
    return normalize(vectors.mean(axis=0, keepdims=True))[0]


class TitleEvaluator:
    def __init__(self, eng):
        self.eng = eng
        df = eng.df
        train = df.year.lt(eng.year).to_numpy()
        self.words = read_csv(WORDS)
        self.words = self.words.rename(columns={self.words.columns[0]: "word"})
        self.inst = df.drop_duplicates(CODE, keep="last").set_index("institution_name")[CODE].to_dict()
        self.prior = historical_features(df, eng.year)
        self.stats = df.groupby("scheme")[TARGET].agg(["size", "sum", "mean"])
        self.lengths = (
            df.loc[df[TARGET].eq(1), "funding_title"].str.split().str.len().quantile([0.25, 0.5, 0.75])
        )
        with np.load(EMB / "project_title_embeddings.npz", allow_pickle=False) as data:
            ids = pd.Index(data["project_ids"].astype(str))
            positions = ids.get_indexer(df.project_id)
            require(
                ids.is_unique and len(ids) == len(df) and (positions >= 0).all(),
                "Title embedding IDs differ",
            )
            self.vectors = normalize(data["vectors"][positions].astype(np.float32))
            encoder = data["model"].item()
        with np.load(EMB / "theme_embeddings.npz", allow_pickle=False) as data:
            require(data["model"].item() == encoder, "Theme encoder differs")
            self.general = normalize(data["vectors"])[data["years"].tolist().index(eng.year)]
            previous = normalize(data["vectors"])[data["years"].tolist().index(eng.year - 1)]
        self.centers = {s: center(self.vectors[df.scheme.eq(s) & train]) for s in eng.schemes}
        from .encoder import Encoder
        from .inference import Inference

        self.encoder = Encoder()
        self.live = Inference(eng, self.vectors, previous)
        self.theme_vectors = np.stack([self.encoder(t) for t in eng.themes["Official theme"]])
        self.titles = df.funding_title.map(clean_title)
        self.lock = Lock()

    def evaluate(self, title, scheme, name):
        with self.lock, threadpool_limits(limits=1):
            return self._evaluate(title, scheme, name)

    def _evaluate(self, title, scheme, name):
        text = clean_title(title)
        require(sum(ch.isalpha() for ch in text) >= 4, "Add words describing the project and its purpose.")
        code = self.inst.get(name, "")
        exact = np.flatnonzero(self.titles.eq(text))
        vector = self.vectors[exact[0]] if len(exact) else self.encoder(title)
        match = None
        if len(exact) and exact[0] >= self.live.start:
            i = int(exact[0] - self.live.start)
            original = self.eng.org.iloc[i]
            if original.scheme == scheme and original.Institution == name:
                match = i
                code = original[CODE]
        report = self.live.evaluate(text, vector, scheme, name, code, match)
        schemes = sorted([(s, float(vector @ v)) for s, v in self.centers.items()], key=lambda v: -v[1])
        theme = self.theme_vectors @ vector
        scores = self.vectors @ vector
        order = np.argsort(-scores, kind="stable")
        neighbors = self.eng.df.iloc[order].copy()
        neighbors["similarity"] = scores[order]
        neighbors = neighbors[~neighbors.index.isin(exact)]
        tags = {}
        for axis in ("Domain", "Method"):
            codes = self.eng.taxonomy.loc[self.eng.taxonomy.Axis.eq(axis), "Code"]
            tags[axis] = tag_matches(text, self.eng.dictionary, codes)
        words = self.words[self.words.word.isin(re.findall(r"\w+", text))]
        return {
            **report,
            "peer_sim": [float(scores[self.live.start + i]) for i in report["peers"]],
            "schemes": schemes,
            "rank": [s for s, _ in schemes].index(scheme) + 1,
            "theme": self.eng.themes.iloc[int(theme.argmax())]["Official theme"],
            "theme_sim": theme.max(),
            "general": vector @ self.general,
            "tags": tags,
            "words": words[words.log_odds.abs() > 0.35],
            "all_neighbors": neighbors.head(8),
            "same_neighbors": neighbors[neighbors.scheme.eq(scheme)].head(5),
            "history": self.prior[1].loc[code] if code in self.prior[1].index else None,
        }
