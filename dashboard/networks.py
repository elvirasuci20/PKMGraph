from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.special import expit, ndtr

LIVE = Path(__file__).parent / "live"
NEURAL = ("Context MLP", "GCN", "GraphSAGE", "GCN–GraphSAGE", "R-GCN", "HGT")


def load(name):
    with np.load(LIVE / (name + ".npz"), allow_pickle=False) as f:
        return dict(f)


def standard(x):
    x = np.asarray(x, float)
    return np.clip((x - x.mean(0)) / np.maximum(x.std(0), 1e-6), -4, 4).astype("f")


def scale(x):
    x = np.asarray(x, float)
    return (x - x.mean()) / max(x.std(), 1e-8)


# graph construction
def matrix(src, dst, val, shape):
    return csr_matrix((np.asarray(val, "f"), (dst, src)), shape=shape)


class Graph:
    def __init__(self, project, scheme, history, codes, topics, centers, peers, relations):
        campus = pd.factorize(codes)[0]
        x = {
            "project": project,
            "scheme": np.arange(8),
            "institution": pd.DataFrame(history).groupby(campus).mean().to_numpy("f"),
            "topic": centers,
        }
        self.x = x
        targets = dict(institution=campus, scheme=scheme, topic=topics)
        self.edges = []
        ids = np.arange(len(project))
        offsets = dict(zip(x, np.cumsum([0] + [len(v) for v in x.values()])))
        merged = []
        for a, r, b in relations:
            if a == b:
                src, dst = peers.ravel(), ids.repeat(peers.shape[1])
            elif a == "project":
                src, dst = ids, targets[b]
            else:
                src, dst = targets[a], ids
            counts = np.bincount(dst, minlength=len(x[b]))
            adj = matrix(src, dst, 1 / counts[dst], (len(x[b]), len(x[a])))
            self.edges.append((a, r, b, src, dst, adj))
            merged.append([src + offsets[a], dst + offsets[b]])
        src, dst = np.hstack(merged)
        n = sum(map(len, x.values()))
        counts = np.bincount(dst, minlength=n)
        self.sage = matrix(src, dst, 1 / counts[dst], (n, n))
        src, dst = np.r_[src, :n], np.r_[dst, :n]
        d = (counts + 1.0) ** -0.5
        self.gcn = matrix(src, dst, d[src] * d[dst], (n, n))
        self.split = np.cumsum([len(v) for v in x.values()])[:-1]


# graph attention
def attention(h, edges, w, p, linear):
    kqv = {t: linear(x, p + "kqv_lin.lins." + t).reshape(len(x), 3, 2, 12) for t, x in h.items()}
    deliveries = {t: [] for t in h}
    for j, (a, r, b, src, dst, _) in enumerate(edges):
        idx = [j, j + len(edges)]

        def transform(values, weight):
            return np.matmul(values.transpose(1, 0, 2), weight[idx]).transpose(1, 0, 2)[src]

        key = transform(kqv[a][:, 0], w[p + "k_rel.weight"])
        val = transform(kqv[a][:, 2], w[p + "v_rel.weight"])
        rel = w[p + "p_rel." + "__".join([a, r, b])]
        score = (key * kqv[b][dst, 1]).sum(-1) * rel / np.float32(12**0.5)
        deliveries[b].append((dst, score, val))
    out = {}
    for t, x in h.items():
        dest, score, val = (np.concatenate(parts) for parts in zip(*deliveries[t]))
        peak = np.full((len(x), 2), -np.inf, "f")
        np.maximum.at(peak, dest, score)
        mass = np.exp(score - peak[dest])
        totals = np.zeros_like(peak)
        np.add.at(totals, dest, mass)
        agg = np.zeros_like(x)
        np.add.at(agg, dest, (val * (mass / totals[dest])[:, :, None]).reshape(-1, 24))
        alpha = expit(w[p + "skip." + t])
        out[t] = alpha * linear(agg * ndtr(agg), p + "out_lin.lins." + t) + (1 - alpha) * x
    return out


# checkpoint inference
def forward(name, g, w):
    def linear(x, k):
        return x @ w[k + ".weight"].T + w.get(k + ".bias", 0)

    def act(x, k):
        a = w[k + ".weight"] / np.sqrt(w[k + ".running_var"] + 1e-5)
        return np.maximum(0, (x - w[k + ".running_mean"]) * a + w[k + ".bias"])

    def project(x, k):
        z = w[k + ".0.weight"] if x.ndim == 1 else linear(x, k + ".0")
        return act(z, k + ".1")

    if name == "Context MLP":
        z = project(g.x["project"], "project")
        for d in range(2):
            z = z + project(z, "blocks." + str(d))
    else:
        h = {t: project(x, "projections." + t) for t, x in g.x.items()}
        for d in range(2):
            p = f"layers.{d}."
            if name == "R-GCN":
                change = {t: linear(x, p + "root") for t, x in h.items()}
                for j, (a, _, b, _, _, adj) in enumerate(g.edges):
                    change[b] += linear(adj @ h[a], p + "neighbor." + str(j))
            elif name == "HGT":
                change = attention(h, g.edges, w, p, linear)
            else:
                z = np.vstack(list(h.values()))
                if p + "root.weight" in w:
                    msg = linear(g.sage @ z, p + "neighbor") + linear(z, p + "root")
                else:
                    msg = linear(g.gcn @ z, p + "neighbor")
                change = dict(zip(h, np.split(msg, g.split)))
            h = {t: x + act(change[t], f"norms.{d}." + t) for t, x in h.items()}
        z = h["project"]
    return linear(np.maximum(0, linear(z, "head.0")), "head.3").ravel()


def neural(g, name, weights, verify=False):
    parts = []
    for i, expected in enumerate(weights["raw"]):
        pred = forward(name, g, {k: v[i] for k, v in weights.items()})
        if verify:
            np.testing.assert_allclose(pred, expected, atol=1e-5, rtol=1e-5)
        parts.append(standard(pred))
    return scale(np.stack(parts).reshape(3, 3, -1).mean(1).mean(0))


# boosted trees
def trees(x, w):
    idx = np.broadcast_to(w["start"], (len(x), len(w["start"])))
    rows = np.arange(len(x))[:, None]
    for _ in range(4):
        left = x[rows, w["feature"][idx]] < w["value"][idx]
        idx = np.where(left, w["left"][idx], w["right"][idx])
    prediction = w["value"][idx].copy()
    prediction[:, 0] += w["base"]
    return prediction.cumsum(1)


def predict(g, semantic, width, rates, models, config, verify=False):
    x = g.x["project"]
    scores = {name: neural(g, name, models[name], verify) for name in NEURAL}
    scores["Logistic regression"] = scale(
        np.mean([standard(x @ v["coef"] + v["bias"]) for v in models["linear"]], 0)
    )
    raw = trees(x, models["extended"])
    scores["XGBoost"] = scale(np.mean([standard(raw[:, k - 1]) for k in (40, 100, 160)], 0))
    partner = scale(
        np.mean(
            [
                scale(standard(trees(z, models[key])[:, -1]))
                for key, z in (("title", x[:, :width]), ("semantic", semantic))
            ],
            0,
        )
    )
    for key, base in config["combination_bases"].items():
        other = config["combination_partners"][key]
        b = partner if other == "XGBoost" else scores[other]
        weight = config["combination_weights"][key]
        scores[key] = (1 - weight) * scale(scores[base]) + weight * scale(b)
    scores["Campus history"] = rates
    return scores


def weights():
    return {
        **{name: load("net" + str(i)) for i, name in enumerate(NEURAL)},
        "linear": [load("linear" + str(i)) for i in (1, 5, 20)],
        **{k: load(k) for k in ("title", "semantic", "extended")},
    }
