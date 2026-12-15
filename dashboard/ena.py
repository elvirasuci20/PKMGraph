from collections import Counter, defaultdict, deque

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components, shortest_path

SEED = 42


# semantic communities


def communities(matrix):
    rng = np.random.default_rng(SEED)
    labels = np.arange(matrix.shape[0])
    graph = matrix.astype(float)
    volume = float(graph.sum())
    while True:
        size = graph.shape[0]
        degree = np.asarray(graph.sum(axis=1)).ravel()
        groups = np.arange(size)
        mass = degree.copy()
        links = [list(zip(row.indices.tolist(), row.data.tolist())) for row in graph]
        for _ in range(60):
            changed = False
            for i in rng.permutation(size):
                old = groups[i]
                weights = defaultdict(float)
                for j, weight in links[i]:
                    if j != i:
                        weights[groups[j]] += weight
                mass[old] -= degree[i]
                best = old
                value = weights[old] - degree[i] * mass[old] / volume
                for group, w in weights.items():
                    gain = w - degree[i] * mass[group] / volume
                    if gain > value + 1e-12:
                        best, value = group, gain
                changed |= old != best
                groups[i] = best
                mass[best] += degree[i]
            if not changed:
                break
        _, assignment = np.unique(groups, return_inverse=True)
        count = int(assignment.max()) + 1
        if count == size:
            break
        labels = assignment[labels]
        projection = sparse.csr_matrix((np.ones(size), (np.arange(size), assignment)), shape=(size, count))
        graph = (projection.T @ graph @ projection).tocsr()
        graph.sort_indices()
    order = np.argsort(-np.bincount(labels), kind="stable")
    labels = np.argsort(order)[labels]
    mass = np.asarray(graph.sum(axis=1)).ravel()
    modularity = graph.diagonal().sum() / volume - np.square(mass / volume).sum()
    return labels, float(modularity)


# project centrality


def centrality(graph):
    n = graph.shape[0]
    nodes = np.random.default_rng(SEED).choice(n, min(128, n), replace=False)
    adj = [r.indices.tolist() for r in graph]
    bridge = np.zeros(n)
    for source in nodes.tolist():
        depth, paths, flow = [-1] * n, [0] * n, [0.0] * n
        parents = [[] for _ in range(n)]
        depth[source], paths[source] = 0, 1
        queue, stack = deque([source]), []
        while queue:
            u = queue.popleft()
            stack.append(u)
            level = depth[u] + 1
            for v in adj[u]:
                if depth[v] < 0:
                    queue.append(v)
                    depth[v] = level
                if depth[v] == level:
                    parents[v].append(u)
                    paths[v] += paths[u]
        for v in reversed(stack):
            factor = (1 + flow[v]) / paths[v]
            for u in parents[v]:
                flow[u] += paths[u] * factor
        flow[source] = 0
        bridge += flow
    bridge *= n / (len(nodes) * (n - 1) * (n - 2))
    close = np.zeros(n)
    for start in range(0, n, 128):
        idx = np.arange(start, min(start + 128, n))
        dist = shortest_path(graph, method="D", indices=idx, unweighted=True)
        finite = np.isfinite(dist)
        reach = finite.sum(axis=1) - 1
        dist[~finite] = 0
        close[idx] = reach ** 2 / ((n - 1) * np.maximum(1, dist.sum(axis=1)))
    return bridge, close, len(nodes)


# label mixing


def mixing(labels, schemes, src, dst):
    n = len(labels)
    positives = labels.sum()
    global_rate = 2 * positives * (n - positives) / (n * (n - 1))
    size = np.bincount(schemes)
    hits = np.bincount(schemes, weights=labels)
    rate = hits / size
    u, v = schemes[src], schemes[dst]
    same = u == v
    mixed = rate[u] + rate[v] - 2 * rate[u] * rate[v]
    mixed[same] *= size[u[same]] / (size[u[same]] - 1)
    pairs = np.bincount(labels[src] * 2 + labels[dst], minlength=4)
    return dict(observed=float((pairs[1] + pairs[2]) / len(dst)), globalRate=float(global_rate),
                within=float(mixed.mean()), pairs=pairs.tolist())


# relation summaries


def distribution(values):
    distinct, frequency = np.unique(values, return_counts=True)
    return dict(median=float(np.median(values)), p90=float(np.percentile(values, 90)),
                peak=int(values.max()), hist=list(zip(distinct.tolist(), frequency.tolist())))


def summary(year, data):
    n = len(data["ids"])
    peers = np.asarray(data["peers"])
    labels = np.asarray(data["actual"], dtype=int)
    _, schemes = np.unique(data["scheme"], return_inverse=True)
    src = peers.ravel()
    dst = np.repeat(np.arange(n), peers.shape[1])
    if np.any(src == dst) or np.any(np.diff(np.sort(peers), axis=1) == 0):
        raise ValueError("Invalid semantic neighbors")
    directed = sparse.csr_matrix((np.ones(len(src), dtype=np.int32), (src, dst)), shape=(n, n))
    graph = directed.maximum(directed.T).tocsr()
    degree = np.diff(graph.indptr)
    triangles = np.asarray((graph @ graph).multiply(graph).sum(axis=1)).ravel()
    clustering = triangles / np.maximum(1, degree * (degree - 1))
    component, membership = connected_components(directed, connection="weak")
    strong, sids = connected_components(directed, connection="strong")
    groups, quality = communities(graph)
    bridge, close, samples = centrality(graph)
    rels = []
    def add(source, target, left, right):
        possible = len(left) * (len(right) - int(source == target))
        rels.append(dict(source=source, target=target, senders=len(left), receivers=len(right),
                         edges=int(right.sum()), density=float(right.sum() / possible),
                         incoming=distribution(right), outgoing=distribution(left)))
    ones = np.ones(n, dtype=int)
    for kind, values in [("Institution", data["campus"]), ("Scheme", schemes),
                         ("Topic", np.array(data["topic"]) - 1)]:
        counts = np.bincount(values, minlength=data["counts"][kind.lower()])
        add("Project", kind, ones, counts)
        add(kind, "Project", counts, ones)
    freq = np.bincount(src, minlength=n)
    add("Project", "Project", freq, np.bincount(dst, minlength=n))
    if sum(r["edges"] for r in rels) != data["edges"]:
        raise ValueError("ENA edge counts differ from graph")
    sims = np.array(data["similarity"])
    partitions = []
    for label in np.unique(groups):
        ix = np.flatnonzero(groups == label)
        mode = Counter(data["scheme"][i] for i in ix).most_common(1)[0]
        partitions.append(dict(size=len(ix), dominant=mode[0], count=mode[1],
                               hits=int(labels[ix].sum()), cohesion=float(clustering[ix].mean())))
    nodes = [
        [int(groups[i])+1, int(degree[i]),
         round(float(close[i]), 6), round(float(bridge[i]), 7), round(float(clustering[i]), 6),
         int(freq[i]), int(membership[i])+1, int(sids[i])+1,
         round(float(sims[i].mean()), 6)]
        for i in range(n)
    ]
    mean_sim = sims.mean(axis=0)
    return dict(year=int(year), relations=rels,
                meanCosine=float(mean_sim.mean()), similarity=mean_sim.tolist(),
                mixing=mixing(labels, schemes, src, dst), projects=nodes,
                weak=int(component), strong=int(strong), largest=int(np.bincount(membership).max()),
                largestStrong=int(np.bincount(sids).max()), undirected=int(graph.nnz // 2),
                reciprocity=float((2 * len(src) - graph.nnz) / len(src)),
                meanCluster=float(clustering.mean()), clusters=partitions,
                modularity=quality, samples=samples)


# annual analytics cache


def fingerprint():
    from hashlib import sha256
    from .pkm_engine import MASTER, OUT, EMB, ROOT
    from code_exp.visualize_subgraph import REFERENCE
    from pathlib import Path

    files = [
        Path(__file__), ROOT / "code_exp/visualize_subgraph.py", MASTER, REFERENCE,
        OUT / "graph_inventory.csv", OUT / "model_selection.json",
        OUT / "topic_memberships.csv", EMB / "project_title_embeddings.npz",
        ROOT / "dashboard/live/features.npz",
    ]
    digest = sha256()
    for path in files:
        content = path.read_bytes()
        if path.suffix != ".npz":
            content = content.replace(b"\r\n", b"\n")
        digest.update(sha256(content).digest())
    return digest.hexdigest()


def annual_index(engine, export=False):
    import gzip
    import json
    from pathlib import Path
    from code_exp.visualize_subgraph import graph_data

    path = Path(__file__).with_name("ena_metrics.json.gz")
    key = fingerprint()
    if not export and path.exists():
        try:
            with gzip.open(path, "rt", encoding="utf8") as file:
                data = json.load(file)
            if data["source"] == key:
                return data["years"]
        except (ValueError, OSError, KeyError, EOFError):
            pass
    snapshots = graph_data(engine)["years"]
    years = {str(y): summary(y, a) for y, a in snapshots.items()}
    if export:
        raw = json.dumps({"source": key, "years": years}, separators=(",", ":"), allow_nan=False)
        path.write_bytes(gzip.compress(raw.encode(), mtime=0))
    return years


if __name__ == "__main__":
    from .pkm_engine import PKMEngine

    annual_index(PKMEngine(), export=True)

