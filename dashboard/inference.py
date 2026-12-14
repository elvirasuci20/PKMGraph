import hashlib
import json
import re

import numpy as np
from scipy.special import expit, softmax
from sklearn.feature_extraction.text import TfidfVectorizer

from .context import (
    PROJECT_TERMS,
    SCHEMES,
    TOKEN_RULE,
    clean_topic_title,
    context_inputs,
    title_attributes,
)
from .networks import LIVE, Graph, load, predict, scale, standard, weights
from .pkm_engine import CODE, OUT, TARGET, read_csv, require, tag_matches


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def vectorizer(name):
    v = load(name)
    kw = dict(analyzer="char_wb", ngram_range=(3, 5)) if name.endswith("1") else dict(ngram_range=(1, 2))
    if name == "lex0":
        kw["token_pattern"] = TOKEN_RULE
    t = TfidfVectorizer(
        vocabulary={str(k): i for i, k in enumerate(v["words"])}, dtype=np.float32, sublinear_tf=True, **kw
    )
    t.idf_ = v["idf"]
    return t


def zrow(x, base):
    return standard(np.vstack([base, x]))[-1]


def nearest(sim, n):
    return np.argsort(-sim, kind="stable")[:n]


# score calibration
def calibrate(scores, config, schemes, last):
    n = len(schemes)
    recent = last.groupby("scheme")[TARGET].sum().reindex(["PKM-" + k for k in SCHEMES]).to_numpy()
    counts = np.bincount(schemes, minlength=8)
    previous = recent.sum() / n
    by_scheme = np.clip((recent + 8 * np.clip(previous, 0.02, 0.98)) / (counts + 8), 0.01, 0.97)
    rates = {
        "Scheme projection": by_scheme[schemes].mean(),
        "Last count": previous,
        "Last rate": last[TARGET].mean(),
    }
    output = {}
    for key, v in scores.items():
        rule = config["calibration"][key]
        target = np.clip(rates[rule["rule"]], 0.01, 0.99)
        raw = scale(v) * rule["slope"]
        lo, hi = -30.0, 30.0
        for _ in range(35):
            mid = (lo + hi) / 2
            if expit(raw + mid).mean() < target:
                lo = mid
            else:
                hi = mid
        output[key] = expit(raw + mid)
    return output


# frozen reference
class Inference:
    def __init__(self, eng, vectors, previous_theme):
        self.eng = eng
        self.cfg = json.loads((OUT / "model_selection.json").read_text(encoding="utf-8"))
        for filename, digest in json.loads((LIVE / "manifest.json").read_text(encoding="utf-8")).items():
            require(
                hashlib.sha256((LIVE / filename).read_bytes()).hexdigest() == digest,
                "Incomplete model export. Restore dashboard/live.",
            )
        self.f = f = load("features")
        df = eng.df
        require(
            eng.year == 2026
            and np.array_equal(f["ids"], df.project_id)
            and self.cfg["archive_share"] == 1
            and set(self.cfg["calibration"]) == set(eng.models),
            "Model export does not match this cohort.",
        )
        self.start = len(df) - len(eng.org)
        self.vectors = vectors
        self.previous_theme = previous_theme
        self.mem = load("memory")
        self.probe = load("margins")
        self.topics = load("topics")
        self.svd = load("svd")["projection"]
        self.voc = {name: vectorizer(name) for name in ("lex0", "lex1", "svc0", "svc1")}
        self.models = weights()
        self.last = df.loc[df.year.eq(eng.year - 1)]
        self.rows = df[["year", "scheme", "institution_name", CODE, TARGET]].copy()
        self.rows.loc[self.rows.year.eq(eng.year), TARGET] = 0
        self.rows["scheme_code"] = df.scheme.str[4:]
        self.annex = read_csv(OUT / "funding_annex_records.csv")
        keys = ["year", "funding_page", "funding_row", CODE, "scheme_code"]
        self.awards = df.assign(scheme_code=self.rows.scheme_code)[keys].merge(
            self.annex, on=keys, how="left", validate="one_to_one"
        )
        self.canonical = df.institution_code.to_numpy()
        self.codes = df[CODE].to_numpy()
        self.centered = np.vstack(
            [unit(vectors[ix] - vectors[ix].mean(0)) for ix in df.groupby("year").indices.values()]
        )
        self.current = vectors[self.start :]
        self.local = np.zeros(self.start, int)
        self.local[f["local"][:, 0]] = f["local"][:, 1]
        self.yearcode = df.year.to_numpy()
        self.dictionary = eng.dictionary
        self.tags = list(self.dictionary)

    def graph(self, q=None):
        f = self.f
        x, scheme, hist, campus, topics, peers, sem, rate = (
            f["project"],
            f["scheme"][self.start :],
            f["history"],
            self.codes[self.start :],
            f["topic"],
            f["edges"],
            f["semantic"],
            f["rate"],
        )
        if q is not None:
            x = np.vstack([x, q["x"]]).astype("f")
            scheme = np.append(scheme, q["scheme"])
            hist = np.vstack([hist, q["hist"]]).astype("f")
            campus = np.append(campus, q["code"])
            topics = np.append(topics, q["topic"])
            peers = np.vstack([peers, q["peers"]])
            sem = np.vstack([sem, q["sem"]]).astype("f")
            rate = np.append(rate, q["rate"])
        graph = Graph(x, scheme, hist, campus, topics, f["themes"], peers, self.cfg["edge_types"])
        scores = predict(graph, sem, int(f["width"]), rate, self.models, self.cfg, q is None)
        return scores, calibrate(scores, self.cfg, scheme, self.last)

    def text_features(self, text, vec):
        clean = " ".join(w for w in clean_topic_title(text).split() if w not in PROJECT_TERMS)
        query = re.sub(r"\bpkm[\s-]*(?:rsh|vgk|re|pi|pm|ki|kc|k)\b", " ", text)

        def pair(key, t, ratio):
            a, b = (self.voc[key + l].transform([t]).toarray()[0] for l in "01")
            return np.r_[a, ratio * b]

        lexical = unit(pair("lex", clean, 0.6) @ self.svd.T)
        joint = unit(np.r_[unit(pair("svc", query, 0.65)), vec])
        margins = self.probe["coef"] @ joint + self.probe["bias"]
        p = self.topics
        mixed = unit(np.r_[unit(p["projection"] @ (vec - p["mean"])), 0.55 * lexical])
        sims = p["centers"] @ mixed
        best = nearest(sims, 2)
        topic = np.zeros(len(sims), "f")
        topic[best] = softmax(sims[best] / 0.12)
        seeds = self.f["seeds"]
        votes = [
            seeds[nearest(space[: self.start] @ v, 15)].sum(0)
            for space, v in ((self.vectors, vec), (self.f["lex"], lexical))
        ]
        tags = np.array([bool(tag_matches(text, self.dictionary, [k])) for k in self.tags]) | (
            np.minimum(*votes) >= 10
        )
        return lexical, margins, topic, sims[best[0]] - sims[best[1]], tags

    def memory(self, vec, i, code, canonical, margins, old):
        mem = self.mem
        q = unit(vec - self.current.mean(0))
        sim = mem["centers"][i] @ q
        group = i * 4 + sim.argmax()
        members = np.flatnonzero(self.local == group)
        peer = old[(self.codes[old] != code) & (self.canonical[old] != canonical)]
        scores = self.centered[peer] @ q
        top = nearest(scores, 3)
        count = (self.mem["centers"][i] @ self.centered[self.start :].T).argmax(0)
        count = ((count == group % 4) & (self.f["scheme"][self.start :] == i)).sum()
        own = members[self.codes[members] == code]
        residual = mem["residual"]
        signals = [
            sim.max(),
            np.diff(np.sort(sim)[-2:])[0],
            scores[top].mean(),
            margins[i] - np.delete(margins, i).max(),
            np.log1p(count + 1),
            np.log1p(len(members)),
        ]
        project = [
            residual[peer[top]].mean(),
            mem["nodes"][group, 1],
            np.log1p(len(own)),
            residual[own].sum() / (len(own) + 8),
        ]
        return zrow(np.r_[signals, project, mem["nodes"][group]], mem["raw"])

    def inputs(self, text, vec, scheme, name, code):
        f = self.f
        i = SCHEMES.index(scheme[4:])
        ids = np.flatnonzero(self.codes == code)
        authority = f["authority"][ids[-1]] if len(ids) else "UNKNOWN"
        canonical = self.canonical[ids[-1]] if len(ids) else ""
        sch, hist, prior, rate = context_inputs(
            self.rows, self.annex, self.awards, name, code, scheme, authority
        )
        lex, margins, topic, gap, tags = self.text_features(text, vec)
        old = np.flatnonzero(f["scheme"][: self.start] == i)
        memory = self.memory(vec, i, code, canonical, margins, old)
        style = zrow(title_attributes(text), f["style"])
        onehot = np.eye(8, dtype="f")[i]
        x = np.r_[
            2 * onehot, 0.4 * sch, 0.65 * style, topic, 5 * lex, 0.6 * hist, prior, 0.6 * tags, 0.5 * memory
        ].astype("f")
        sim = self.current @ vec
        near = nearest(sim, 12)
        historic = self.vectors[old] @ vec
        top = nearest(historic, 25)
        w = np.exp(4 * (historic[top] - 1))
        hit = self.rows[TARGET].to_numpy()[old]
        residual = w @ (hit[top] - hit.mean()) / (w.sum() + 4)
        guide = f["guide"] @ np.r_[vec, np.float32(1)]
        signals = [
            guide[i],
            guide[i] - np.delete(guide, i).max(),
            self.previous_theme @ vec,
            historic.max(),
            residual,
            sim[near[0]],
            sim[near].mean(),
            (f["scheme"][self.start :][near] == i).mean(),
        ]
        sem = np.r_[onehot, sch, style, zrow(signals, f["signals"]), topic, hist, prior].astype("f")
        require(np.isfinite(x).all() and np.isfinite(sem).all(), "Cannot estimate features for this input.")
        return dict(
            x=x,
            sem=sem,
            scheme=i,
            rate=rate,
            hist=hist,
            code=code,
            topic=int(topic.argmax()),
            gap=gap,
            peers=near[:10],
        )

    def evaluate(self, text, vec, scheme, name, code, match):
        if match is not None:
            peers = self.f["edges"][match]
            row = self.eng.members.iloc[self.start + match]
            topic, gap = int(row.Topic), float(row.Margin)
            target = match
            ties = self.eng.org["_tie"].to_numpy()
            scores = {k: self.eng.org[k + " score"].to_numpy() for k in self.eng.models}
            prob = {k: self.eng.org[k + " probability"].to_numpy() for k in self.eng.models}
        else:
            q = self.inputs(text, vec, scheme, name, code)
            peers, topic, gap = q["peers"], q["topic"] + 1, q["gap"]
            scores, prob = self.graph(q)
            target = len(self.current)
            ties = np.append(
                self.eng.org["_tie"].to_numpy(), hashlib.sha256((text + scheme + code).encode()).hexdigest()
            )
        results = []
        for key in self.eng.models:
            v = scores[key]
            order = np.lexsort((ties, -v))
            rank = int(np.where(order == target)[0][0]) + 1
            results.append(
                dict(
                    score=float(v[target]),
                    prob=float(prob[key][target]),
                    rank=rank,
                    percentile=(len(v) - rank) / (len(v) - 1),
                    ties=int((v == v[target]).sum()),
                )
            )
        return dict(
            methods=results, archive=match, cohort=len(ties), peers=peers.tolist(), topic=topic, margin=gap
        )
