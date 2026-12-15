export default function render(component) {
  const root = component.parentElement.querySelector("#studio"),
    D = component.data.db
  if (root._update && root._data === D.version) {
    root._update(component)
    return
  }
  root._cleanup?.()
  root._data = D.version
  let bridge = component,
    answer = component.data.answer,
    waiting = false
  const $ = (s) => root.querySelector(s),
    $$ = (s) => Array.from(root.querySelectorAll(s))
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    )
  const icon = (n, w = 19) =>
    '<svg width="' +
    w +
    '" height="' +
    w +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    D.icons[n] +
    "</svg>"
  const num = (n) => Number(n).toLocaleString("en-US"),
    pct = (n, d = 1) => (100 * n).toFixed(d) + "%",
    dec = (n, d = 4) => (n == null ? "—" : Number(n).toFixed(d)),
    signed = (n) => (n > 0 ? "+" : "") + n
  const P = D.projects,
    M = D.models,
    A = D.annual,
    T = D.cohorts[0],
    Y = D.year,
    F = A.at(-1).Finalists,
    N = P.length,
    L = M[0],
    base = M.findIndex((m) => m.Model === "Campus history")
  const pages = {
    home: ["layout-dashboard", "Overview"],
    eda: ["chart-column-big", "Data explorer"],
    graph: ["waypoints", "Graph explorer"],
    method: ["network", "Methodology"],
    models: ["layers-3", "Model results"],
    queue: ["clipboard-list", "Review queue"],
    plan: ["calendar-days", "Planning"],
    routing: ["users-round", "Reviewer routing"],
    title: ["notebook-pen", "Title evaluator"],
  }
  const state = {
    page: "home",
    dataMode: "Cohorts",
    year: 0,
    instScheme: "All schemes",
    trend: "Projects",
    metric: "AP",
    family: "All",
    model: 0,
    scope: "All projects",
    k: D.k,
    strategy: "Global ranking",
    minimum: 40,
    scheme: "All schemes",
    view: "Selected projects",
    filter: "",
    review: "All evidence",
    flag: false,
    offset: 0,
    instSearch: "",
    form: answer?.input || D.examples[0],
    match: "All schemes",
    motion: !matchMedia("(prefers-reduced-motion: reduce)").matches,
  }
  const s = state
  let id = "",
    dispose = () => {},
    exportRows = [],
    filtered = [],
    pageSize = 10
  const jump = (to, text, cl = "link") =>
    `<button class="${cl}" data-go="${to}">${text} ${icon("arrow-up-right", 16)}</button>`
  const round = (to, label) =>
    `<button class="round" data-go="${to}" aria-label="${label}" title="${label}">${icon("arrow-up-right")}</button>`
  const button = (act, label, n, cl = "btn") =>
    `<button type="button" class="${cl}" data-act="${act}" title="${esc(label)}" aria-label="${esc(label)}">${n ? icon(n, 17) : ""}${cl.includes("round") ? "" : esc(label)}</button>`
  const select = (key, values, label, current = s[key]) =>
    `<label class="dropdown"><select data-set="${key}" aria-label="${esc(label)}">${values
      .map((v) => {
        let [value, name] = Array.isArray(v) ? v : [v, v]
        return `<option value="${esc(value)}" ${String(value) === String(current) ? "selected" : ""}>${esc(name)}</option>`
      })
      .join("")}</select>${icon("chevron-down", 15)}</label>`
  const field = (label, html) => `<label class="field"><span>${label}</span>${html}</label>`
  const segment = (key, values) =>
    `<div class="segments">${values.map((v) => `<button data-pick="${key}" data-value="${v}" aria-pressed="${s[key] === v}">${v}</button>`).join("")}</div>`
  const cap = (title, side = "", sub = "") =>
    `<div class="cap"><div><h2>${title}</h2>${sub ? `<p>${sub}</p>` : ""}</div>${side}</div>`
  const table = (labels, rows, extra = "") =>
    `<div class="scroll ${extra}"><table><thead><tr>${labels.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rows.length ? rows.join("") : `<tr><td colspan="${labels.length}">No matching records. Try a different filter.</td></tr>`}</tbody></table></div>`
  const tr = (cells, cls = "") =>
    `<tr class="${cls}">${cells.map((v) => `<td>${v ?? "—"}</td>`).join("")}</tr>`
  const chip = (t) => `<span class="chip">${esc(t)}</span>`
  const note = (t) => `<div class="note">${icon("info", 17)}<div>${t}</div></div>`
  const tiles = (items) =>
    `<div class="tiles" style="--n:${items.length}">${items.map(([n, l, v, go, sub]) => `<${go ? "button" : "div"} class="tile" ${go ? 'data-go="' + go + '"' : ""}><i>${icon(n, 22)}</i><div><small>${l}</small><strong>${v}</strong>${sub ? `<small>${sub}</small>` : ""}</div>${go ? icon("arrow-up-right", 17) : ""}</${go ? "button" : "div"}>`).join("")}</div>`
  const logo = `<svg viewBox="0 0 42 42" width="39" height="39" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M9 13 23 5l11 13-7 17-17-4Zm0 0 18 22M10 31l24-13M23 5l-4 22"/>${[
    [9, 13],
    [23, 5],
    [34, 18],
    [27, 35],
    [10, 31],
    [19, 24],
  ]
    .map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.6" fill="#14335c"/>`)
    .join("")}</svg>`
  function nav() {
    return `<aside><button data-go="home" class="logo" aria-label="PKMGraph home">${logo}</button><nav>${Object.entries(
      pages,
    )
      .map(
        ([k, [n, l]], i) =>
          `${i === 5 ? "<hr>" : ""}<button data-go="${k}" aria-label="${l}" aria-current="${s.page === k ? "page" : "false"}">${icon(n, 21)}<span>${l}</span></button>`,
      )
      .join(
        "",
      )}</nav><div class="foot">${button("motion", s.motion ? "Pause motion" : "Enable motion", s.motion ? "pause" : "play", "round")}</div></aside>`
  }
  const searchBtn = () =>
    `<div class="tools"><button class="search" data-act="search">${icon("search", 17)} <span>Search projects</span><kbd>Ctrl K</kbd></button>${button("help", "Dashboard guide", "circle-help", "round")}</div>`
  const crumb = () =>
    `<div class="crumb"><button data-go="home">PKMGraph</button>${icon("chevron-right", 14)}${pages[s.page][1]}</div>`
  function heading(desc) {
    return `<header><div>${crumb()}<h1>${pages[s.page][1]}</h1><p>${desc}</p></div>${searchBtn()}</header>`
  }
  function spark(col) {
    const a = A.map((d) => d[col]),
      max = Math.max(...a),
      min = Math.min(...a)
    const line = a
      .map((y, i) => [3 + i * 21, 24 - (19 * (y - min)) / (max - min)])
      .map((p) => p.join(","))
      .join(" ")
    return `<svg width="91" height="30" viewBox="0 0 91 30"><polyline points="${line}" fill="none" stroke="#225ca9" stroke-width="1.7" stroke-linejoin="round"/><circle cx="87" cy="${line.split(",").at(-1)}" r="3" fill="#174c93"/></svg>`
  }
  function hero() {
    return `<section class="hero">${network()}<div class="headcopy">${crumb()}<h1>PIMNAS Analytics</h1><p>Funded PKM projects across Indonesia, <span style="white-space:nowrap">${A[0].Year}–${Y}</span></p><div class="glassrow">${[
      ["Projects", "Funded projects", T.n],
      ["Finalists", "PIMNAS finalists", T.hits],
    ]
      .map(
        ([k, name, value]) =>
          `<button class="glass" data-trend="${k}"><span>${name}${icon("arrow-up-right", 15)}</span><b>${num(value)}</b>${spark(k)}</button>`,
      )
      .join(
        "",
      )}</div></div>${searchBtn()}<button class="glass leader" data-go="models"><span><i></i> ${Y} AP leader ${icon("arrow-up-right", 16)}</span><b>${esc(L.Model)}</b><small>AP <strong>${dec(L.AP)}</strong> <em></em> ROC-AUC <strong>${dec(L["ROC-AUC"])}</strong></small></button></section>`
  }

  // chart elements

  function line(values, labels, fmt, legend) {
    const w = 660,
      h = 232,
      b = 194,
      pl = 92,
      pr = 34,
      top = 24,
      high = Math.max(...values) || 1,
      unit = high < 1 ? 0.05 : Math.pow(10, Math.floor(Math.log10(high / 4))) / 4,
      max = Math.ceil(high / 4 / unit) * unit * 4
    const pts = values.map((v, i) => [
      pl + ((w - pl - pr) * i) / (values.length - 1),
      b - (v / max) * (b - top),
    ])
    let path = "M" + pts[0].join(" ")
    pts.slice(1).forEach(([x, y], i) => {
      const [x0, y0] = pts[i]
      path += " C" + [x0 + (x - x0) * 0.42, y0, x - (x - x0) * 0.42, y, x, y].join(" ")
    })
    const uid = "fill" + Math.random().toString(36).slice(2)
    return `<svg viewBox="0 0 ${w} ${h}" class="linechart" role="group" aria-label="${esc(legend)}"><defs><linearGradient id="${uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#62a1eb" stop-opacity=".55"/><stop offset="1" stop-color="#c2e1ff" stop-opacity=".055"/></linearGradient></defs>${[0, 1, 2, 3, 4].map((i) => `<path d="M${pl} ${b - (i * (b - top)) / 4}H${w - pr}" stroke="#d8e5f3" stroke-dasharray="4 5"/><text x="${pl - 37}" y="${b - (i * (b - top)) / 4 + 4}" text-anchor="end">${fmt((max * i) / 4, true)}</text>`).join("")}<path class="area" fill="url(#${uid})" d="${path} L${w - pr} ${b}H${pl}Z"/><path class="draw" d="${path}" stroke="#185eb7" stroke-width="3.3" fill="none" pathLength="1"/>${pts.map(([x, y], i) => `<g class="point" tabindex="0" role="img" data-tip="${esc(labels[i] + " · " + fmt(values[i]) + " " + legend)}" aria-label="${esc(labels[i] + " " + fmt(values[i]))}"><path d="M${x} ${top}V${b}" stroke="#759bcf" opacity=".4" stroke-dasharray="3 3" class="guide"/><circle cx="${x}" cy="${y}" r="9" fill="#ffca5b" opacity=".34"/><circle cx="${x}" cy="${y}" r="5" fill="#ffcd5a" stroke="#174c93" stroke-width="2.3"/><text x="${x}" y="${b + 27}" text-anchor="middle">${labels[i]}</text><text class="num" x="${x}" y="${y - 17}" text-anchor="middle">${fmt(values[i])}</text><rect x="${x - 30}" y="0" width="60" height="${b + 6}" fill="transparent"/></g>`).join("")}</svg>`
  }
  const bars = (items, fmt = num, action = "", max = Math.max(...items.map((x) => x[1]))) =>
    `<div class="bars">${items.map(([name, n, idx, tip], i) => `<${action ? "button" : 'div tabindex="0"'} class="barrow" ${action ? "data-" + action + '="' + idx + '"' : ""} data-tip="${esc(tip || name + " · " + fmt(n))}"><span>${esc(name)}</span><div class="track"><i style="--i:${i};width:${(100 * n) / (max || 1)}%"></i></div><b>${fmt(n)}</b></${action ? "button" : "div"}>`).join("")}</div>`
  function annual() {
    const k = s.trend,
      rate = k === "Prevalence"
    return `<section class="card annual">${cap("Cohort trends", select("trend", ["Projects", "Finalists", ["Prevalence", "Finalist rate"]], "Cohort measure"), "PKM funding and PIMNAS qualification by year")}<div class="plot">${line(
      A.map((a) => a[k]),
      A.map((a) => a.Year),
      rate ? (n, axis) => pct(n, axis ? 0 : 1) : num,
      rate ? "qualified" : k.toLowerCase(),
    )}</div></section>`
  }
  function reviewStats() {
    const hits = D.order[s.model].slice(0, s.k).reduce((n, i) => n + P[i].pimnas_qualified, 0)
    return { hits, precision: hits / s.k, recall: hits / F }
  }
  function coverage() {
    const { hits, precision, recall } = reviewStats()
    return `<div class="ringrow"><div class="ring"><svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="52" stroke="#365883" fill="none" stroke-width="10"/><circle class="arc" cx="60" cy="60" r="52" fill="none" stroke="#ffcb50" stroke-linecap="round" stroke-width="10" pathLength="100" stroke-dasharray="100 100" stroke-dashoffset="${100 - precision * 100}" transform="rotate(-90 60 60)"/></svg><div><strong>${pct(precision)}</strong><small>Precision</small></div></div><div class="ringstat"><b class="matched">${num(hits)} <small>/ ${num(s.k)}</small></b><span>Finalists in Top-K</span><hr><b class="recall">${pct(recall)}</b><span>Recall</span></div></div>`
  }
  function home() {
    return (
      hero() +
      tiles([
        ["landmark", "Institutions", num(T.campuses), "eda"],
        ["layers-3", "PKM schemes", D.schemes.length, "plan"],
        ["graduation-cap", "Finalist rate", pct(T.hits / T.n), "eda"],
        ["boxes", "Models evaluated", M.length, "models"],
      ]) +
      `<div class="grid wide">${annual()}<section class="card dark">${cap("Review coverage", round("queue", "Open review queue"), Y + " · Global ranking")}<div class="darkpick">${modelPicker()}</div><div id="coverage">${coverage()}</div><div class="budget"><label for="budget">Review budget</label><strong id="kVal">Top ${s.k}</strong></div><input id="budget" type="range" aria-label="Review budget" min="1" max="${N}" step="1" value="${s.k}" style="--progress:${(s.k / N) * 100}%"></section></div>
 <div class="grid"><section class="card">${cap("Leading models", jump("models", "All " + M.length + " models"), "Average precision on the " + Y + " cohort")}${bars(
   M.slice(0, 5).map((m, i) => [m.Model, m.AP, i]),
   (n) => dec(n),
   "detail",
 )}</section>
 <section class="card">${cap("Projects by scheme", jump("graph", "Explore graph"), "Funded projects · " + Y)}${bars(
   D.plan
     .map((r, i) => [r.scheme, r.Projects, i])
     .sort((a, b) => b[1] - a[1])
     .slice(0, 5),
   num,
   "scheme",
 )}</section></div>`
    )
  }

  // cohort explorer

  function eda() {
    const d = D.cohorts.find((x) => x.year === s.year)
    const sections = [
      ["Cohorts", "chart-column-big", "Compare cohorts, scheme participation and institution-level outcomes."],
      ["Network structure", "network", "Exploratory network analysis (ENA) · Degree, link concentration and density by relation."],
      ["Title similarity", "scan-text", "Compare semantic links and actual PIMNAS outcomes."],
      ["Communities", "boxes", "Explore connected components, communities and project centrality."],
    ]
    const index = sections.findIndex(([label]) => label === s.dataMode)
    const tabs = sections.map(([label,glyph],i) =>
      `<button data-pick="dataMode" data-value="${label}" aria-pressed="${i===index}">${icon(glyph,17)}${label}</button>`
    ).join("")
    const controls = heading(sections[index][2]) +
      `<div class="enTabs" role="group" aria-label="Data explorer sections">${tabs}</div>` +
      `<div class="cap enYears">${segment("year", [0, ...A.map((r) => r.Year)]).replace(">0</button>", ">All years</button>")}</div>`
    if (index) return controls + ena.page(index-1)
    return (
      controls +
      tiles([
        ["file-text", "Funded projects", num(d.n)],
        ["graduation-cap", "Finalists", num(d.hits)],
        ["landmark", "Institutions", d.campuses],
        ["scan-text", "Median title length", d.length + " words"],
      ]) +
      `<div class="grid"><section class="card">${cap("Awarded projects", chip(s.year || "All years"), "Select a scheme for its annual history")}${bars(
        d.schemes.map((x) => [x.scheme, x.size, D.schemes.indexOf(x.scheme)]).sort((a, b) => b[1] - a[1]),
        num,
        "scheme",
      )}</section>
 <section class="card">${cap("Qualification by scheme", chip(pct(d.hits / d.n) + " overall"), "Share of funded projects that reached PIMNAS")}${bars(
   d.schemes
     .map((x) => [
       x.scheme,
       x.mean,
       D.schemes.indexOf(x.scheme),
       x.sum + " finalists from " + x.size + " projects",
     ])
     .sort((a, b) => b[1] - a[1]),
   (n) => pct(n),
   "scheme",
 )}</section></div>
 <section class="card">${cap("Finalist rate by cohort", chip("2022–" + Y), "Each cell shows the share of funded projects that qualified. Select a year or a scheme to explore it.")}
 ${table(
   ["Scheme", ...A.map((a) => a.Year)],
   D.schemes.map((key, i) =>
     tr([
       `<button class="link" data-scheme="${i}">${key}</button>`,
       ...D.cohorts.slice(1).map((row) => {
         const r = row.schemes.find((x) => x.scheme === key)
         return r
           ? `<button class="heat" style="background:rgba(69,136,213,${0.07 + r.mean * 0.85})" data-pick="year" data-value="${row.year}" data-tip="${row.year} · ${r.sum} of ${r.size}">${pct(r.mean)}</button>`
           : "—"
       }),
     ]),
   ),
   "heatmap",
 )}</section>
 <section class="card">${cap("Institution breakdown", button("campusCSV", "Export institutions", "download"), "Sorted by funded projects · " + (s.year || "all years"))}<div class="controls">${select("instScheme", ["All schemes", ...D.schemes], "Institution scheme")}${searchBox("instSearch", "Find institution")}</div><div id="listing"></div></section>`
    )
  }
  function searchBox(key, label) {
    return `<label class="inputsearch">${icon("search", 17)}<input type="search" aria-label="${label}" placeholder="${label}" data-search="${key}" value="${esc(s[key])}"></label>`
  }
  const metrics = [
    "AP",
    "ROC-AUC",
    "Hits",
    "P@K",
    "R@K",
    "AP@K",
    "NDCG@K",
    "Validation AP",
    "Accuracy",
    "Precision",
    "Recall",
    "Specificity",
    "F1",
    "Macro-F1",
    "MCC",
    "Brier",
    "ECE",
  ]
  const label = (x) => x.replace("@K", "@" + D.k).replace(/^Hits$/, "Hits@" + D.k)
  const fmtValue = (m, x) => (x === "Hits" ? num(m[x]) : dec(m[x]))
  function models() {
    const lower = ["Brier", "ECE"].includes(s.metric),
      pair = D.comparison
    const list = M.map((m, i) => ({ ...m, i }))
      .filter((m) => s.family === "All" || m.Family === s.family)
      .sort((a, b) => (lower ? 1 : -1) * (a[s.metric] - b[s.metric]))
    const best = list[0],
      max = Math.max(...list.map((r) => r[s.metric]))
    const cols = [
      s.metric,
      ...["AP", "ROC-AUC", "Hits", "P@K", "R@K", "NDCG@K"].filter((x) => x !== s.metric),
    ]
    return (
      heading(
        "Compare all " +
          M.length +
          " rankings on the same " +
          num(N) +
          " funded projects. Select a model to inspect every metric.",
      ) +
      `<section class="card">${cap("Model leaderboard", button("resultsCSV", "Export results", "download"), Y + " evaluation · K = " + D.k)}<div class="controls">${segment("family", ["All", "GNN", "Non-GNN"])}${select(
        "metric",
        metrics.map((x) => [x, label(x)]),
        "Sort by metric",
      )}<small>${lower ? "Lower" : "Higher"} is better</small></div>
 ${table(
   ["#", "Model", ...cols.map(label)],
   list.map((r, i) =>
     tr(
       [
         i + 1,
         `<button class="link" data-detail="${r.i}">${esc(r.Model)}${icon("arrow-up-right", 14)}</button><small class="fam">${r.Family}</small>`,
         ...cols.map((x, j) =>
           j
             ? fmtValue(r, x)
             : `<div class="metricbar"><i style="--i:${i};width:${(r[x] / max) * 100}%"></i><b>${fmtValue(r, x)}</b></div>`,
         ),
       ],
       r[s.metric] === best[s.metric] ? "winner" : "",
     ),
   ),
   "ranking",
 )}
 </section>
 ${note(`<b>${esc(pair["Graph model"])}</b> vs ${esc(pair["Control model"])} · AP difference ${signed(dec(pair["Graph AP"] - pair["Control AP"]))}. The 95% paired interval over ${num(pair.Resamples)} campus bootstrap samples [${dec(pair.Lower)}, ${dec(pair.Upper)}] ${pair.Lower <= 0 && pair.Upper >= 0 ? "includes" : "excludes"} zero.`)}
 <section class="card">${cap("Component ablation", chip(D.leader), "Loss is the full model’s result minus the result under each condition.")}
 ${table(
   ["Condition", "AP", "AP loss", "95% interval", "ROC-AUC", "Hits", "Hit loss"],
   D.ablation.map((a) =>
     tr([
       esc(a.Condition),
       dec(a.AP),
       dec(a["AP loss"]),
       dec(a.Lower) + " to " + dec(a.Upper),
       dec(a["ROC-AUC"]),
       a.Hits,
       a["Hit loss"],
     ]),
   ),
 )}</section>`
    )
  }
  function method() {
    const nodes = [
      ["project", "Projects", N, 49, 47],
      ["institution", "Institutions", D.graph.find((r) => r.Target === "institution").Target_nodes, 15, 22],
      ["scheme", "Schemes", D.schemes.length, 83, 22],
      ["topic", "Topics", D.topics.length, 50, 82],
    ]
    return (
      heading("How PKMGraph ranks funded projects for same-year PIMNAS qualification.") +
      `<div class="grid"><section class="card graphcard">${cap("Annual graph", jump("graph", "Explore graph"), "Select a node type to inspect its relations.")}<div class="network"><svg viewBox="0 0 500 300" preserveAspectRatio="none"><path d="M75 66L245 141L415 66M245 141L250 246M205 141 C155 18 330 10 285 141" stroke="#5489cb" stroke-width="1.8" stroke-dasharray="6 4" fill="none"/></svg>${nodes.map(([k, name, v, x, y]) => `<button data-node="${k}" style="left:${x}%;top:${y}%"><strong>${num(v)}</strong>${name}</button>`).join("")}</div><p>Each year has a separate graph. Every project also links to ${D.neighbors} similar titles from its own cohort.</p></section>
 <section class="card">${cap("From title to ranking", chip("4 stages"))}${[
   [
     "Funding records",
     "Match the announced projects to PIMNAS rosters. Only earlier rosters contribute to historical features.",
   ],
   [
     "Title representation",
     "Combine text embeddings and lexical features. Spherical k-means assigns each project to one of " +
       D.topics.length +
       " topics.",
   ],
   [
     "Graph and tabular models",
     "R-GCN aggregates messages by relation. XGBoost uses title features, institutional history and project context.",
   ],
   [
     "Score fusion",
     "The leading pair weights R-GCN and XGBoost equally. Ranking uses the fused score. Calibrated probabilities inform planning.",
   ],
 ]
   .map(([name, t], i) => `<div class="step"><i>0${i + 1}</i><div><h3>${name}</h3><p>${t}</p></div></div>`)
   .join("")}</section></div>
 <section class="card">${cap("New title simulation", jump("title", "Evaluate title"), "2026 reference cohort")}
 <p>The evaluator loads 54 saved neural checkpoints from six architectures, three seeds and epochs 12, 16 and 20. Training uses the 2022–2025 cohorts. A matching 2026 title, institution and scheme retrieves the archived prediction.</p>
 <p>For a new title, MiniLM and lexical features define a project with links to its institution, scheme, topic and ten nearest titles. Graph models update node representations on this augmented graph. The score combines both components for hybrid models. Standalone XGBoost uses a different feature set from the XGBoost component in a pair.</p>
 <p>Results are simulations for funded projects. Reference features and incoming neighbors of existing projects stay fixed. Guideline similarities for new text are approximated from historical alignments. All methods share the same review budget.</p></section>
 <section class="card">${cap("Temporal evaluation", jump("models", "Compare models"), "Rolling validation · seeds " + D.seeds.join(", "))}
 ${table(
   ["Stage", "Training", "Evaluation", "Funded", "Finalists", "Rate"],
   A.filter((a) => a.Year >= D.folds[0]).map((a) =>
     tr([
       chip(a.Partition),
       A[0].Year + "–" + (a.Year - 1),
       a.Year,
       num(a.Projects),
       num(a.Finalists),
       pct(a.Prevalence),
     ]),
   ),
 )}
 ${note("The AP leader was identified on the " + Y + " test cohort. The capacity simulations and ablations describe this same cohort. These results do not measure whether unfunded proposals deserved funding.")}</section>
 <section class="card">${cap("Topic profiles", chip(Y), "Low margin means the two closest topics have similar scores.")}${table(
   ["Topic", "Selected keywords", "Projects", "Low margin"],
   D.topics.map((t) => tr([t.Group, esc(t["Selected keywords"]), t.Projects, t["Low margin"]])),
 )}</section>`
    )
  }

  // review scenarios

  const modelPicker = () =>
    select(
      "model",
      M.map((r, i) => [i, r.Model]),
      "Ranking model",
    )
  function methods(extra = "") {
    return `<section class="card modelbar">${field("Ranking model", modelPicker())}${field("Review budget", `<input type="number" aria-label="Review budget" min="1" max="${N}" data-set="k" value="${s.k}">`)}${extra}<button class="link" data-detail="${s.model}">${icon("layers-3", 16)} Method & metrics</button></section>`
  }
  function projections() {
    return D.plan.map((r) => {
      const Expected = P.reduce((n, p, i) => n + (p.scheme === r.scheme ? D.prob[s.model][i] : 0), 0)
      return { ...r, Expected, Residual: r.Observed - Expected, Model: M[s.model].Model }
    })
  }
  function scenarios() {
    const baseIds = D.order[s.model].slice(0, s.k),
      baseSet = new Set(baseIds)
    const campus = (i) => P[i].institution_code_source,
      original = new Set(baseIds.map(campus))
    const count = (ids) => ids.reduce((n, i) => n + P[i].pimnas_qualified, 0)
    const targets = [
      ...new Set(
        D.reach.map((r) =>
          Math.min(
            Math.round((r.Minimum * s.k) / D.k),
            new Set(P.map((x) => x.institution_code_source)).size,
          ),
        ),
      ),
    ]
    return targets.map((Minimum) => {
      const ids = [...queueFor(s.model, "Minimum campuses", Minimum)],
        seen = new Set(ids.map(campus))
      return {
        Minimum,
        Campuses: seen.size,
        Finalists: count(ids),
        "New campuses": [...seen].filter((c) => !original.has(c)).length,
        Change: count(ids) - count(baseIds),
        Exchanges: ids.filter((i) => !baseSet.has(i)).length,
        "Limited history": ids.filter((i) => D.history[i] < 10).length,
      }
    })
  }
  function queueFor(m, strategy = s.strategy, minimum = s.minimum) {
    const order = D.order[m],
      k = s.k
    if (strategy === "Minimum campuses") {
      const group = new Set(),
        forced = new Set()
      for (const i of order) {
        if (forced.size >= Math.min(k, minimum)) break
        const code = P[i].institution_code_source
        if (!group.has(code)) {
          group.add(code)
          forced.add(i)
        }
      }
      for (const i of order) {
        if (forced.size >= k) break
        forced.add(i)
      }
      return new Set(order.filter((i) => forced.has(i)))
    }
    if (strategy === "Proportional by scheme") {
      const quotas = D.schemes.map((key) => {
        const exact = (D.plan.find((r) => r.scheme === key).Projects * k) / N
        return { key, count: Math.floor(exact), fraction: exact % 1 }
      })
      let left = k - quotas.reduce((n, q) => n + q.count, 0)
      quotas
        .sort((a, b) => b.fraction - a.fraction)
        .slice(0, left)
        .forEach((q) => q.count++)
      const remaining = Object.fromEntries(quotas.map((q) => [q.key, q.count]))
      return new Set(order.filter((i) => remaining[P[i].scheme]-- > 0))
    }
    return new Set(order.slice(0, k))
  }
  function selection() {
    const chosen = queueFor(s.model),
      hist = queueFor(base),
      count = (set) => [...set].reduce((n, i) => n + P[i].pimnas_qualified, 0)
    return {
      chosen,
      hist,
      hits: count(chosen),
      prior: count(hist),
      campuses: new Set([...chosen].map((i) => P[i].institution_code_source)).size,
    }
  }
  function summary() {
    const { hits, prior, campuses } = selection()
    return (
      tiles([
        ["graduation-cap", "Finalists covered", hits + " / " + F],
        ["crosshair", "Precision", pct(hits / s.k)],
        ["chart-pie", "Recall", pct(hits / F)],
        ["landmark", "Campuses", campuses],
      ]) +
      note(
        `Campus history reaches ${prior} finalists at the same budget. The selected model reaches ${hits} (${signed(hits - prior)}). ` +
          (s.strategy === "Proportional by scheme"
            ? "This exploratory allocation divides slots by scheme size using largest remainders."
            : s.strategy === "Minimum campuses"
              ? "The first slot at each required campus is reserved before the remaining slots are filled by rank."
              : "Scores determine the project order. A hash of the project ID breaks ties."),
      )
    )
  }
  function queue() {
    const limit = Math.min(s.k, D.cohorts.at(-1).campuses)
    return (
      heading(
        "Simulate a fixed review budget for the " + Y + " cohort. Outcomes are shown retrospectively.",
      ) +
      `<section class="card controls choice">${field(
        "Ranking model",
        select(
          "model",
          M.map((r, i) => [i, r.Model]),
          "Ranking model",
        ),
      )}${field("Allocation", select("strategy", ["Global ranking", "Minimum campuses", "Proportional by scheme"], "Allocation"))}
 ${s.strategy === "Minimum campuses" ? field("Minimum campuses", `<input type="number" min="0" max="${limit}" value="${Math.min(limit, s.minimum)}" data-set="minimum">`) : ""}
 ${field("Review budget", `<div class="budgetrow"><input type="range" min="1" max="${N}" value="${s.k}" data-budget="yes" aria-label="Review budget" style="--progress:${(s.k / N) * 100}%"><input type="number" aria-label="Number of slots" min="1" max="${N}" data-set="k" value="${s.k}"></div>`)}</section><div id="summary">${summary()}</div>
 <section class="card">${cap("Ranked projects", button("listCSV", "Export queue", "download"))}
 <div class="controls">${searchBox("filter", "Title, campus or ID")}${select("scheme", ["All schemes", ...D.schemes], "Filter scheme")}${select("view", ["Selected projects", "All projects", "Recovered finalists", "Displaced finalists"], "Show projects")}</div><div id="listing"></div></section>`
    )
  }
  function plan() {
    const planRows = projections()
    let total = planRows.reduce((a, r) => a + r.Expected, 0)
    return (
      heading("Estimate the number of finalists and explore how review slots affect campus representation.") +
      methods() +
      tiles([
        ["chart-line", "Projected finalists", dec(total, 1)],
        ["graduation-cap", "Observed finalists", F],
        ["activity", "Observed minus projected", signed(dec(F - total, 1))],
        ["layers-3", "Schemes", D.schemes.length],
      ]) +
      `<div class="grid"><section class="card">${cap("Finalists by scheme", chip(Y), "Expected counts sum the probabilities of funded projects.")}<div class="legend"><i></i>Projected<i></i>Observed</div>
 <div class="cols">${planRows.map((r, i) => `<button data-scheme="${i}" data-tip="${r.scheme} · ${dec(r.Expected, 1)} projected · ${r.Observed} observed"><div>${[r.Expected, r.Observed].map((n) => `<i style="height:${(n / Math.max(...planRows.flatMap((t) => [t.Expected, t.Observed]))) * 94}%;--i:${i}"></i>`).join("")}</div>${r.scheme.slice(4)}</button>`).join("")}</div></section>
 <section class="card">${cap("Projection errors", button("planCSV", "Export", "download"))}${table(
   ["Scheme", "Expected", "Actual", "Residual"],
   planRows.map((r) => tr([r.scheme, dec(r.Expected, 1), r.Observed, signed(dec(r.Residual, 1))])),
 )}</section></div>
 <section class="card">${cap("Campus coverage scenarios", jump("queue", "Review queue"), esc(M[s.model].Model) + " · " + s.k + " reviews. Select a minimum to open the corresponding queue.")}
 ${table(
   [
     "Minimum",
     "Campuses reached",
     "Finalists",
     "New campuses",
     "Change in hits",
     "Exchanges",
     "Limited history",
   ],
   scenarios().map((r) =>
     tr([
       `<button class="link" data-scenario="${r.Minimum}">${r.Minimum} ${icon("arrow-up-right", 15)}</button>`,
       r.Campuses,
       r.Finalists,
       r["New campuses"],
       signed(r.Change),
       r.Exchanges,
       r["Limited history"],
     ]),
   ),
 )}</section>`
    )
  }
  function routing() {
    const hasD = (p) => p["Suggested domains"],
      hasM = (p) => p["Suggested methods"]
    const pool = D.order[s.model].slice(0, s.scope === "Top K" ? s.k : N).map((i) => P[i])
    const demand = D.demand.map((row) => {
      const key = row.Axis + "s"
      const matches = pool.filter((p) => (p[key] || "").split(", ").includes(row.Area))
      return { ...row, Titles: matches.length }
    })
    return (
      heading("The model sets project priority. Subject and method tags come from the title evidence.") +
      methods(
        field("Portfolio", select("scope", ["All projects", ["Top K", "Global Top " + s.k]], "Portfolio")),
      ) +
      tiles([
        ["book-open", "Domain assigned", pool.filter(hasD).length],
        ["microscope", "Method assigned", pool.filter(hasM).length],
        ["check", "Both assigned", pool.filter((p) => hasD(p) && hasM(p)).length],
        ["scan-line", "Neither assigned", pool.filter((p) => !hasD(p) && !hasM(p)).length],
      ]) +
      `<div class="grid">${["Domain", "Method"]
        .map(
          (
            k,
          ) => `<section class="card">${cap(k + " demand", chip("Titles"), "All detected tags, including additional expertise. Select an area to filter.")}
 ${bars(
   demand
     .map((x, i) => [x.Area, x.Titles, i, x.Titles + " of " + pool.length + " titles"])
     .filter((r) => D.demand[r[2]].Axis === k),
   num,
   "tag",
 )}</section>`,
        )
        .join("")}</div>
 <section class="card" id="portfolio">${cap("Reviewer portfolio", button("listCSV", "Export portfolio", "download"))}
 <div class="controls">${searchBox("filter", "Title, campus or expertise")}${select("scheme", ["All schemes", ...D.schemes], "Filter scheme")}${select("review", ["All evidence", ...new Set(P.map((p) => p.Review))], "Review evidence")}<label><input type="checkbox" data-set="flag" ${s.flag ? "checked" : ""}> Flagged schemes</label></div><div id="listing"></div></section>
 <details class="card"><summary>All projects · Scheme uncertainty and priority themes</summary>${table(
   ["Scheme", "Top 1", "Top 2", "Coverage", "Mean list size", "Flagged"],
   D.uncertainty.map((x) =>
     tr([x.Recorded, pct(x.Top1), pct(x.Top2), pct(x.Coverage), dec(x.Mean_size, 2), x.Review]),
   ),
 )}${table(
   ["ID", "Official theme"],
   D.themes.map((t) => tr([t["Theme ID"], esc(t["Official theme"])])),
 )}</details>`
    )
  }

  // result tables

  function listing() {
    const container = $("#listing")
    if (!container) return
    let labels, renderRow
    if (s.page === "eda") {
      const cohort = D.cohorts.find((x) => x.year === s.year)
      filtered = (
        s.instScheme === "All schemes" ? cohort.institutions : cohort.byScheme[s.instScheme] || []
      ).filter((x) =>
        (x.name + " " + x.institution_code).toLowerCase().includes(s.instSearch.toLowerCase().trim()),
      )
      labels = ["Institution", "Code", "Projects", "Finalists", "Finalist rate"]
      renderRow = (r) =>
        tr([esc(r.name), r.institution_code, num(r.projects), r.finalists, pct(r.finalists / r.projects)])
      exportRows = filtered.map((r) => ({
        year: s.year || "All years",
        scheme: s.instScheme,
        ...r,
        rate: r.finalists / r.projects,
      }))
    } else {
      const q = s.page === "queue",
        m = s.model,
        { chosen, hist } = q ? selection() : {}
      const topSet = new Set(D.order[m].slice(0, s.k))
      filtered = D.order[m]
        .map((i, j) => ({ i, p: P[i], rank: j + 1 }))
        .filter(({ i, p }) => {
          if (!q && s.scope === "Top K" && !topSet.has(i)) return false
          if (s.scheme !== "All schemes" && s.scheme !== p.scheme) return false
          if (q) {
            if (s.view === "Selected projects" && !chosen.has(i)) return false
            if (s.view === "Recovered finalists" && (!chosen.has(i) || hist.has(i) || !p.pimnas_qualified))
              return false
            if (s.view === "Displaced finalists" && (chosen.has(i) || !hist.has(i) || !p.pimnas_qualified))
              return false
          } else if ((s.flag && !p["Scheme flag"]) || (s.review !== "All evidence" && p.Review !== s.review))
            return false
          return [
            p.project_id,
            p.Institution,
            p.scheme,
            p.funding_title,
            p["Suggested domains"],
            p["Suggested methods"],
            p.Domains,
            p.Methods,
            p["Priority theme"],
          ]
            .join(" ")
            .toLowerCase()
            .includes(s.filter.trim().toLowerCase())
        })
      labels = q
        ? ["Rank", "Project", "Scheme", "Score", "Probability", "Selected", "Outcome"]
        : ["Rank", "Project", "Scheme", "Probability", "Suggested domains", "Suggested methods", "Review"]
      renderRow = ({ i, p, rank }) =>
        tr([
          rank,
          `<button class="project" data-project="${i}"><b>${esc(p.funding_title)}</b><small>${esc(p.Institution)} · ${p.project_id}</small></button>`,
          chip(p.scheme),
          ...(q
            ? [
                dec(D.score[m][i]),
                pct(D.prob[m][i], 2),
                chosen.has(i) ? "Yes" : "No",
                p.pimnas_qualified ? "Finalist" : "Funded only",
              ]
            : [
                pct(D.prob[m][i], 2),
                esc(p["Suggested domains"] || "—"),
                esc(p["Suggested methods"] || "—"),
                esc(p.Review),
              ]),
        ])
      exportRows = filtered.map(({ i, p, rank }) => {
        let data = { ...p, Rank: rank, Model: M[m].Model, Score: D.score[m][i], Probability: D.prob[m][i] }
        delete data["Score selection"]
        delete data["Campus scenario"]
        if (q) {
          Object.assign(data, {
            Selected: chosen.has(i),
            Strategy: s.strategy,
            Budget: s.k,
            Minimum: s.strategy === "Minimum campuses" ? Math.min(s.minimum, s.k) : 0,
          })
        }
        return data
      })
    }
    $$('[data-act="listCSV"],[data-act="campusCSV"]').forEach((b) => (b.disabled = !exportRows.length))
    if (s.offset >= filtered.length) s.offset = 0
    container.innerHTML =
      table(labels, filtered.slice(s.offset, s.offset + pageSize).map(renderRow), "listing") +
      `<div class="pager"><span>${filtered.length ? s.offset + 1 : 0}–${Math.min(s.offset + pageSize, filtered.length)} of ${num(filtered.length)}</span><div><button class="round" aria-label="Previous page" data-act="back" ${s.offset ? "" : "disabled"}>${icon("chevron-left")}</button><button class="round" aria-label="Next page" data-act="next" ${s.offset + pageSize >= filtered.length ? "disabled" : ""}>${icon("chevron-right")}</button></div></div>`
  }

  // title evaluation

  function comparison(a) {
    return M.map((m, i) => ({
      Model: m.Model,
      Source: a.archive == null ? "Simulation" : "Archive",
      Score: a.methods[i].score,
      Probability: a.methods[i].prob,
      Rank: a.methods[i].rank,
      Cohort: a.cohort,
      Percentile: a.methods[i].percentile,
      Budget: s.k,
      Selected: a.methods[i].rank <= s.k,
    }))
  }
  function resultPanel(a) {
    const m = M[s.model],
      r = a.methods[s.model],
      archived = a.archive != null,
      graph = m.Family === "GNN",
      inside = r.rank <= s.k
    const message = archived
      ? "Exact title, scheme and institution match. The scores and ranks come directly from the 2026 experiment."
      : "The new project joins 1,001 funded projects. Its title uses quantized MiniLM and approximate guideline features. The archive stays unchanged."
    const source = archived ? "Archive · " + P[a.archive].project_id : "New title · simulation"
    const caption =
      m.Model === "Campus history"
        ? "Only the institution’s prior record affects this baseline."
        : graph
          ? "The graph connects this title to its institution, scheme, topic and ten similar projects."
          : "This method uses project features without graph message passing."
    return (
      methods() +
      `<section class="card prediction">
       ${cap("PIMNAS qualification", chip(source), esc(a.input.title))}
       <div class="readout"><div class="predhero"><small>${esc(m.Model)}</small><strong>${pct(r.prob, 2)}</strong><span>Estimated probability if funded</span></div>
       <div class="standing"><div class="place"><div><small>Global rank</small><b>#${num(r.rank)} <small>/ ${num(a.cohort)}</small></b></div><div><small>Percentile</small><b>${dec(r.percentile * 100, 1)}</b></div><div><small>Score</small><b>${dec(r.score, 3)}</b></div></div>
       <div class="rankline" role="img" aria-label="Rank ${r.rank} of ${a.cohort}. Budget ${s.k}"><i style="width:${(100 * s.k) / a.cohort}%"></i><b style="left:${100 * (1 - r.percentile)}%"></b></div>
       <div class="rankcaption"><b>${inside ? "Inside" : "Outside"} Top ${num(s.k)}</b><span>${inside ? num(s.k - r.rank) + " places above cutoff" : num(r.rank - s.k) + " places below cutoff"}</span></div></div></div>
       <p>${message} ${caption} ${r.ties > 1 ? num(r.ties) + " projects share this score. A deterministic tie-break sets their order." : ""}</p>
       <p>Conditional on PKM funding. This estimate cannot predict who receives funding or guarantee a place at PIMNAS.</p>
       <div class="actions">${button("compare", "Compare " + M.length + " methods", "layers-3")}${button("scoresCSV", "Export scores", "download")}${archived ? `<button class="btn" data-project="${a.archive}">Open project</button>` : ""}</div>
    </section>`
    )
  }
  function compareMethods() {
    modal(
      "Compare methods",
      `<p>${esc(answer.input.title)}</p><p>Select a method to see its results. The review budget is ${num(s.k)}.</p>` +
        table(
          ["Method", "Rank", "Probability", "Percentile", "Top " + s.k],
          comparison(answer).map((r, i) =>
            tr(
              [
                `<button class="link" data-choose="${i}">${esc(r.Model)}</button>`,
                "#" + r.Rank,
                pct(r.Probability, 2),
                dec(r.Percentile * 100, 1),
                r.Selected ? "Yes" : "No",
              ],
              i === s.model ? "winner" : "",
            ),
          ),
        ),
    )
  }
  function neighborhood(a) {
    const graph = M[s.model].Family === "GNN"
    return `<section class="card neighborhood">${cap(graph ? "Graph neighborhood" : "Similar projects in 2026", chip("Topic " + a.topic), graph ? "Select a neighboring project to inspect its archived scores." : "Context for comparison. This method does not run graph message passing.")}
       <div class="relations"><div>${icon("landmark")}<span>${esc(a.input.institution)}</span></div><div>${icon("layers-3")}<span>${a.input.scheme}</span></div><div>${icon("network")}<span>10 similar titles</span></div></div>
       <div class="peergrid">${a.peers.map((j, k) => `<button data-project="${j}" data-tip="${esc(P[j].funding_title)}"><small>${P[j].scheme} · ${P[j].project_id.slice(-4)}</small><b>${dec(a.peer_sim[k], 3)}</b><span style="width:${100 * Math.max(0, a.peer_sim[k])}%"></span></button>`).join("")}</div>
       <p>Cosine similarity to the query title. These values measure text similarity, not feature importance.</p>
    </section>`
  }
  function title() {
    const f = s.form
    return (
      heading("Estimate PIMNAS qualification for a funded project and compare all 17 methods.") +
      (!answer || answer.error ? methods() : "") +
      `<section class="card">${cap("Proposal details", chip("Indonesia · PKM"))}
 <div class="samples">${D.examples.map((e, i) => `<button data-example="${i}">${esc(e.label.split(" (Test)")[0])}</button>`).join("")}</div>
 <form id="titleform">${field("Proposal title", `<textarea name="title" rows="3" maxlength="800" required>${esc(f.title)}</textarea>`)}
 <div class="controls">${field("PKM scheme", select("chosenScheme", D.schemes, "PKM scheme", f.scheme))}${field("Institution", `<input name="institution" aria-label="Institution" required list="schools" value="${esc(f.institution)}"><datalist id="schools">${[D.cold, ...D.institutions].map((x) => `<option value="${esc(x)}"></option>`).join("")}</datalist>`)}
 <button class="btn primary" type="submit" ${waiting ? "disabled" : ""}>${icon("scan-text")} ${waiting ? "Analyzing…" : "Evaluate title"}</button></div>
 <p id="tip" role="status">${waiting ? "Evaluating all methods. The first run loads the saved models." : esc(D.descriptions[f.scheme])}</p></form></section>
 <div id="diagnosis">${diagnosis()}</div>`
    )
  }
  function diagnosis() {
    const a = answer
    if (waiting) return '<div class="working" role="status">Scoring the cohort…</div>'
    if (!a)
      return note(
        "A new title joins the 2026 cohort for a simulation. Matching the original title, scheme and institution retrieves its archived results.",
      )
    if (a.error) return note(esc(a.error))
    const list = s.match === "All schemes" ? a.all_neighbors : a.same_neighbors
    return (
      resultPanel(a) +
      neighborhood(a) +
      `
 <div class="grid"><section class="card">${cap("Scheme similarity", chip(a.input.scheme + " · #" + a.rank), "Cosine similarity to 2022–2025 scheme centroids")}${bars(
   a.schemes.map(([k, x]) => [k, x]),
   (x) => dec(x, 3),
 )}<p>${a.rank > 2 ? "Check whether the deliverable distinguishes this proposal from " + a.schemes[0][0] + ". " : ""}${esc(D.descriptions[a.input.scheme])}</p>
 <p>This title has ${a.input.title.split(/\s+/).length} words. The middle half of historical finalist titles contain ${a.lengths[0]}–${a.lengths[2]} words. The median is ${a.lengths[1]}.</p></section>
 <section class="card">${cap("Domain and method evidence")}${Object.entries(a.tags)
   .map(
     ([key, entries]) =>
       `<h3>${key}</h3>${entries.length ? entries.map(([name, terms]) => `<p>${chip(name)} ${esc(terms.join(", "))}</p>`).join("") : "<p>No explicit match. Consider naming the " + key.toLowerCase() + " in your title.</p>"}`,
   )
   .join("")}
 <h3>Closest topic · ${a.topic}</h3><p>${esc(D.topics.find((t) => t.Group === a.topic)["Selected keywords"])} · margin ${dec(a.margin, 3)}</p>
 <h3>Priority theme</h3><p>${esc(a.theme)} · cosine ${dec(a.theme_sim, 3)}</p><p>General PIMNAS theme · cosine ${dec(a.general, 3)}</p></section></div>
 <details class="card"><summary>Institution, scheme and historical wording</summary><p>${esc(a.input.institution)} · ${a.history ? a.history.sum + " finalists among " + a.history.size + " projects before " + Y : "No prior history. The pooled rate is used."}</p><p>${a.input.scheme} · ${a.stats.sum} finalists among ${a.stats.size} projects across all cohorts.</p><p>Descriptive keyword log odds · ${a.words.map((w) => esc(w.word) + " (" + signed(dec(w.log_odds, 2)) + ")").join(", ") || "No terms above the absolute 0.35 cutoff."}</p></details>
 <section class="card">${cap("Similar funded titles", segment("match", ["All schemes", "Same scheme"]), list.reduce((n, r) => n + r.pimnas_qualified, 0) + " of " + list.length + " neighbors qualified.")}
 ${table(
   ["Year", "Scheme", "Title", "Institution", "Cosine", "Outcome"],
   list.map((r) =>
     tr([
       r.year,
       r.scheme,
       esc(r.funding_title),
       esc(r.institution_name),
       dec(r.similarity, 3),
       r.pimnas_qualified ? "Finalist" : "Funded only",
     ]),
   ),
 )}</section>`
    )
  }

  // detail dialogs

  function modal(title, body) {
    const dlg = $("dialog")
    dlg.innerHTML = `<div class="cap"><h2>${esc(title)}</h2>${button("close", "Close", "x", "round")}</div>${body}`
    if (!dlg.open) dlg.showModal()
    dlg.scrollTop = 0
  }
  function project(i) {
    const p = P[i]
    modal(
      p.project_id,
      `<h3>${esc(p.funding_title)}</h3><p>${esc(p.Institution)} · ${p.scheme} · ${p.pimnas_qualified ? "PIMNAS finalist" : "Funded only"}</p>
 ${table(
   ["Project profile", "Recorded evidence"],
   [
     "Topic",
     "Low topic margin",
     "Review",
     "Suggested domains",
     "Suggested methods",
     "Additional tags",
     "Priority theme",
     "Theme evidence",
     "Scheme candidates",
     "Scheme flag",
   ].map((k) => tr([k, esc(p[k] ?? "—")])),
 )}
 <h3>Predictions · ${Y}</h3>${table(
   ["Model", "Rank", "Score", "Probability"],
   M.map((m, j) =>
     tr(
       [esc(m.Model), D.order[j].indexOf(i) + 1, dec(D.score[j][i]), pct(D.prob[j][i], 2)],
       j === s.model ? "winner" : "",
     ),
   ),
 )}<div class="actions"><button class="btn primary" data-graph-project="${i}">${icon("waypoints")} Explore graph</button><button class="btn" data-use="${i}">Open in title evaluator ${icon("arrow-right")}</button></div>`,
    )
  }
  const explanations = {
    GCN: "Aggregates features through the normalized adjacency matrix shared by all node types.",
    GraphSAGE:
      "Combines each node’s own representation with a separately transformed neighborhood aggregate.",
    "GCN–GraphSAGE": "Uses graph convolution in the first layer, followed by GraphSAGE aggregation.",
    "R-GCN":
      "Learns separate transformations for each relation, including institutional links and title similarity.",
    HGT: "Uses attention conditioned on node and relation types to weight messages from neighboring nodes.",
    XGBoost: "Builds boosted decision trees from tabular project features.",
    "Context MLP": "Uses feed-forward layers on project and context features without graph message passing.",
    "Logistic regression": "Combines project features linearly to estimate the log odds of qualification.",
    "Campus history": "Ranks projects using the prior PIMNAS record of the submitting institution.",
  }
  function detail(i) {
    const m = M[i],
      parts = [m.Base, m.Partner].filter((k) => k && k !== "—")
    const overview =
      parts.map((k) => "<p><b>" + esc(k) + "</b> · " + esc(explanations[k]) + "</p>").join("") +
      (parts.length === 2
        ? note(
            "The two scores are standardized separately and combined with weights of " +
              pct(1 - m["Partner weight"], 0) +
              " and " +
              pct(m["Partner weight"], 0) +
              ".",
          )
        : "")
    modal(
      m.Model,
      `<p>${m.Family} · #${m.Rank} by average precision · ${Y} cohort</p>${overview}<div class="actions">${button("selectModel", "Simulate review queue", "clipboard-list", "btn primary")}<button class="btn" data-evaluate-with="${i}">Evaluate a title</button></div>
 ${table(
   ["Measure", "Result"],
   Object.entries(m)
     .filter(([k]) => !["Model", "Family", "Rank"].includes(k))
     .map(([k, v]) =>
       tr([label(k), v === null ? "—" : typeof v === "number" && !Number.isInteger(v) ? dec(v, 6) : esc(v)]),
     ),
 )}`,
    )
    $('[data-act="selectModel"]').dataset.m = i
  }
  function globalSearch() {
    modal(
      "Search " + Y + " projects",
      searchBox("global", "Title, institution, field or project ID") + '<div id="results"></div>',
    )
    $('[data-search="global"]').focus()
    find("")
  }
  function find(term) {
    const ids = D.order[s.model].filter((i) =>
      [P[i].project_id, P[i].funding_title, P[i].Institution, P[i].Domains, P[i].Methods, P[i].scheme]
        .join(" ")
        .toLowerCase()
        .includes(term.trim().toLowerCase()),
    )
    $("#results").innerHTML =
      `<p>${ids.length > 30 ? "First 30 of " : ""}${ids.length} matches · ranked by ${esc(M[s.model].Model)}</p>` +
      ids
        .slice(0, 30)
        .map(
          (i) =>
            `<button data-project="${i}" class="result"><small>${P[i].project_id} · ${esc(P[i].Institution)}</small>${esc(P[i].funding_title)}</button>`,
        )
        .join("")
  }
  function download(data, name) {
    if (!data.length) return
    function quote(v) {
      let val = String(v ?? "")
      if (typeof v === "string" && /^[=+@\-]/.test(val)) val = "'" + val
      return '"' + val.replaceAll('"', '""') + '"'
    }
    const csv =
      typeof data === "string"
        ? data
        : [Object.keys(data[0]), ...data.map((r) => Object.values(r))]
            .map((row) => row.map(quote).join(","))
            .join("\r\n")
    const el = document.createElement("a")
    el.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8;" }))
    el.download = "PKMGraph_" + name + ".csv"
    el.click()
    setTimeout(() => URL.revokeObjectURL(el.href), 2000)
  }

  // pimnas network

  function network() {
    const controls = D.schemes.map((name, i) => {
      const item = D.plan.find((row) => row.scheme === name)
      const desc = esc(`${name} · ${Y} · ${item.Observed} finalists from ${item.Projects} projects`)
      return `<button data-scheme="${i}" aria-label="${desc}" data-tip="${desc}"></button>`
    })
    return `<canvas class="particles" aria-hidden="true"></canvas><div class="scheme-graph" role="group" aria-label="PIMNAS and eight PKM schemes"><canvas aria-hidden="true"></canvas><button data-go="method" aria-label="PIMNAS methodology" data-tip="Explore the methodology"></button>${controls.join("")}</div>`
  }

  function atmosphere() {
    const stage = $(".scheme-graph")
    if (!stage) return
    const buttons = $$(".scheme-graph button"),
      canvas = stage.querySelector("canvas"),
      dust = $(".particles")
    const ctx = canvas.getContext("2d"),
      sky = dust.getContext("2d"),
      hero = $(".hero")
    const colors = [
      ["#3369a9", "#1d4b88", "#10396e", "#0c2d58"],
      ["#d1e7fe", "#b5d4f9", "#97bfed", "#89b1e1"],
      ["#78aae9", "#568bce", "#3d70b5", "#3167ae"],
      ["#ffffff", "#f0f7ff", "#dceafe", "#cbdff8"],
      ["#ffe49d", "#ffd265", "#f6b841", "#eba534"],
    ]
    const coords = [
      [0, 0, 0, 53, 0],
      [-142, -38, -39, 25, 1],
      [-60, -92, 15, 23, 1],
      [51, -85, -41, 23, 1],
      [147, -54, 17, 21, 1],
      [141, 39, -24, 27, 1],
      [59, 85, 39, 27, 1],
      [-53, 93, -12, 23, 1],
      [-144, 46, 25, 25, 1],
      [-189, -4, 15, 10, 3],
      [-179, -75, 18, 8, 4],
      [-119, -96, -19, 10, 3],
      [-94, 7, 48, 13, 1],
      [1, -119, -21, 9, 2],
      [96, -21, 44, 11, 3],
      [111, -109, 16, 10, 4],
      [198, 0, -10, 12, 2],
      [190, 72, 14, 11, 3],
      [132, 102, -14, 8, 4],
      [-8, 63, 61, 9, 3],
      [-109, 112, -8, 9, 4],
      [-198, 72, -26, 8, 1],
      [10, -67, 68, 9, 2],
      [-94, 56, -57, 10, 3],
    ]
    const links = [
      [1, 9],
      [1, 10],
      [1, 11],
      [2, 11],
      [2, 12],
      [1, 12],
      [8, 12],
      [9, 10],
      [10, 11],
      [9, 8],
      [9, 21],
      [8, 21],
      [8, 20],
      [7, 20],
      [7, 19],
      [19, 6],
      [2, 13],
      [3, 13],
      [3, 14],
      [4, 14],
      [5, 14],
      [3, 15],
      [4, 15],
      [4, 16],
      [5, 16],
      [16, 17],
      [5, 17],
      [5, 18],
      [6, 18],
      [17, 18],
      [22, 2],
      [22, 3],
      [8, 23],
      [23, 7],
      [23, 1],
    ]
    for (let i = 1; i <= 8; i++) {
      links.push([0, i], [i, 1 + (i % 8)])
    }
    const cup = new Path2D(
      "M-12 -13H12V-7C12 3 6 8 0 8C-6 8 -12 3 -12 -7ZM-12 -10H-19C-19 -2 -16 1 -10 2M12 -10H19C19 -2 16 1 10 2M0 8V15M-7 16H7",
    )
    const motes = Array.from({ length: 41 }, (_, i) => [
      0.319 + (0.51 * ((i * 61) % 109)) / 109,
      0.03 + (0.94 * ((i * 23) % 83)) / 83,
      1 + (i % 3) * 0.52,
    ])
    let raf,
      width,
      height,
      scale,
      dx = 0,
      dy = 0,
      rx = 0,
      ry = 0,
      visible = true,
      prev = -100,
      elapsed = 0
    function size(c, context, ratio) {
      c.width = Math.round(c.clientWidth * ratio)
      c.height = Math.round(c.clientHeight * ratio)
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
    }
    function resize() {
      width = canvas.clientWidth
      height = canvas.clientHeight
      scale = Math.min(width / 464, height / 296)
      size(canvas, ctx, Math.min(3, Math.max(2, window.devicePixelRatio)))
      size(dust, sky, Math.min(2, window.devicePixelRatio))
      draw()
    }
    const sprites = new Map()
    function sphere({ x, y, r, id, kind }) {
      const key = id + "-" + (scale < 0.58 ? "small" : scale <= 0.63 ? "medium" : "large")
      if (!sprites.has(key)) {
        const tile = document.createElement("canvas")
        const radius = coords[id][3]
        tile.width = tile.height = radius * 12
        const context = tile.getContext("2d")
        context.translate(tile.width / 2, tile.height / 2)
        context.scale(3, 3)
        shade(context, radius, id, kind)
        sprites.set(key, tile)
      }
      ctx.drawImage(sprites.get(key), x - 2 * r, y - 2 * r, 4 * r, 4 * r)
    }
    function shade(ctx, r, id, kind) {
      ctx.save()
      ctx.beginPath()
      ctx.arc(0, 0, r, 0, Math.PI * 2)
      const paint = ctx.createRadialGradient(-0.42 * r, -0.58 * r, 0, 0, 0, r * 1.14)
      const stops = [0, 0.45, 0.78, 1]
      colors[kind].forEach((color, i) => paint.addColorStop(stops[i], color))
      ctx.fillStyle = paint
      ctx.fill()
      ctx.fillStyle = id === 0 ? "#fff" : "#0b2953"
      ctx.textAlign = "center"
      ctx.textBaseline = "middle"
      if (id === 0) {
        ctx.save()
        ctx.translate(0, scale < 0.58 ? 0 : -9)
        if (scale < 0.58) ctx.scale(1.52, 1.52)
        ctx.lineJoin = ctx.lineCap = "round"
        ctx.strokeStyle = "#ffcf58"
        ctx.lineWidth = 3
        ctx.stroke(cup)
        ctx.restore()
        if (scale >= 0.58) {
          ctx.font = 'bold 15px "Atkinson Hyperlegible", sans-serif'
          ctx.fillText("PIMNAS", 0, 19)
        }
      } else if (id <= 8 && scale > 0.63) {
        ctx.font = 'bold 14px "Atkinson Hyperlegible", sans-serif'
        ctx.fillText(D.schemes[id - 1].slice(4), 0, 1)
      }
      ctx.restore()
    }
    function wire(p, q) {
      const strong = p.id === 0
      ctx.beginPath()
      ctx.moveTo(p.x, p.y)
      ctx.lineTo(q.x, q.y)
      ctx.strokeStyle = strong ? "#608fc9" : "#86aedeaf"
      ctx.lineWidth = strong ? 2.6 : 1.35
      ctx.stroke()
    }
    function particles(t) {
      const w = dust.clientWidth,
        h = dust.clientHeight
      sky.clearRect(0, 0, w, h)
      const pts = motes
        .slice(0, w < 700 ? 12 : 34)
        .map(([x, y, r], i) => [x * w + Math.cos(t * 0.33 + i) * 12, y * h + Math.sin(t * 0.4 + i) * 9, r])
      pts.forEach(([x, y, r], i) => {
        for (let j = 0; j < i; j++) {
          const [a, b] = pts[j],
            d = Math.hypot(x - a, y - b)
          if (d < Math.min(119, w * 0.16)) {
            sky.strokeStyle = "rgba(82,133,203," + 0.24 * (1 - d / 119) + ")"
            sky.beginPath()
            sky.moveTo(x, y)
            sky.lineTo(a, b)
            sky.stroke()
          }
        }
        sky.fillStyle = i % 3 ? "#ffffffc9" : "#547fbb73"
        sky.beginPath()
        sky.arc(x, y, r, 0, Math.PI * 2)
        sky.fill()
      })
    }
    function draw() {
      if (!scale) return
      const t = elapsed / 1000
      particles(t)
      ctx.clearRect(0, 0, width, height)
      ctx.save()
      ctx.translate(width / 2, height / 2)
      ctx.scale(scale, scale)
      const a = 0.117 * Math.sin(t * 0.54) + rx,
        b = 0.092 * Math.sin(t * 0.68) + ry
      const pts = coords.map(([u, v, w, r, kind], id) => {
        const x = u * Math.cos(a) - w * Math.sin(a),
          depth = w * Math.cos(a) + u * Math.sin(a)
        const y = v * Math.cos(b) - depth * Math.sin(b),
          z = depth * Math.cos(b) + v * Math.sin(b)
        const k = 800 / (800 - z)
        return { x: x * k, y: y * k, z, r: r * k, id, kind }
      })
      for (const [i, j] of links) wire(pts[i], pts[j])
      pts
        .slice()
        .sort((p, q) => p.z - q.z)
        .forEach(sphere)
      ctx.restore()
      buttons.forEach((btn, i) => {
        const { x, y, r } = pts[i],
          d = Math.max(24, r * scale * 2)
        btn.style.width = btn.style.height = d + "px"
        btn.style.transform = `translate(${width / 2 + x * scale - d / 2}px,${height / 2 + y * scale - d / 2}px)`
      })
    }
    function tick(time) {
      if (!visible || !s.motion) return
      raf = requestAnimationFrame(tick)
      if (time - prev < 1000 / 62) return
      elapsed += Math.min(48, time - prev)
      prev = time
      rx += (dx - rx) * 0.105
      ry += (dy - ry) * 0.105
      draw()
    }
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      cancelAnimationFrame(raf)
      if (visible && s.motion) raf = requestAnimationFrame(tick)
    })
    const resizeObserver = new ResizeObserver(resize)
    resizeObserver.observe(stage)
    resizeObserver.observe(hero)
    observer.observe(hero)
    hero.onpointermove = (e) => {
      if (e.pointerType === "touch") return
      const r = stage.getBoundingClientRect()
      dx = Math.max(-0.16, Math.min(0.16, ((e.clientX - r.left) / r.width - 0.5) * 0.36))
      dy = Math.max(-0.12, Math.min(0.12, ((e.clientY - r.top) / r.height - 0.5) * 0.25))
    }
    hero.onpointerleave = () => {
      dx = 0
      dy = 0
    }
    resize()
    document.fonts.ready.then(() => {
      sprites.clear()
      if (stage.isConnected) draw()
    })
    dispose = () => {
      cancelAnimationFrame(raf)
      observer.disconnect()
      resizeObserver.disconnect()
      hero.onpointermove = null
      hero.onpointerleave = null
    }
  }

  // dashboard actions

  const annualNetworks = new Map()
  const requestNetwork = (year) => bridge.setTriggerValue("graph", { year, id: Date.now() })
  const explorer = createGraphExplorer({
    root,
    D,
    s,
    esc,
    num,
    dec,
    pct,
    icon,
    heading,
    modelPicker,
    request: requestNetwork,
    cache: annualNetworks,
    openProject: project,
    download,
  })
  const ena = createENA({
    root, D, s, esc, num, pct, dec, icon, table, tr, cap, chip,
    note, tiles, button, select, download, change, cache: annualNetworks, request: requestNetwork,
    openGraph: (year,i) => {
      if(i == null) explorer.resetYear(year)
      else explorer.jump(i,year)
      go("graph")
    },
  })
  const readers = { graph: explorer.page, home, eda, models, method, plan, queue, routing, title }
  let timer, trendTimer
  function setTrend(value, scroll = false) {
    s.trend = value
    const current = $(".annual")
    clearTimeout(trendTimer)
    const refresh = () => {
      if (!current.isConnected) return
      const target = $(".plot")
      const template = document.createElement("template")
      template.innerHTML = annual()
      target.replaceChildren(...template.content.querySelector(".plot").childNodes)
      target.classList.remove("switching")
      $("[data-set=trend]").value = value
      if (scroll) current.scrollIntoView({ block: "nearest", behavior: s.motion ? "smooth" : "instant" })
    }
    if (!s.motion) return refresh()
    $(".plot").classList.add("switching")
    trendTimer = setTimeout(refresh, 150)
  }
  function paint(go = false) {
    clearTimeout(timer)
    dispose()
    root.classList.toggle("still", !s.motion)
    root.innerHTML =
      nav() +
      `<main>${readers[s.page]()}<footer>PKMGraph <span>·</span> Funded PKM projects, ${A[0].Year}–${Y}</footer></main><dialog aria-label="Details"></dialog><div class="tooltip" role="tooltip"></div>`
    listing()
    if (s.page === "graph") dispose = explorer.mount()
    else if (s.page === "eda" && s.dataMode !== "Cohorts") dispose = ena.mount()
    else atmosphere()
    if (go) root.scrollIntoView({ block: "start", behavior: "instant" })
  }
  function change(go = false) {
    clearTimeout(timer)
    if (!s.motion) {
      paint(go)
      return
    }
    $("main").classList.add("leave")
    timer = setTimeout(() => paint(go), 130)
  }
  function go(page) {
    if ($("dialog")?.open) $("dialog").close()
    s.offset = 0
    s.filter = ""
    s.scheme = "All schemes"
    s.flag = false
    s.review = "All evidence"
    s.scope = "All projects"
    s.view = "Selected projects"
    s.page = page
    change(true)
  }
  function saveForm() {
    const f = $("#titleform")
    if (f)
      s.form = {
        title: f.elements.title.value,
        scheme: $('[data-set="chosenScheme"]').value,
        institution: f.elements.institution.value,
      }
  }
  root.onclick = (e) => {
    const b = e.target.closest("button,dialog")
    if (!b) return
    if (b.tagName === "DIALOG") {
      const r = b.getBoundingClientRect()
      if (
        e.target === b &&
        (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
      )
        b.close()
      return
    }
    const d = b.dataset,
      act = d.act
    if (ena.click(d)) return
    if (act === "compare") return compareMethods()
    if (act === "scoresCSV") return download(comparison(answer), "title_scores")
    if (d.choose != null) {
      s.model = +d.choose
      $("dialog").close()
      change()
      return
    }
    if (d.evaluateWith != null) {
      s.model = +d.evaluateWith
      go("title")
      return
    }
    if (d.graphProject != null) {
      explorer.jump(+d.graphProject)
      go("graph")
      return
    }
    if (d.go) {
      if (b.closest(".dark") && d.go === "queue") {
        s.strategy = "Global ranking"
      }
      if (b.matches(".leader")) {
        s.family = "All"
        s.metric = "AP"
      }
      go(d.go)
      return
    }
    if (d.trend) return setTrend(d.trend, true)
    if (d.detail != null) return detail(+d.detail)
    if (d.project != null) return project(+d.project)
    if (d.scheme != null) {
      const key = D.schemes[d.scheme]
      modal(
        key,
        `<p>${esc(D.descriptions[key])}</p>` +
          table(
            ["Year", "Projects", "Finalists", "Rate"],
            D.cohorts.slice(1).map((c) => {
              let r = c.schemes.find((x) => x.scheme === key)
              return tr([c.year, r?.size || 0, r?.sum || 0, r ? pct(r.mean) : "—"])
            }),
          ) +
          `<button class="btn primary" data-portfolio="${key}">Browse ${Y} projects ${icon("arrow-right")}</button>`,
      )
      return
    }
    if (d.portfolio) {
      go("routing")
      s.scheme = d.portfolio
      if (!s.motion) paint()
      setTimeout(() => $("#portfolio")?.scrollIntoView({ behavior: s.motion ? "smooth" : "instant" }), 165)
      return
    }
    if (d.node) {
      modal(
        d.node + " relations",
        table(
          ["From", "Relation", "To", "Edges"],
          D.graph
            .filter((r) => r.Source === d.node || r.Target === d.node)
            .map((r) => tr([r.Source, r.Relation, r.Target, num(r.Edges)])),
        ),
      )
      return
    }
    if (d.scenario != null) {
      Object.assign(s, { strategy: "Minimum campuses", minimum: +d.scenario })
      go("queue")
      return
    }
    if (d.tag != null) {
      s.filter = D.demand[d.tag].Area
      s.review = "All evidence"
      s.scheme = "All schemes"
      s.flag = false
      s.offset = 0
      paint()
      $("#portfolio").scrollIntoView({ behavior: s.motion ? "smooth" : "instant" })
      return
    }
    if (d.example != null || d.use != null) {
      const p = P[d.use]
      s.form = p
        ? {
            title: p.funding_title,
            scheme: p.scheme,
            institution: D.institutions.includes(p.Institution) ? p.Institution : D.cold,
          }
        : D.examples[+d.example]
      id = ""
      waiting = false
      answer = null
      s.match = "All schemes"
      if (p) go("title")
      else paint()
      return
    }
    if (d.pick) {
      if (d.pick === "dataMode" && s.dataMode === d.value) return
      s[d.pick] = d.pick === "year" ? +d.value : d.value
      s.offset = 0
      change()
      return
    }
    if (act === "motion") {
      s.motion = !s.motion
      paint()
    }
    if (act === "search") globalSearch()
    if (act === "help")
      modal(
        "Dashboard guide",
        `<p>Explore funded projects from ${A[0].Year} to ${Y}. Select any project to compare its rank across all ${M.length} models.</p><div class="guidelist">${Object.entries(
          pages,
        )
          .map(([k, [n, t]]) => `<button data-go="${k}">${icon(n)}${t}</button>`)
          .join(
            "",
          )}</div><p>AP summarizes ranking quality across thresholds. Precision measures the finalist share among reviewed projects. Recall measures the share of all finalists reached.</p><p>Ctrl K opens project search. Escape closes a dialog.</p>${button("motion", s.motion ? "Pause motion" : "Enable motion", s.motion ? "pause" : "play")}`,
      )
    if (act === "close") $("dialog").close()
    if (act === "selectModel") {
      s.model = +d.m
      s.strategy = "Global ranking"
      go("queue")
    }
    if (act === "resultsCSV") download(D.allResults, "final_results")
    if (act === "planCSV") download(projections(), "scheme_planning")
    if (act === "listCSV" || act === "campusCSV") download(exportRows, s.page)
    if (act === "next" || act === "back") {
      s.offset += act === "next" ? pageSize : -pageSize
      listing()
      $("#listing").scrollIntoView({ block: "start", behavior: s.motion ? "smooth" : "instant" })
    }
  }
  root.oninput = (e) => {
    const el = e.target,
      key = el.dataset.search
    if (el.id === "enaFind") return ena.search(el.value)
    if (key === "global") return find(el.value)
    if (key) {
      s[key] = el.value
      s.offset = 0
      listing()
      return
    }
    if (el.id === "budget" || el.dataset.budget) {
      s.k = +el.value
      el.style.setProperty("--progress", (s.k / N) * 100 + "%")
      if (el.id === "budget") {
        $("#kVal").textContent = "Top " + s.k
        const { hits, precision, recall } = reviewStats()
        $(".arc").setAttribute("stroke-dashoffset", 100 - precision * 100)
        $(".ring strong").textContent = pct(precision)
        $(".matched").innerHTML = `${num(hits)} <small>/ ${num(s.k)}</small>`
        $(".recall").textContent = pct(recall)
      } else {
        $("[data-set=k]").value = s.k
        const min = $("[data-set=minimum]")
        if (min) {
          min.max = Math.min(s.k, D.cohorts.at(-1).campuses)
          min.value = Math.min(+min.max, s.minimum)
        }
        $("#summary").innerHTML = summary()
        s.offset = 0
        listing()
      }
    }
    if (el.closest("form")) {
      saveForm()
      if (answer) {
        answer = null
        $("#diagnosis").innerHTML = diagnosis()
        if (!$(".modelbar")) $("#titleform").closest(".card").insertAdjacentHTML("beforebegin", methods())
      }
    }
  }
  root.onchange = (e) => {
    const el = e.target,
      k = el.dataset.set
    if (!k) return
    if (ena.input(k, el.value)) return
    if (k === "trend") return setTrend(el.value)
    if (k === "chosenScheme") {
      saveForm()
      answer = null
      $("#diagnosis").innerHTML = diagnosis()
      if (!$(".modelbar")) $("#titleform").closest(".card").insertAdjacentHTML("beforebegin", methods())
      $("#tip").textContent = D.descriptions[s.form.scheme]
      return
    }
    s[k] =
      el.type === "checkbox"
        ? el.checked
        : el.type === "number"
          ? Math.min(+el.max, Math.max(+el.min, Math.round(+el.value)))
          : k === "model"
            ? +el.value
            : el.value
    s.offset = 0
    change()
  }
  root.onsubmit = (e) => {
    e.preventDefault()
    saveForm()
    if (waiting) return
    if (![D.cold, ...D.institutions].includes(s.form.institution)) {
      $("#tip").textContent = "Choose an institution from the suggestions or select Other / New Institution."
      return
    }
    waiting = true
    answer = null
    id = Date.now().toString()
    s.match = "All schemes"
    paint()
    bridge.setTriggerValue("evaluate", { ...s.form, id })
  }
  function tooltip(e) {
    const item = e.target.closest("[data-tip]"),
      tip = $(".tooltip")
    if (!tip) return
    if (!item) {
      tip.hidden = true
      return
    }
    const rect = item.getBoundingClientRect()
    tip.textContent = item.dataset.tip
    tip.hidden = false
    tip.style.left =
      Math.max(
        5,
        Math.min(
          innerWidth - tip.offsetWidth - 8,
          (e.clientX || rect.x + rect.width / 2) - tip.offsetWidth / 2,
        ),
      ) + "px"
    tip.style.top = Math.max(8, (e.clientY || rect.y) - tip.offsetHeight - 12) + "px"
  }
  root.onpointermove = tooltip
  root.onfocusin = tooltip
  root.onpointerleave = root.onfocusout = () => {
    if ($(".tooltip")) $(".tooltip").hidden = true
  }
  function shortcuts(e) {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault()
      globalSearch()
    }
  }
  document.addEventListener("keydown", shortcuts)
  root._update = (c) => {
    bridge = c
    if (c.data.graph) {
      const g = c.data.graph
      if (!g.error) {
        const a = g.years[g.year]
        const stats = { ...D.networks[g.year], counts: a.counts }
        stats.projects = g.positions.map((r,i) =>
          [a.ids[i],a.titles[i],a.scheme[i],...r.slice(0,6),a.actual[i],...r.slice(6),a.topic[i]])
        delete g.positions
        g.analysis = stats
        annualNetworks.set(g.year,g)
      }
      explorer.receive(g)
      ena.receive(g)
    }
    const response = c.data.answer
    if (response?.id && response.id === id) {
      waiting = false
      answer =
        response.input &&
        ["title", "institution", "scheme"].some((key) => response.input[key] !== s.form[key].trim())
          ? null
          : response
      id = ""
      if (s.page === "title") {
        paint()
        if (answer)
          $("#diagnosis").scrollIntoView({ block: "start", behavior: s.motion ? "smooth" : "instant" })
      }
    }
  }
  root._cleanup = () => {
    clearTimeout(timer)
    clearTimeout(trendTimer)
    dispose()
    watcher.disconnect()
    document.removeEventListener("keydown", shortcuts)
  }
  const watcher = new MutationObserver(() => {
    if (!root.isConnected) root._cleanup()
  })
  watcher.observe(document.body, { subtree: true, childList: true })
  paint()
}
