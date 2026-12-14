"""PKMGraph data loading, organizer simulation, and contestant title evaluation engine."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"
EMB_DIR = ROOT / "data" / "embeddings"
OUT_DIR = ROOT / "PKMGraph_output"
EDA_DIR = ROOT / "eda" / "tables"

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

DOMAIN_CODES = list("ABCDEFGHIJKL")
METHOD_CODES = list("abcdefgh")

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


def clean_title(text: str) -> str:
    """Normalize title text using the same lexical normalization as PKMGraph."""
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    text = re.sub(r"(?<=\w)[\u2010-\u2015](?=\w)", "-", text)
    return " ".join(re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", text))


def _normalize_rows(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    return mat / np.maximum(norms, 1e-8)


def _logit(p: np.ndarray | float) -> np.ndarray | float:
    p_clip = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p_clip / (1.0 - p_clip))


def _expit(z: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))


@dataclass
class PKMEngine:
    """Holds loaded PKMGraph datasets, organizer tables, and live title inference models."""

    df: pd.DataFrame
    inst_hist: pd.DataFrame
    inst_summary: pd.DataFrame
    pred26: pd.DataFrame
    routing26: pd.DataFrame
    theme_align: pd.DataFrame
    topic_mem: pd.DataFrame
    topic_cards: pd.DataFrame
    cohorts: pd.DataFrame
    model_comp: pd.DataFrame
    count_proj: pd.DataFrame
    scheme_plan: pd.DataFrame
    scheme_scen: pd.DataFrame
    ablation: pd.DataFrame
    outreach: pd.DataFrame
    exp_demand: pd.DataFrame
    portfolio_sum: pd.DataFrame
    themes_2026: pd.DataFrame
    word_logodds: pd.DataFrame
    dictionary: dict[str, list[str]]
    expertise_patterns: dict[str, str]
    embeddings: np.ndarray
    theme_2026_vec: np.ndarray
    schemes: list[str]
    vectorizer: TfidfVectorizer
    clf_title: LogisticRegression
    clf_full: LogisticRegression
    scaler: StandardScaler
    ridge_emb: Ridge
    scheme_centroids: dict[str, np.ndarray]
    topic_centroids: dict[int, np.ndarray]
    priority_theme_vecs: np.ndarray
    ref26_title_probs: np.ndarray
    ref26_full_probs: np.ndarray
    ref26_hgt_probs: np.ndarray
    train_prior: float
    scheme_2026_rates: dict[str, float]
    scheme_all_stats: pd.DataFrame
    inst_latest: dict[str, dict[str, Any]]
    organizer_2026_df: pd.DataFrame

    def evaluate_title(
        self,
        title: str,
        scheme: str,
        institution_name: str,
    ) -> dict[str, Any]:
        """Score a contestant's PKM title and produce structural, semantic, and contextual diagnostics."""
        raw_title = " ".join(str(title).strip().split())
        norm_title = clean_title(raw_title)
        words = raw_title.split()
        word_count = len(words)
        char_count = len(raw_title)

        # 1. Title-only lexical score & semantic projection
        x_txt = self.vectorizer.transform([norm_title])
        p_title_raw = float(self.clf_title.predict_proba(x_txt)[0, 1])
        p_title_adj = float(_expit(_logit(p_title_raw) + _logit(0.364635) - _logit(self.train_prior)))
        title_pct = float(np.mean(self.ref26_title_probs <= p_title_raw) * 100.0)

        emb_est = self.ridge_emb.predict(x_txt)
        emb_est = _normalize_rows(emb_est.astype(np.float32))[0]

        # 2. 2026 Official PIMNAS Theme similarity & top priority theme match
        theme_cos_2026 = float(emb_est @ self.theme_2026_vec)
        priority_sims = self.priority_theme_vecs @ emb_est
        best_theme_idx = int(np.argmax(priority_sims))
        best_priority_theme = self.themes_2026.iloc[best_theme_idx]["Official theme"]
        best_priority_sim = float(priority_sims[best_theme_idx])

        # 3. Institution context lookup
        inst_info = self.inst_latest.get(
            institution_name,
            {
                "institution_code": -1,
                "n_proyek": 0,
                "n_finalis": 0,
                "rate": np.nan,
                "rate_smooth": 0.1617,
                "inst_log_n_prior": 0.0,
                "is_cold_start": True,
            },
        )

        scheme_hist_rate = self.scheme_2026_rates.get(scheme, 0.1617)
        sch_vec = np.array([[1.0 if s == scheme else 0.0 for s in self.schemes]], dtype=float)
        num_vec = self.scaler.transform(
            np.array([[
                float(word_count),
                float(inst_info["rate_smooth"]),
                float(inst_info["inst_log_n_prior"]),
                float(scheme_hist_rate),
                float(theme_cos_2026),
            ]], dtype=float)
        )
        x_full = hstack([x_txt * 0.35, csr_matrix(sch_vec), csr_matrix(num_vec)])
        p_full_raw = float(self.clf_full.predict_proba(x_full)[0, 1])

        context_pct = float(np.mean(self.ref26_full_probs <= p_full_raw) * 100.0)
        sorted_hgt = np.sort(self.ref26_hgt_probs)
        idx_q = min(int(round(context_pct / 100.0 * (len(sorted_hgt) - 1))), len(sorted_hgt) - 1)
        p_hgt_calibrated = float(sorted_hgt[max(0, idx_q)])

        # 4. Scheme Fit Check (semantic cosine to 8 scheme centroids)
        scheme_sims = {s: float(emb_est @ vec) for s, vec in self.scheme_centroids.items()}
        ranked_schemes = sorted(scheme_sims.items(), key=lambda kv: kv[1], reverse=True)
        chosen_scheme_rank = [s for s, _ in ranked_schemes].index(scheme) + 1
        top_scheme, top_scheme_sim = ranked_schemes[0]

        # 5. Topic Cluster assignment (4 mixed clusters)
        topic_sims = {t: float(emb_est @ vec) for t, vec in self.topic_centroids.items()}
        ranked_topics = sorted(topic_sims.items(), key=lambda kv: kv[1], reverse=True)
        top_topic_id = ranked_topics[0][0]
        topic_margin = ranked_topics[0][1] - ranked_topics[1][1]
        topic_row = self.topic_cards.loc[self.topic_cards["Group"] == top_topic_id].iloc[0]

        # 6. Domain & Method Tagging (dictionary keywords + regex patterns)
        lowered = raw_title.lower()
        detected_domains = []
        detected_methods = []
        for code in DOMAIN_CODES:
            _, label, kw_str = self.dictionary[code]
            kws = [k.replace("_", " ") for k in kw_str.split()]
            hits = [k for k in kws if re.search(rf"\b{re.escape(k)}\b", lowered)]
            if hits:
                detected_domains.append((label, hits[:4]))

        for code in METHOD_CODES:
            _, label, kw_str = self.dictionary[code]
            kws = [k.replace("_", " ") for k in kw_str.split()]
            hits = [k for k in kws if re.search(rf"\b{re.escape(k)}\b", lowered)]
            if hits:
                detected_methods.append((label, hits[:4]))

        expertise_hits = {}
        for area, pattern in self.expertise_patterns.items():
            found = re.findall(rf"\b(?:{pattern})\b", lowered)
            if found:
                expertise_hits[area] = list(dict.fromkeys(found))

        # 7. Historical Log-Odds Word Signals
        tokens = set(norm_title.split())
        matched_words = self.word_logodds[self.word_logodds["word"].isin(tokens)].sort_values(
            "log_odds", ascending=False
        )
        pos_words = matched_words[matched_words["log_odds"] > 0.35].head(6)
        neg_words = matched_words[matched_words["log_odds"] < -0.35].tail(6).sort_values("log_odds")

        # 8. Semantic Nearest Neighbors from 12,178 historical projects
        sims_all = self.embeddings @ emb_est
        top_idx = np.argsort(sims_all)[::-1][:8]
        neighbors = self.df.iloc[top_idx][
            ["project_id", "year", "scheme", "institution_name", "funding_title", "pimnas_qualified"]
        ].copy()
        neighbors["similarity"] = sims_all[top_idx]
        neighbor_finalist_rate = float(neighbors["pimnas_qualified"].mean())

        scheme_mask = (self.df["scheme"] == scheme).to_numpy()
        sims_sch = np.where(scheme_mask, sims_all, -1.0)
        top_sch_idx = np.argsort(sims_sch)[::-1][:5]
        scheme_neighbors = self.df.iloc[top_sch_idx][
            ["project_id", "year", "scheme", "institution_name", "funding_title", "pimnas_qualified"]
        ].copy()
        scheme_neighbors["similarity"] = sims_sch[top_sch_idx]

        # 9. Actionable recommendations in English
        tips = _build_recommendations(
            word_count=word_count,
            char_count=char_count,
            scheme=scheme,
            chosen_scheme_rank=chosen_scheme_rank,
            top_scheme=top_scheme,
            detected_domains=detected_domains,
            detected_methods=detected_methods,
            expertise_hits=expertise_hits,
            inst_info=inst_info,
            pos_words=pos_words,
            neg_words=neg_words,
            neighbor_finalist_rate=neighbor_finalist_rate,
        )

        return {
            "raw_title": raw_title,
            "norm_title": norm_title,
            "word_count": word_count,
            "char_count": char_count,
            "title_prob_raw": p_title_raw,
            "title_prob_adj": p_title_adj,
            "title_percentile": title_pct,
            "context_prob_raw": p_full_raw,
            "context_prob_2026": p_hgt_calibrated,
            "context_percentile": context_pct,
            "theme_cos_2026": theme_cos_2026,
            "best_priority_theme": best_priority_theme,
            "best_priority_sim": best_priority_sim,
            "ranked_schemes": ranked_schemes,
            "chosen_scheme_rank": chosen_scheme_rank,
            "top_scheme": top_scheme,
            "top_scheme_sim": top_scheme_sim,
            "topic_id": int(top_topic_id),
            "topic_keywords": topic_row["Selected keywords"],
            "topic_margin": float(topic_margin),
            "detected_domains": detected_domains,
            "detected_methods": detected_methods,
            "expertise_hits": expertise_hits,
            "pos_words": pos_words,
            "neg_words": neg_words,
            "neighbors": neighbors,
            "scheme_neighbors": scheme_neighbors,
            "neighbor_finalist_rate": neighbor_finalist_rate,
            "inst_info": inst_info,
            "scheme_hist_rate": scheme_hist_rate,
            "tips": tips,
        }


def _build_recommendations(
    *,
    word_count: int,
    char_count: int,
    scheme: str,
    chosen_scheme_rank: int,
    top_scheme: str,
    detected_domains: list[tuple[str, list[str]]],
    detected_methods: list[tuple[str, list[str]]],
    expertise_hits: dict[str, list[str]],
    inst_info: dict[str, Any],
    pos_words: pd.DataFrame,
    neg_words: pd.DataFrame,
    neighbor_finalist_rate: float,
) -> list[tuple[str, str]]:
    """Generate transparent, data-grounded title diagnostics and suggestions in English."""
    tips: list[tuple[str, str]] = []

    if word_count < 10:
        tips.append((
            "warning",
            f"Title is too short ({word_count} words). Historically, PIMNAS finalists have a median of 18 words (interquartile range 15–19 words). Specify the target problem/object, core method, and expected outcome.",
        ))
    elif word_count > 22:
        tips.append((
            "info",
            f"Title is fairly long ({word_count} words, {char_count} characters). Finalists typically fall within 15–19 words (observed max 22 words). Consider tightening filler words for clarity.",
        ))
    elif 14 <= word_count <= 20:
        tips.append((
            "success",
            f"Optimal title length ({word_count} words, {char_count} characters), matching the typical PIMNAS finalist range (15–19 words).",
        ))
    else:
        tips.append((
            "info",
            f"Title length ({word_count} words) is acceptable, though slightly outside the peak finalist window of 15–19 words.",
        ))

    if chosen_scheme_rank <= 2:
        tips.append((
            "success",
            f"Selected scheme ({scheme}) aligns closely with the title's semantic profile (ranked #{chosen_scheme_rank} out of 8 schemes).",
        ))
    else:
        tips.append((
            "warning",
            f"Semantically, this title reads closer to {top_scheme} than {scheme} (ranked #{chosen_scheme_rank} of 8). Ensure the deliverable and method phrasing clearly reflect {scheme} guidelines.",
        ))

    if not detected_methods:
        tips.append((
            "warning",
            "No explicit technical or implementation method keyword was detected (e.g., sintesis, machine learning, IoT, formulasi, pendampingan, prototipe). Organizers rely on method cues to assign specialist reviewers.",
        ))
    else:
        method_names = ", ".join(m[0] for m in detected_methods)
        tips.append((
            "success",
            f"Clear methodology detected ({method_names}), supporting both reviewer routing and technical specificity.",
        ))

    if not detected_domains and not expertise_hits:
        tips.append((
            "warning",
            "Problem domain is ambiguous (falls under Open Domain Review). Specify the target sector or partner context (e.g., healthcare, food, environment, SMEs, education, or energy).",
        ))

    if len(neg_words) > 0:
        words_str = ", ".join(neg_words["word"].tolist())
        tips.append((
            "info",
            f"Contains terms historically more frequent in non-finalist or crowded topics ({words_str}). Note: word associations are descriptive and confounded by scheme; emphasize clear novelty.",
        ))

    if len(pos_words) > 0:
        words_str = ", ".join(pos_words["word"].tolist())
        tips.append((
            "success",
            f"Includes terms with positive historical finalist log-odds ({words_str}).",
        ))

    if neighbor_finalist_rate >= 0.35:
        tips.append((
            "success",
            f"Among the 8 closest historical funded titles, {neighbor_finalist_rate:.0%} qualified for PIMNAS — indicating a strong, competitive topic cluster.",
        ))
    elif neighbor_finalist_rate <= 0.125:
        tips.append((
            "info",
            f"Only {neighbor_finalist_rate:.0%} of the 8 nearest historical titles reached PIMNAS. Differentiate your scientific mechanism, partner impact, or prototype novelty.",
        ))

    if inst_info.get("is_cold_start"):
        tips.append((
            "info",
            "Cold-start institution (no prior funded/finalist record in 2022–2026). PKMGraph shows cold-start campuses are harder to rank via history alone, making title precision and execution critical.",
        ))

    return tips


def build_engine() -> PKMEngine:
    """Load all PKMGraph assets and fit the lightweight live title inference engine."""
    df = pd.read_csv(DATA_DIR / "project_table.csv")
    inst_hist = pd.read_csv(DATA_DIR / "institution_history.csv")
    inst_summary = pd.read_csv(EDA_DIR / "03_institusi.csv")
    pred26 = pd.read_csv(OUT_DIR / "predictions.csv")
    routing26 = pd.read_csv(OUT_DIR / "expertise_routing.csv")
    theme_align = pd.read_csv(OUT_DIR / "annual_theme_alignment.csv")
    topic_mem = pd.read_csv(OUT_DIR / "topic_memberships.csv")
    topic_cards = pd.read_csv(OUT_DIR / "topic_cards.csv")
    cohorts = pd.read_csv(OUT_DIR / "02_cohorts.csv")
    model_comp = pd.read_csv(OUT_DIR / "common_model_comparison.csv")
    count_proj = pd.read_csv(OUT_DIR / "count_projections.csv")
    scheme_plan = pd.read_csv(OUT_DIR / "scheme_planning.csv")
    scheme_scen = pd.read_csv(OUT_DIR / "scheme_scenario.csv")
    ablation = pd.read_csv(OUT_DIR / "ablation_summary.csv")
    outreach = pd.read_csv(OUT_DIR / "outreach_leader.csv")
    exp_demand = pd.read_csv(OUT_DIR / "expertise_demand.csv")
    portfolio_sum = pd.read_csv(OUT_DIR / "portfolio_summary.csv")
    theme_sources = pd.read_csv(OUT_DIR / "annual_theme_sources.csv")
    themes_2026 = theme_sources[theme_sources["Year"] == 2026].reset_index(drop=True)

    word_logodds = pd.read_csv(EDA_DIR / "04_kata_pembeda_logodds.csv")
    word_logodds = word_logodds.rename(columns={word_logodds.columns[0]: "word"})

    dictionary = json.loads((OUT_DIR / "dictionary.json").read_text(encoding="utf-8"))
    expertise_patterns = json.loads((OUT_DIR / "expertise_patterns.json").read_text(encoding="utf-8"))

    emb_archive = np.load(EMB_DIR / "project_title_embeddings.npz", allow_pickle=False)
    embeddings = _normalize_rows(emb_archive["vectors"].astype(np.float32))
    theme_archive = np.load(EMB_DIR / "theme_embeddings.npz", allow_pickle=False)
    theme_years = theme_archive["years"].tolist()
    theme_2026_vec = _normalize_rows(theme_archive["vectors"].astype(np.float32))[theme_years.index(2026)]

    df_merged = df.merge(
        inst_hist[["year", "institution_code", "n_prior", "pos_prior", "rate_smooth", "n_current", "inst_log_n_prior"]],
        on=["year", "institution_code"],
        how="left",
    )

    schemes = sorted(df["scheme"].unique().tolist())
    scheme_rates: dict[tuple[int, str], float] = {}
    for y in sorted(df["year"].unique()):
        prior = df[df["year"] < y]
        g_rate = float(prior["pimnas_qualified"].mean()) if len(prior) else 0.5
        sr = prior.groupby("scheme")["pimnas_qualified"].agg(["size", "sum"])
        for sch in schemes:
            cnt = float(sr.loc[sch, "size"]) if sch in sr.index else 0.0
            sm = float(sr.loc[sch, "sum"]) if sch in sr.index else 0.0
            scheme_rates[(int(y), sch)] = (sm + 10.0 * g_rate) / (cnt + 10.0)
    df_merged["scheme_hist_rate"] = [
        scheme_rates[(int(y), s)] for y, s in zip(df_merged["year"], df_merged["scheme"])
    ]
    scheme_2026_rates = {s: scheme_rates[(2026, s)] for s in schemes}

    scheme_all_stats = (
        df.groupby("scheme")["pimnas_qualified"]
        .agg(n_proyek="size", n_finalis="sum", rate="mean")
        .reset_index()
        .sort_values("rate", ascending=False)
    )

    train_mask = (df_merged["year"] < 2026).to_numpy()
    test_mask = (df_merged["year"] == 2026).to_numpy()
    y_train = df_merged.loc[train_mask, "pimnas_qualified"].to_numpy()
    train_prior = float(y_train.mean())

    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=3,
        max_df=0.40,
        max_features=8000,
        sublinear_tf=True,
    )
    x_txt_tr = vectorizer.fit_transform(df_merged.loc[train_mask, "title_norm"].fillna(""))
    x_txt_te = vectorizer.transform(df_merged.loc[test_mask, "title_norm"].fillna(""))

    clf_title = LogisticRegression(C=0.5, max_iter=500)
    clf_title.fit(x_txt_tr, y_train)

    sch_tr = pd.get_dummies(df_merged.loc[train_mask, "scheme"]).reindex(columns=schemes, fill_value=0).to_numpy(dtype=float)
    sch_te = pd.get_dummies(df_merged.loc[test_mask, "scheme"]).reindex(columns=schemes, fill_value=0).to_numpy(dtype=float)

    num_cols = ["title_words", "rate_smooth", "inst_log_n_prior", "scheme_hist_rate", "theme_cos_sim"]
    scaler = StandardScaler()
    num_tr = scaler.fit_transform(df_merged.loc[train_mask, num_cols].fillna(0).to_numpy(dtype=float))
    num_te = scaler.transform(df_merged.loc[test_mask, num_cols].fillna(0).to_numpy(dtype=float))

    x_full_tr = hstack([x_txt_tr * 0.35, csr_matrix(sch_tr), csr_matrix(num_tr)])
    x_full_te = hstack([x_txt_te * 0.35, csr_matrix(sch_te), csr_matrix(num_te)])

    clf_full = LogisticRegression(C=0.5, max_iter=1000)
    clf_full.fit(x_full_tr, y_train)

    ridge_emb = Ridge(alpha=5.0)
    ridge_emb.fit(x_txt_tr, embeddings[train_mask])

    ref26_title_probs = clf_title.predict_proba(x_txt_te)[:, 1]
    ref26_full_probs = clf_full.predict_proba(x_full_te)[:, 1]
    ref26_hgt_probs = pred26["HGT probability"].to_numpy()

    scheme_centroids: dict[str, np.ndarray] = {}
    for sch in schemes:
        idx = (df["scheme"] == sch).to_numpy()
        mean_v = embeddings[idx].mean(axis=0, keepdims=True)
        scheme_centroids[sch] = _normalize_rows(mean_v)[0]

    df_topics = df[["project_id"]].merge(topic_mem, on="project_id", how="left")
    topic_centroids: dict[int, np.ndarray] = {}
    for tid in sorted(topic_cards["Group"].unique()):
        idx = (df_topics["Topic"] == tid).to_numpy()
        mean_v = embeddings[idx].mean(axis=0, keepdims=True)
        topic_centroids[int(tid)] = _normalize_rows(mean_v)[0]

    theme_texts = themes_2026["Official theme"].map(clean_title).tolist()
    x_themes = vectorizer.transform(theme_texts)
    priority_theme_vecs = _normalize_rows(ridge_emb.predict(x_themes).astype(np.float32))

    pooled_all = float(df["pimnas_qualified"].mean())
    inst_agg = (
        df.groupby(["institution_code", "institution_name"])["pimnas_qualified"]
        .agg(n_proyek="size", n_finalis="sum", rate="mean")
        .reset_index()
    )
    inst_latest: dict[str, dict[str, Any]] = {}
    for _, row in inst_summary.iterrows():
        n_p = float(row["n_proyek"])
        n_f = float(row["n_finalis"])
        rate_sm = (n_f + 5.0 * pooled_all) / (n_p + 5.0)
        inst_latest[str(row["institution_name"])] = {
            "institution_code": int(row["institution_code"]),
            "n_proyek": int(n_p),
            "n_finalis": int(n_f),
            "rate": float(row["rate"]),
            "rate_smooth": float(rate_sm),
            "inst_log_n_prior": float(np.log1p(n_p)),
            "is_cold_start": n_p == 0,
        }
    for _, row in inst_agg.iterrows():
        name = str(row["institution_name"])
        if name not in inst_latest:
            n_p = float(row["n_proyek"])
            n_f = float(row["n_finalis"])
            inst_latest[name] = {
                "institution_code": int(row["institution_code"]),
                "n_proyek": int(n_p),
                "n_finalis": int(n_f),
                "rate": float(row["rate"]),
                "rate_smooth": float((n_f + 5.0 * pooled_all) / (n_p + 5.0)),
                "inst_log_n_prior": float(np.log1p(n_p)),
                "is_cold_start": False,
            }

    df26 = df[df["year"] == 2026][
        ["project_id", "institution_code", "institution_name", "scheme", "funding_title", "title_words", "theme_cos_sim", "pimnas_qualified"]
    ].copy()
    org26 = (
        df26.merge(pred26.drop(columns=["scheme", "pimnas_qualified"]), on="project_id", how="left")
        .merge(routing26[["project_id", "Domains", "Methods", "Review", "Suggested expertise"]], on="project_id", how="left")
        .merge(theme_align[theme_align["year"] == 2026][["project_id", "theme_id", "theme", "semantic_cosine"]], on="project_id", how="left")
        .merge(topic_mem[["project_id", "Topic", "Ambiguous"]], on="project_id", how="left")
    )

    return PKMEngine(
        df=df,
        inst_hist=inst_hist,
        inst_summary=inst_summary,
        pred26=pred26,
        routing26=routing26,
        theme_align=theme_align,
        topic_mem=topic_mem,
        topic_cards=topic_cards,
        cohorts=cohorts,
        model_comp=model_comp,
        count_proj=count_proj,
        scheme_plan=scheme_plan,
        scheme_scen=scheme_scen,
        ablation=ablation,
        outreach=outreach,
        exp_demand=exp_demand,
        portfolio_sum=portfolio_sum,
        themes_2026=themes_2026,
        word_logodds=word_logodds,
        dictionary=dictionary,
        expertise_patterns=expertise_patterns,
        embeddings=embeddings,
        theme_2026_vec=theme_2026_vec,
        schemes=schemes,
        vectorizer=vectorizer,
        clf_title=clf_title,
        clf_full=clf_full,
        scaler=scaler,
        ridge_emb=ridge_emb,
        scheme_centroids=scheme_centroids,
        topic_centroids=topic_centroids,
        priority_theme_vecs=priority_theme_vecs,
        ref26_title_probs=ref26_title_probs,
        ref26_full_probs=ref26_full_probs,
        ref26_hgt_probs=ref26_hgt_probs,
        train_prior=train_prior,
        scheme_2026_rates=scheme_2026_rates,
        scheme_all_stats=scheme_all_stats,
        inst_latest=inst_latest,
        organizer_2026_df=org26,
    )
