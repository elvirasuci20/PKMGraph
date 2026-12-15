function createENA({
  root,
  D,
  s,
  esc,
  num,
  pct,
  dec,
  icon,
  table,
  tr,
  cap,
  chip,
  note,
  tiles,
  button,
  select,
  download,
  change,
  openGraph,
  cache,
  request,
}) {
  const $ = (q) => root.querySelector(q)
  const measures = ["Degree", "Closeness", "Betweenness", "Clustering", "Selections"]
  const labels = [
    "Project → institution",
    "Institution → project",
    "Project → scheme",
    "Scheme → project",
    "Project → topic",
    "Topic → project",
    "Similar title → project",
  ]
  let year = D.year,
    chosen = 0,
    direction = "In-degree",
    panel = 0,
    group = 0,
    measure = 0,
    query = "",
    offset = 0
  let rows = [],
    pending = null,
    retryTimer
  const pagesize = 10
  const action = (what, i, label, cl = "link") =>
    `<button class="${cl}" data-en="${what}" data-i="${i}">${label}</button>`
  const reset = () => {
    query = ""
    group = 0
    offset = 0
  }
  const active = () => s.page === "eda" && s.dataMode !== "Cohorts"
  let comparison = []
  function page(index) {
    panel = index
    if (year !== s.year) {
      year = s.year
      reset()
    }
    return '<div class="ena" aria-live="polite"></div>'
  }
  function mount() {
    const host = $(".ena")
    if (!year) host.innerHTML = compareYears()
    else if (cache.has(year)) show(host, cache.get(year))
    else if (panel !== 2) host.innerHTML = [structure, similarity][panel](D.networks[year])
    else {
      host.innerHTML = `<section class="card enWait" role="status">${icon("network", 26)} Computing the ${year} network and shortest paths…</section>`
      if (pending !== year) {
        pending = year
        request(year)
        clearTimeout(retryTimer)
        retryTimer = setTimeout(() => {
          if (pending !== year) return
          pending = null
          const area = $(".ena")
          if (area && !cache.has(year))
            area.innerHTML =
              '<section class="card" role="status">Still waiting for the network. ' +
              action("retry", 0, "Retry") +
              "</section>"
        }, 35000)
      }
    }
    return () => {}
  }
  function receive(data) {
    if (data.year === pending) {
      pending = null
      clearTimeout(retryTimer)
    }
    if (active() && panel === 2 && data.year === year && $(".ena")) show($(".ena"), data)
  }
  function show(host, a) {
    if (a.error) {
      host.innerHTML = `<section class="card" role="alert">Network unavailable. ${esc(a.error)} ${action("retry", 0, "Retry")}</section>`
      return
    }
    a = a.analysis
    host.innerHTML = [structure, similarity, communities][panel](a)
    if (panel === 2) ranking()
  }

  function compareYears() {
    const years = Object.values(D.networks).sort((a, b) => a.year - b.year)
    const plots = [
      [
        "Institutional degree",
        "Median and maximum funded projects per institution are measured separately for each cohort.",
      ],
      [
        "Heterophily across cohorts",
        "Share of directed title links between projects with different actual outcomes.",
      ],
      [
        "Community structure",
        "Louvain groups are detected separately for each annual title network. Group IDs do not carry across years.",
      ],
    ]
    const [title, desc] = plots[panel]
    const columns = [
      ["Year", "Nodes", "Directed edges", "Institutions", "Median in", "P90 in", "Max in", "Title density"],
      ["Year", "Title edges", "Mean cosine", "Reciprocal", "Heterophily", "Global expected", "Within scheme"],
      [
        "Year",
        "Groups",
        "Modularity",
        "Clustering",
        "Weak components",
        "Strong components",
        "Largest strong",
      ],
    ][panel]
    const data = years.map((a) => {
      const r = a.relations[0],
        h = a.mixing
      return [
        [
          a.year,
          num(r.senders + r.receivers + a.relations[2].receivers + a.relations[4].receivers),
          num(a.relations.reduce((k, v) => k + v.edges, 0)),
          num(r.receivers),
          r.incoming.median,
          +r.incoming.p90.toFixed(2),
          num(r.incoming.peak),
          pct(a.relations[6].density, 2),
        ],
        [
          a.year,
          num(a.relations[6].edges),
          dec(a.meanCosine, 3),
          pct(a.reciprocity),
          pct(h.observed, 2),
          pct(h.globalRate, 2),
          pct(h.within, 2),
        ],
        [
          a.year,
          a.clusters.length,
          dec(a.modularity, 3),
          dec(a.meanCluster, 3),
          a.weak,
          a.strong,
          pct(a.largestStrong / r.senders),
        ],
      ][panel]
    })
    const values = years.map((a) => [a.relations[0].incoming.peak, a.mixing.observed, a.modularity][panel])
    const format = (v) => (panel === 0 ? num(v) : panel === 1 ? pct(v, 2) : dec(v, 3))
    const max = Math.max(1e-10, ...values)
    const chartColumn = [6, 4, 2][panel]
    comparison = data.map((row) => Object.fromEntries(columns.map((c, i) => [c, row[i]])))
    columns.splice(chartColumn, 1)
    data.forEach((row) => row.splice(chartColumn, 1))
    return `<section class="card enCompare">${cap(title, "", desc)}
 <div class="enAnnual">${values.map((v, i) => `<button data-pick="year" data-value="${years[i].year}" aria-label="Explore ${years[i].year}"><strong>${format(v)}</strong><i style="height:${(135 * v) / max}px"></i><span>${years[i].year}</span></button>`).join("")}</div>
 <p>${["Highest institution in-degree per year", "Observed heterophily", "Modularity of detected communities"][panel]} · Select a bar to inspect a single year.</p>
 </section>
 <section class="card">${cap("Annual comparison", button("enYears", "Export comparison", "download"))}
 ${table(
   columns,
   data.map((row) => tr(row)),
 )}
 <p>${["Each year is a separate graph. The two in-degree statistics refer to institutions. Title density excludes self-links.", "The last two columns show expected heterophily under label permutations across all projects or within each scheme.", "Components use directed title links. Clustering and modularity use unique undirected pairs."][panel]}</p></section>`
  }

  function structure(a) {
    const r = a.relations[chosen],
      incoming = direction === "In-degree",
      dist = incoming ? r.incoming : r.outgoing
    const nodes = incoming ? r.receivers : r.senders,
      type = (incoming ? r.target : r.source).toLowerCase()
    const text = incoming ? "Incoming links per " : "Outgoing links per "
    return `<div class="cap"><div class="controls">${select(
      "enRelation",
      labels.map((n, i) => [i, n]),
      "Relation",
      chosen,
    )}${select("enDirection", ["In-degree", "Out-degree"], "Degree direction", direction)}</div>${action("explore", 0, "Open Graph Explorer " + icon("arrow-up-right", 16))}</div>
 <div class="grid"><section class="card">${cap("Degree distribution", chip(num(nodes) + " nodes"), text + type + " · bars count nodes")}
 ${histogram(dist)}
 <div class="enStats">${[
   ["Median", num(dist.median)],
   ["90th percentile", num(+dist.p90.toFixed(2))],
   ["Maximum", num(dist.peak)],
 ]
   .map(([k, v]) => `<div><small>${k}</small><b>${v}</b></div>`)
   .join("")}</div>
 <p>${chosen === 6 ? (incoming ? "Every project receives links from its nearest titles." : "A higher out-degree means more projects selected this title as a neighbor.") : type === "project" ? "Each project has one membership of this type." : "Each link represents one project associated with " + (type === "institution" ? "an " : "a ") + type + "."}</p></section>
 ${concentration(dist.hist, nodes, r.edges)}
 </div>
 <section class="card enDensities">${cap("Density by relation", button("enRelations", "Export relations", "download"), "Membership pairs (↔) have equal density in both directions. Each row shows one direction. Title links exclude self-pairs.")}
 ${table(
   ["Relation", "Source nodes", "Target nodes", "Possible pairs", "Edges", "Density"],
   a.relations.flatMap((v, i) =>
     i % 2
       ? []
       : tr(
           [
             i === 6 ? labels[i] : labels[i].replace("→", "↔"),
             num(v.senders),
             num(v.receivers),
             num(v.senders * (v.receivers - Number(v.source === v.target))),
             num(v.edges),
             `<div class="enDensity"><span><i style="width:${100 * v.density}%"></i></span>${pct(v.density, 2)}</div>`,
           ],
           i === chosen - (chosen % 2) ? "enCurrent" : "",
         ),
   ),
 )}
 </section>`
  }
  function concentration(hist, n, edges) {
    let nodes = 0,
      count = 0,
      area = 0
    const points = [[0, 0]]
    for (const [d, freq] of hist) {
      area += freq * (2 * count + d * freq)
      nodes += freq
      count += d * freq
      points.push([nodes / n, count / edges])
    }
    const gini = Math.max(0, 1 - area / (n * edges))
    const coords = points.map(([x, y]) => [42 + x * 345, 154 - y * 146].join(",")).join(" ")
    const top = Math.ceil(n / 10)
    let remaining = top,
      share = 0
    for (const [d, freq] of hist.slice().reverse()) {
      const take = Math.min(remaining, freq)
      share += take * d
      remaining -= take
      if (!remaining) break
    }
    return `<section class="card">${cap("Link concentration", chip("Gini " + dec(gini, 3)), "Cumulative share of links, from lowest to highest degree")}
 <svg class="enCurve" viewBox="0 0 410 183" role="img" aria-label="Lorenz curve, Gini coefficient ${dec(gini, 3)}">
 ${[0, 0.25, 0.5, 0.75, 1].map((t) => `<path d="M42 ${154 - t * 146}H387" stroke="#e2ebf5"/><text x="35" text-anchor="end" y="${158 - t * 146}">${pct(t, 0)}</text><text x="${42 + t * 345}" text-anchor="middle" y="174">${pct(t, 0)}</text>`).join("")}
 <polygon fill="#dcecff" points="${coords} 387,154"/>
 <path d="M42 154L387 8" stroke="#889db9" stroke-width="1.6" stroke-dasharray="6 5"/>
 <polyline points="${coords}" stroke="#1e62af" stroke-linejoin="round" fill="none" stroke-width="3"/>
 </svg><div class="enLegend"><span>Share of nodes</span><span>Equal distribution</span></div>
 <p>${gini < 1e-10 ? "Every node has the same degree." : "The " + num(top) + " most connected " + (top === 1 ? "node holds " : "nodes hold ") + "<b>" + pct(share / edges) + "</b> of the links."}</p></section>`
  }

  function histogram(dist) {
    let start = 0,
      bins = []
    for (const end of [0, 1, 3, 7, 15, 31, 63, 127, 255, 511, 1023, 2047, 4095, 8191]) {
      const count = dist.hist.reduce((s, [d, n]) => s + (d >= start && d <= end ? n : 0), 0)
      bins.push([start === end ? String(end) : start + "–" + end, count])
      if (end >= dist.peak) break
      start = end + 1
    }
    if (dist.hist.length <= 6) bins = dist.hist
    else bins = bins.filter(([, n]) => n)
    const peak = Math.max(...bins.map((r) => r[1]))
    return `<div class="enHist">${bins.map(([k, v]) => `<div tabindex="0" data-tip="Degree ${k} · ${num(v)} nodes"><b>${num(v)}</b><i style="height:${v ? Math.max(2, (v / peak) * 86) : 0}px"></i><small>${k}</small></div>`).join("")}</div>`
  }
  function meter(name, value, fill = "#2667b2") {
    return `<div class="enMeter"><span>${name}</span><b>${pct(value, 2)}</b><div><i style="width:${value * 100}%;background:${fill}"></i></div></div>`
  }
  function similarity(a) {
    const m = a.mixing,
      diff = m.observed - m.within,
      k = a.similarity.length
    return (
      tiles([
        ["target", "Mean cosine", dec(a.meanCosine, 3)],
        ["network", "Reciprocal links", pct(a.reciprocity)],
        ["circle-check", "Homophily", pct(1 - m.observed)],
      ]) +
      `<div class="grid"><section class="card">${cap("Do similar titles share an outcome?", "", "Share of directed links joining different outcomes")}
 ${meter("Observed heterophily", m.observed)}${meter("Random labels · all projects", m.globalRate, "#8daed3")}${meter("Random labels · within each scheme", m.within, "#28948e")}
 ${note("Observed heterophily is <b>" + dec(Math.abs(diff) * 100, 2) + " percentage points " + (diff < 0 ? "below" : diff > 0 ? "above" : "from") + "</b> the within-scheme reference. These comparisons are descriptive.")}
 </section><section class="card">${cap("Similarity by neighbor rank", chip("k = " + k), "Average cosine similarity from closest to furthest")}
 <div class="enHist enCos">${a.similarity.map((v, i) => `<div tabindex="0" data-tip="Rank ${i + 1} · cosine ${dec(v, 4)}"><b>${dec(v, 2)}</b><i style="height:${Math.max(1, v * 195)}px"></i><small>${i + 1}</small></div>`).join("")}</div>
 <p>Every title receives ${k} links. A reciprocal link means each project appears in the other’s neighbor list.</p></section></div>
 <section class="card">${cap("Actual outcomes at both ends", button("enMix", "Export summary", "download"), "Official results for " + num(a.relations[6].edges) + " directed title links · " + year)}
 ${table(
   ["Neighbor → target", "Funded only", "Finalist", "All targets"],
   ["Funded only", "Finalist"].map((v, i) =>
     tr([v, num(m.pairs[2 * i]), num(m.pairs[2 * i + 1]), num(m.pairs[2 * i] + m.pairs[2 * i + 1])]),
   ),
 )} 
 <p>The off-diagonal cells contribute ${num(m.pairs[1] + m.pairs[2])} links to heterophily. These are actual outcomes, independent of the selected prediction model.</p>
 <details><summary>How the reference rates are calculated</summary><p>Both baselines use exact expectations over label permutations without replacement. The global reference preserves the cohort’s finalist count. The second preserves counts within each scheme, including when the two endpoints belong to different schemes. Labels are used only for retrospective analysis.</p></details></section>`
    )
  }

  function communities(a) {
    const n = a.counts.project,
      peak = a.clusters[0].size
    return (
      tiles([
        ["boxes", "Communities", a.clusters.length],
        ["network", "Modularity", dec(a.modularity, 3)],
        ["atom", "Mean clustering", dec(a.meanCluster, 3)],
        ["workflow", "Undirected pairs", num(a.undirected)],
      ]) +
      `<div class="grid"><section class="card">${cap("Community sizes", chip("Louvain"), "Select a group to filter the centrality table.")}
 <div class="enGroups">${a.clusters.map((r, i) => action("group", i + 1, `<span>C${i + 1}</span><span><i style="width:${(100 * r.size) / peak}%"></i></span><b>${num(r.size)}</b>`, group === i + 1 ? "enBar enChosen" : "enBar")).join("")}</div>
 <p>Groups are ordered by project count. Community IDs are local to each year and differ from the four topic labels.</p></section>
 <section class="card">${cap("Connected components", "", "Project network · title links only")}
 ${[
   ["Weak", a.weak, a.largest, "Direction ignored"],
   ["Strong", a.strong, a.largestStrong, "Mutually reachable along arrows"],
 ]
   .map(
     ([name, count, largest, desc]) =>
       `<div class="enComponent"><div><strong>${num(count)}</strong><div><b>${name} components</b><small>${desc}</small></div></div>${meter("Largest · " + num(largest) + " / " + num(n), largest / n)}</div>`,
   )
   .join("")}
 <p>Clustering measures how often two neighbors are linked. Each project contributes equally to the mean.</p></section></div>
 <section class="card enRank">${cap("Project centrality", button("enRows", "Export projects", "download"), "Select a project to open its neighborhood in Graph Explorer.")}
 <div class="controls">${select(
   "enMeasure",
   measures.map((v, i) => [i, "Rank by " + v.toLowerCase()]),
   "Centrality metric",
   measure,
 )}
 ${select("enGroup", [[0, "All communities"], ...a.clusters.map((v, i) => [i + 1, "C" + (i + 1) + " · " + v.size + " projects"])], "Community", group)}
 <label class="inputsearch">${icon("search", 17)}<input type="search" id="enaFind" aria-label="Find project" placeholder="Project ID, title or scheme" value="${esc(query)}"></label></div>
 <div id="enaRanks"></div>
 <details><summary>Network definitions and reproducibility</summary><p>Weak and strong components use the directed title network. Other structural measures use its unweighted undirected union, merging reciprocal pairs. Degree counts distinct neighbors. Selections count directed appearances in other titles’ lists.</p>
 <p>Closeness uses shortest paths with a reachable-fraction correction. Betweenness estimates the normalized share of shortest paths through a project using ${a.samples} randomly sampled sources. Local clustering counts links among neighbors divided by possible links.</p>
 <p>Multilevel Louvain maximizes modularity at resolution 1. Louvain and source sampling use seed 42. No finalist labels enter the grouping. These scores describe network position and do not predict qualification.</p></details></section>`
    )
  }
  function ranking() {
    const a = cache.get(year)?.analysis,
      host = $("#enaRanks")
    if (!a || !host) return
    const key = measure + 4
    rows = a.projects
      .map((r, i) => ({ r, i }))
      .filter(
        ({ r }) =>
          (!group || r[3] === group) &&
          (!query || r.slice(0, 3).join(" ").toLowerCase().includes(query.trim().toLowerCase())),
      )
      .sort((a, b) => b.r[key] - a.r[key] || a.i - b.i)
    const g = a.clusters[group - 1]
    const desc = g
      ? `C${group} · ${num(g.size)} projects · ${g.dominant} is the largest scheme (${g.count}) · ${g.hits} actual finalists · Mean clustering ${dec(g.cohesion, 3)}`
      : ""
    host.innerHTML =
      (g ? note(desc) : "") +
      table(
        ["Project", "Group", ...measures],
        rows.slice(offset, offset + pagesize).map(({ r, i }) =>
          tr([
            action("project", i, esc(r[0]) + " " + icon("arrow-up-right", 13)) +
              `<small title="${esc(r[1])}">${esc(r[1])}</small>`,
            "C" + r[3],
            ...r.slice(4, 9).map((v, j) => {
              const txt = j === 0 || j === 4 ? num(v) : dec(v, j === 2 ? 6 : 4)
              return j === measure ? chip(txt) : txt
            }),
          ]),
        ),
      ) +
      `<div class="cap enPager"><span>${rows.length ? offset + 1 : 0}–${num(Math.min(rows.length, offset + pagesize))} of ${num(rows.length)}</span><div class="controls">${offset ? action("offset", offset - pagesize, "Previous") : ""}${offset + pagesize < rows.length ? action("offset", offset + pagesize, "Next") : ""}</div></div>`
  }
  function search(q) {
    query = q
    offset = 0
    ranking()
  }
  function input(k, value) {
    if (k === "enRelation") chosen = +value
    else if (k === "enDirection") direction = value
    else if (k === "enGroup") {
      group = +value
      offset = 0
    } else if (k === "enMeasure") {
      measure = +value
      offset = 0
    } else return false
    change()
    return true
  }
  function click(d) {
    if (!active()) return false

    const a = cache.get(year)?.analysis || D.networks[year]
    if (d.act === "enYears") {
      download(comparison, "ena_" + ["structure", "similarity", "communities"][panel] + "_by_year")
      return true
    }
    if (d.act === "enRelations" && a) {
      download(
        a.relations.map((r, i) => ({
          year,
          relation: labels[i],
          sources: r.senders,
          targets: r.receivers,
          edges: r.edges,
          density: r.density,
          median_in: r.incoming.median,
          p90_in: r.incoming.p90,
          max_in: r.incoming.peak,
          median_out: r.outgoing.median,
          p90_out: r.outgoing.p90,
          max_out: r.outgoing.peak,
        })),
        "ena_relations_" + year,
      )
      return true
    }
    if (d.act === "enMix" && a) {
      const m = a.mixing
      download(
        [
          {
            year,
            links: a.relations[6].edges,
            homophily: 1 - m.observed,
            heterophily: m.observed,
            global_expected: m.globalRate,
            scheme_expected: m.within,
            reciprocity: a.reciprocity,
            mean_cosine: a.meanCosine,
            funded_funded: m.pairs[0],
            funded_finalist: m.pairs[1],
            finalist_funded: m.pairs[2],
            finalist_finalist: m.pairs[3],
          },
        ],
        "ena_title_links_" + year,
      )
      return true
    }
    if (d.act === "enRows" && a) {
      const keys = [
        "project_id",
        "title",
        "scheme",
        "community",
        "degree",
        "closeness",
        "betweenness_estimate",
        "clustering",
        "selections",
        "actual_finalist",
        "weak_component",
        "strong_component",
        "mean_cosine",
        "topic",
      ]
      download(
        rows.map(({ r }) => Object.fromEntries(keys.map((k, i) => [k, r[i]]))),
        "ena_projects_" + year,
      )
      return true
    }
    if (!d.en) return false
    const i = +d.i
    if (d.en === "project") {
      openGraph(year, i)
      return true
    } else if (d.en === "explore") {
      openGraph(year)
      return true
    } else if (d.en === "group") {
      group = group === i ? 0 : i
      query = ""
      offset = 0
    } else if (d.en === "offset") {
      offset = i
      ranking()
      $(".enRank").scrollIntoView({ block: "start" })
      return true
    }
    change()
    if (d.en === "group")
      setTimeout(
        () => $(".enRank")?.scrollIntoView({ block: "start", behavior: s.motion ? "smooth" : "instant" }),
        s.motion ? 170 : 10,
      )
    return true
  }
  return { page, mount, click, input, search, receive }
}
