import re
import unicodedata

import numpy as np
import pandas as pd
from scipy.special import logit

from .networks import standard

TARGET = "pimnas_qualified"
PRIMARY_CODE = "institution_code_source"
TRAIN_YEARS, VALIDATION_YEAR, TEST_YEAR = (2022, 2023, 2024), 2025, 2026
VALIDATION_YEARS = (2024, VALIDATION_YEAR)
YEARS = (*TRAIN_YEARS, VALIDATION_YEAR, TEST_YEAR)
SCHEMES = ("K", "KC", "KI", "PI", "PM", "RE", "RSH", "VGK")
FUNDING_DATES = pd.to_datetime(["2022-05-26", "2023-06-15", "2024-04-19", "2025-07-03", "2026-05-22"])
FINALIST_DATES = pd.to_datetime(["2022-10-14", "2023-11-06", "2024-08-28", "2025-11-01", "2026-10-14"])
dates = pd.DataFrame({"year": YEARS, "funding": FUNDING_DATES, "roster": FINALIST_DATES}).set_index("year")


def title_attributes(t):
    lengths = np.array(list(map(len, t.split())))
    return [
        len(lengths),
        len(t),
        lengths.mean(),
        lengths.max(),
        t.count(":"),
        t.count("-"),
        t.count("("),
        sum(c.isdigit() for c in t),
        len(set(t.split())) / len(lengths),
    ]


STOPWORDS = sorted(
    set(
        """
yang dan di ke dari untuk dengan pada dalam melalui sebagai atau oleh serta terhadap antara bagi
secara agar guna dapat sebuah suatu ini itu para menjadi berbasis menggunakan kajian studi
analisis pemanfaatan upaya pengembangan inovasi peningkatan optimalisasi potensi strategi
implementasi solusi alternatif perancangan pembuatan rancang bangun efektivitas indonesia
the of and for on to with from through based in by as via using study new novel
""".split()
    )
)
TOKEN_RULE = r"(?u)\b[^\W\d_][\w-]{2,}\b"
GENERAL_TERMS = STOPWORDS
PROJECT_TERMS = sorted(
    set(GENERAL_TERMS)
    | set(
        """
penerapan optimasi pengaruh metode model alat sistem program produk aplikasi pkm media
solusi rancangan desain pendekatan berbantuan inovatif kreatif digital modern efisien
pengolahan pengujian evaluasi performa kinerja penggunaan development effect method based
""".split()
    )
)


def clean_topic_title(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"(?<=\w)[\u2010-\u2015](?=\w)", "-", text)
    return " ".join(re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", text))


def year_history(records, year, code_col, prior_strength=5.0):
    funding_date = dates.loc[year, "funding"]
    eligible_years = dates.index[dates.roster.lt(funding_date)]
    prior = records.loc[records.year.isin(eligible_years)]
    current = records.loc[records.year.eq(year), [code_col, "scheme_code"]].copy()
    pooled_rate = float(prior[TARGET].mean()) if len(prior) else 0.5
    by_inst = prior.groupby(code_col)[TARGET].agg(["size", "sum"])
    by_scheme = prior.groupby("scheme_code")[TARGET].agg(["size", "sum"])
    by_group = prior.groupby([code_col, "scheme_code"])[TARGET].agg(["size", "sum"])
    inst_count = current[code_col].map(by_inst["size"]).fillna(0).to_numpy()
    inst_sum = current[code_col].map(by_inst["sum"]).fillna(0).to_numpy()
    scheme_count = current.scheme_code.map(by_scheme["size"]).fillna(0).to_numpy()
    scheme_sum = current.scheme_code.map(by_scheme["sum"]).fillna(0).to_numpy()
    joint = by_group.reindex(pd.MultiIndex.from_frame(current)).fillna(0)
    inst_rate = (inst_sum + prior_strength * pooled_rate) / (inst_count + prior_strength)
    scheme_rate = (scheme_sum + 10 * pooled_rate) / (scheme_count + 10)
    group_rate = (joint["sum"].to_numpy() + 10 * (inst_rate + scheme_rate) / 2) / (
        joint["size"].to_numpy() + 10
    )
    return pd.DataFrame(
        {
            "Past institution volume": np.log1p(inst_count),
            "Institution historical rate": inst_rate,
            "Scheme historical rate": scheme_rate,
            "Past institution–scheme volume": np.log1p(joint["size"].to_numpy()),
            "Institution–scheme historical rate": group_rate,
        },
        index=current.index,
    )


def current_context(records, code_col):
    yearly = records.groupby("year")[TARGET].transform("size").to_numpy()
    campus = records.groupby(["year", code_col])[TARGET].transform("size").to_numpy()
    scheme = records.groupby(["year", "scheme_code"])[TARGET].transform("size").to_numpy()
    joint = records.groupby(["year", code_col, "scheme_code"])[TARGET].transform("size").to_numpy()
    campus_schemes = records.groupby(["year", code_col]).scheme_code.transform("nunique").to_numpy()
    peer = records[[code_col, "scheme_code", "year"]].assign(joint=joint).drop_duplicates()
    peer["rank"] = peer.groupby(["year", "scheme_code"]).joint.rank(pct=True)
    rank = records[[code_col, "scheme_code", "year"]].merge(
        peer, on=[code_col, "scheme_code", "year"], how="left", validate="many_to_one"
    )["rank"]
    return pd.DataFrame(
        {
            "Current institution volume": np.log1p(campus),
            "Institution cohort share": campus / yearly,
            "Scheme cohort share": scheme / yearly,
            "Current institution–scheme volume": np.log1p(joint),
            "Scheme institutions percentile": rank,
            "Institution scheme mix": joint / campus,
            "Institution scheme breadth": campus_schemes,
        }
    )


# campus and scheme
def context_inputs(records, annex_frame, aligned_awards, name, code, scheme, authority):
    df = records.copy()
    df.loc[len(df)] = dict(
        year=TEST_YEAR,
        scheme=scheme,
        scheme_code=scheme[4:],
        institution_name=name,
        institution_code_source=code,
        pimnas_qualified=0,
    )
    YEAR = df.year.to_numpy()
    Y = df[TARGET].to_numpy()
    ix = np.flatnonzero(YEAR == TEST_YEAR)
    INDICES = {TEST_YEAR: ix}
    row = dict(year=TEST_YEAR, scheme_code=scheme[4:], institution_code_source=code, authority=authority)
    awards = pd.concat([aligned_awards, pd.DataFrame([row])], ignore_index=True)
    annex = pd.concat([annex_frame, pd.DataFrame([row])], ignore_index=True)

    def records_at(y, labels):
        ix = INDICES[y]
        past = dates.index[dates.roster.lt(dates.loc[y, "funding"])]
        assert all(t < y for t in past)
        old = df.loc[df.year.isin(past), ["year", PRIMARY_CODE, "scheme"]].copy()
        old["hit"] = labels[old.index]
        now = df.loc[ix, [PRIMARY_CODE, "scheme"]]
        level = {}
        for cols, tag, mass in [
            ([PRIMARY_CODE], "Campus", 8),
            (["scheme"], "Scheme", 15),
            ([PRIMARY_CODE, "scheme"], "Joint", 6),
        ]:
            index = now[cols[0]] if len(cols) == 1 else pd.MultiIndex.from_frame(now[cols])
            size = now.groupby(cols).scheme.transform("size").to_numpy()
            ref = old.groupby(["year", "scheme"]).hit.transform("mean")
            for window in (1, 4):
                prev = old.assign(delta=old.hit - ref).loc[old.year.ge(y - window)]
                by = (
                    prev.groupby(cols)
                    .agg(n=("hit", "size"), p=("hit", "sum"), delta=("delta", "sum"))
                    .reindex(index)
                    .fillna(0)
                )
                n, h = by.n.to_numpy(), by.p.to_numpy()
                mean = prev.hit.mean() if len(prev) else 0.2
                key = f"{tag} {window}"
                level[key + " quality"] = by.delta.to_numpy() / (n + mass)
                level[key + " success"] = logit((h + mass * mean) / (n + mass))
                level[key + " volume"] = np.log1p(n)
                level[key + " growth"] = np.log((size + 2) / (n * len(now) / max(1, len(prev)) + 2))
                level[key + " pressure"] = np.log((h / max(1, prev.year.nunique()) + 2) / (size + 5))
        return pd.DataFrame(level, index=ix)

    def annotated_history(year, code, outcomes=Y, award_values=None):
        ix = INDICES[year]
        current_rows = awards.iloc[ix].copy()
        current_rows["campus"] = df[code].iloc[ix].to_numpy()
        allowed = dates.index[dates.roster.lt(dates.loc[year, "funding"])]
        past_ids = np.flatnonzero(df.year.isin(allowed))
        assert not len(past_ids) or YEAR[past_ids].max() < year
        past = awards.iloc[past_ids].copy()
        past["campus"] = df[code].iloc[past_ids].to_numpy()
        past["qualified"] = outcomes[past_ids]
        if award_values is not None:
            past["award_idr"] = award_values[past_ids]
        past["award_rank"] = past.groupby(["year", "scheme_code"]).award_idr.rank(pct=True)
        national = annex.loc[annex.year.eq(year)]
        out = pd.DataFrame(index=ix)
        out["Authority listed as PTN"] = current_rows.authority.eq("PTN").astype(float)
        out["Institution named as institute"] = (
            df.institution_name.iloc[ix].str.casefold().str.startswith("institut ").astype(float)
        )
        for keys, label in [
            (["authority", "scheme_code"], "Authority and scheme"),
            (["scheme_code"], "Scheme"),
        ]:
            group = national.groupby(keys)
            stats = (
                group.size()
                .rename("projects")
                .to_frame()
                .join(group.institution_code_source.nunique().rename("campuses"))
            )
            joined = current_rows.merge(stats, on=keys, how="left", validate="many_to_one")
            out[label + " share of all funded teams"] = joined.projects.to_numpy() / len(national)
            out[label + " log(1 + funded teams per campus)"] = np.log1p(
                joined.projects.to_numpy() / joined.campuses.to_numpy()
            )
        reference = float(past.qualified.mean()) if len(past) else 0.5
        for keys, label, strength in [
            (["authority", "scheme_code"], "Authority and scheme", 24),
            (["campus"], "Campus", 12),
            (["campus", "scheme_code"], "Campus and scheme", 8),
        ]:
            stats = past.groupby(keys).agg(
                count=("qualified", "size"),
                wins=("qualified", "sum"),
                ranked=("award_rank", "count"),
                total_rank=("award_rank", "sum"),
            )
            joined = current_rows.merge(stats, on=keys, how="left", validate="many_to_one").fillna(
                {"count": 0, "wins": 0, "ranked": 0, "total_rank": 0}
            )
            out[label + " earlier win rate"] = (joined.wins.to_numpy() + strength * reference) / (
                joined["count"].to_numpy() + strength
            )
            out[label + " earlier award percentile"] = (joined.total_rank.to_numpy() + 0.5 * strength) / (
                joined.ranked.to_numpy() + strength
            )
            out[label + " log(1 + earlier award observations)"] = np.log1p(joined.ranked.to_numpy())
        pooled = past.groupby("scheme_code").qualified.agg(["size", "sum"])
        back = current_rows.scheme_code.map(pooled["sum"]).fillna(0).to_numpy()
        n = current_rows.scheme_code.map(pooled["size"]).fillna(0).to_numpy()
        scheme_probability = (back + 20 * reference) / (n + 20)
        corrected = logit(scheme_probability) + 0.5 * logit(out["Campus earlier win rate"].to_numpy())
        out["Historical scheme and campus log odds"] = corrected
        return out

    ctx = records_at(TEST_YEAR, Y)
    annual = current_context(df.iloc[ix], PRIMARY_CODE)
    history = year_history(df, TEST_YEAR, PRIMARY_CODE)
    group = annotated_history(TEST_YEAR, PRIMARY_CODE)
    agency = awards.authority.iloc[ix].eq("PTN").to_numpy(float)
    hist = standard(np.column_stack([annual, ctx.filter(regex="Campus|Joint"), agency]))[-1]
    extra = standard(group)[-1]
    if not code:
        hist[-1] = 0
        extra[:2] = 0
        extra[2:4] = 0
        extra[6:9] = 0
    rate = history.iloc[:, 1].to_numpy()
    return (
        standard(ctx.filter(regex="Scheme"))[-1],
        np.r_[hist, 0.55 * extra],
        standard(logit(rate))[-1],
        rate[-1],
    )
