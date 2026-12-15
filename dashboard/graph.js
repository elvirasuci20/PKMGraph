function createGraphExplorer({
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
  request,
  openProject,
  cache,
  download,
}) {
  const Y = D.year,
    types = ["Project", "Institution", "Scheme", "Topic"]
  const relations = [
    "Submitted by",
    "Institution → project",
    "Belongs to",
    "Scheme → project",
    "Addresses",
    "Topic → project",
    "Similar title → project",
  ]
  const defaultFields = ["id", "pred", "actual", "prob"]
  const fields = new Set(defaultFields)
  const defaults = (year) => ({
    year,
    community: "",
    scheme: "",
    campus: "",
    topic: "",
    outcome: "",
    scope: "all",
    focus: null,
    selected: null,
    color: year === Y ? "pred" : "actual",
    types: types.map(() => true),
    relations: relations.map(() => true),
  })
  let spatial = true,
    f = defaults(Y),
    active = null
  function receive(payload) {
    if (!payload) return
    if (active && f.year === payload.year) active(payload)
  }
  function jump(i, year = Y) {
    f = defaults(year)
    f.focus = f.selected = i
    f.scope = "inputs"
  }
  function page() {
    return (
      heading("Explore a complete annual graph. Select a node to inspect its features and links.") +
      '<div class="gx"><section class="card gxLoad" role="status">Loading the ' +
      f.year +
      " graph…</section></div>"
    )
  }
  function mount() {
    const host = root.querySelector(".gx")
    let cleanup = () => {}
    active = (payload) => {
      if (!host.isConnected) return
      cleanup()
      if (payload.error) {
        host.innerHTML =
          '<div class="card" role="alert">Graph unavailable. ' +
          esc(payload.error) +
          ' <button class="link">Retry</button></div>'
        host.querySelector("button").onclick = () => request(f.year)
        return
      }
      cleanup = build(host, payload)
    }
    const load = () => {
      if (cache.has(f.year)) active(cache.get(f.year))
      else {
        host.innerHTML =
          '<section class="card gxLoad" role="status">Loading the ' + f.year + " graph…</section>"
        request(f.year)
      }
    }
    load()
    return () => {
      cleanup()
      active = null
    }
  }

  // annual topology
  function build(host, payload) {
    const y = f.year,
      a = payload.years[y],
      network = payload.analysis,
      test = y === Y,
      n = a.ids.length
    const byId = (q) => host.querySelector(q)
    const all = (q) => Array.from(host.querySelectorAll(q))
    const info = new Map(D.topics.map((x) => [x.Group, x["Selected keywords"]]))
    const nodes = [],
      edges = [],
      groups = [[], [], [], []]
    function add(type, index, name, short, caption = "") {
      const id = nodes.length,
        node = {
          id,
          type,
          index,
          name,
          short,
          caption,
          links: [],
          x: 0,
          y: 0,
          z: 0,
          u: 0,
          v: 0,
          depth: 0,
          factor: 1,
          search: (name + " " + short + " " + caption).toLowerCase(),
        }
      nodes.push(node)
      groups[type].push(node)
      return node
    }
    function edge(from, to, type, cos = null) {
      const link = { from, to, type, cos }
      edges.push(link)
      from.links.push(link)
      to.links.push(link)
    }
    a.ids.forEach((id, i) => add(0, i, a.titles[i], id, a.scheme[i] + " · " + a.institutions[a.campus[i]][1]))
    a.institutions.forEach(([code, name], i) => add(1, i, name, code))
    const schemes = new Map(D.schemes.map((k) => [k, add(2, payload.schemeIds[k], k, k, D.descriptions[k])]))
    payload.centers.forEach((_, i) => add(3, i, "Topic " + (i + 1), "T" + (i + 1), info.get(i + 1)))
    groups[0].forEach((p, i) => {
      const hubs = [groups[1][a.campus[i]], schemes.get(a.scheme[i]), groups[3][a.topic[i] - 1]]
      hubs.forEach((v, t) => {
        edge(p, v, t * 2)
        edge(v, p, t * 2 + 1)
      })
      a.peers[i].forEach((j, k) => edge(nodes[j], p, 6, a.similarity[i][k]))
    })
    if (edges.length !== a.edges || groups.some((v, i) => v.length !== a.counts[types[i].toLowerCase()])) {
      host.innerHTML = '<section class="card">Graph counts differ from the saved inventory.</section>'
      return () => {}
    }
    const model = D.models[s.model],
      prob = D.prob[s.model],
      ranking = new Int32Array(n)
    if (test) D.order[s.model].forEach((i, j) => (ranking[i] = j + 1))
    const yes = (i) => prob[i] >= model.Threshold,
      result = (i) => (yes(i) === !!a.actual[i] ? "T" : "F") + (yes(i) ? "P" : "N")
    const label = (v) => (v ? "Finalist" : "Funded only")
    const positive = "#155db7",
      negative = "#a1b5ce",
      gold = "#c0800d",
      teal = "#008781",
      violet = "#8050ae"
    const errors = { TP: "True positive", FP: "False positive", FN: "False negative", TN: "True negative" }
    const colors = { TP: positive, FP: "#d28e16", FN: "#8b5ac2", TN: negative }
    const color = (node) =>
      node.type
        ? [null, teal, violet, gold][node.type]
        : f.color === "errors"
          ? colors[result(node.id)]
          : (f.color === "actual" ? a.actual[node.id] : yes(node.id))
            ? positive
            : negative
    const isProject = (i) => nodes[i]?.type === 0
    const other = (e, v) => (e.from === v ? e.to : e.from)
    const opts = (items, val) =>
      items
        .map(
          ([id, name]) =>
            `<option value="${esc(id)}" ${String(val) === String(id) ? "selected" : ""}>${esc(name)}</option>`,
        )
        .join("")
    const control = (key, name, items) =>
      `<label class="gxField"><span>${name}</span><select data-gfield="${key}" aria-label="${name}">${opts(items, f[key])}</select></label>`
    const action = (key, name, glyph = "", style = "") =>
      `<button type="button" data-g="${key}" class="${style}" title="${esc(name)}" aria-label="${esc(name)}">${glyph ? icon(glyph, 17) : ""}${style.includes("gxIcon") ? "" : esc(name)}</button>`
    const outcomes = [
      ["", "All outcomes"],
      ["p", "Actual finalist"],
      ["n", "Actual funded only"],
    ]
    if (test)
      outcomes.push(["1", "Predicted finalist"], ["0", "Predicted funded only"], ...Object.entries(errors), [
        "top",
        "Top " + s.k + " by score",
      ])
    const campusOptions = a.institutions
      .map(([code, name], i) => [i, name + " · " + code])
      .sort((a, b) => a[1].localeCompare(b[1]))
    const symbol = (t) => `<i class="gxShape gxT${t}"></i>`
    // label options
    const options = [
      ["id", "Node ID"],
      ["type", "Node Type"],
      ["title", "Project Title"],
      ["pred", "Predicted Class", true],
      ["actual", "Actual Class"],
      ["prob", "Probability", true],
      ["result", "Classification Result", true],
    ]
    const available = options.filter(([, , requiresModel]) => test || !requiresModel)
    const labelMenu = `<details class="gxLabels">
      <summary>${icon("scan-text", 16)} Show Labels <b></b>${icon("chevron-down", 14)}</summary>
      <div class="gxChoices">
        <div class="gxChoiceBar"><strong>Node labels</strong><button type="button" data-labels="default">Reset</button></div>
        ${options.map(([id, name, prediction]) => `<label><input type="checkbox" data-label="${id}" ${prediction && !test ? "disabled" : ""}>${name}</label>`).join("")}
        <div class="gxChoiceBar"><button type="button" data-labels="all">Select all</button><button type="button" data-labels="none">Hide labels</button></div>
        <p>${test ? "Zoom in to see more labels. Select a project for its full details." : "Only observed outcomes are available for " + y + ". Predictions cover " + Y + "."}</p>
      </div></details>`
    host.innerHTML = `<section class="card gxControls">
       <div class="gxRow">
       ${control("year", "Cohort", D.annual.map((r) => [r.Year, r.Year]).reverse())}
       ${test ? `<div class="gxField gxModel"><span>Ranking model</span>${modelPicker()}</div>` : '<div class="gxPast"><strong>Observed outcomes</strong><span>Archived model predictions cover 2026 only.</span></div>'}
       ${
         test
           ? control("color", "Project colors", [
               ["pred", "Predicted class"],
               ["actual", "Actual class"],
               ["errors", "Classification result"],
             ])
           : ""
       }
       ${control("outcome", "Filter projects", outcomes)}
       <div class="gxField gxSearch"><span>Find a node</span><div>${icon("search", 17)}<input aria-label="Find a node" type="search" autocomplete="off" placeholder="Title, ID, campus or topic"></div><section class="gxMatches" hidden></section></div>
       </div>
       <div class="gxRow gxSecondary">
       ${control("scheme", "Scheme", [["", "All schemes"], ...D.schemes.map((v) => [v, v])])}
       ${control("topic", "Topic", [["", "All topics"], ...groups[3].map((v) => [v.index + 1, v.name + " · " + v.caption])])}
       ${control("community", "Community", [["", "All groups"], ...network.clusters.map((g,i) => [i+1,"C"+(i+1)+" · "+g.size])])}
       ${control("campus", "Institution", [["", "All institutions"], ...campusOptions])}
       <details class="gxRelations"><summary>${icon("sliders-horizontal", 16)} Relations <span></span></summary><div>${relations.map((r, i) => `<label><input type="checkbox" data-gr="${i}" ${f.relations[i] ? "checked" : ""}>${esc(r)}</label>`).join("")}</div></details>
       ${action("reset", "Reset filters", "", "link")}</div>
    </section>
    <div class="gxWorkspace"><section class="card gxMap">
       <div class="gxMapHead"><div><h2>${y} network</h2><p class="gxCounts" aria-live="polite"></p></div><div class="gxButtons"><div class="gxViews" role="group" aria-label="Graph view"><button data-view="2d" title="Flat view">2D</button><button data-view="3d" title="Perspective view">3D</button></div>${action("example", "Example project", "crosshair", "gxExample")}${action("save", "Save graph image", "download", "gxIcon")}${action("expand", "Expand graph", "expand", "gxIcon")}</div></div>
       <div class="gxTypes">${types.map((k, i) => `<button data-gt="${i}" aria-pressed="${f.types[i]}">${symbol(i)}${k} <b></b></button>`).join("")}${labelMenu}</div>
       <div class="gxStage">
         <canvas tabindex="0" role="img" aria-label="Interactive graph of funded projects. Use arrow keys to pan, plus and minus to zoom, or search for a node."></canvas>
         <div class="gxHover" hidden></div>
         <div class="gxZoom">${action("in", "Zoom in")}${action("out", "Zoom out")}${action("fit", "Fit graph", "fullscreen", "gxIcon")}</div>
         <div class="gxScope"></div><button type="button" class="gxOrbit" data-g="orbit">Orbit</button><button data-g="peek" class="gxPeek" hidden></button><div class="gxEmpty" hidden>No nodes match these filters. ${action("reset", "Reset filters", "", "link")}</div>
       </div>
       <div class="gxMapFoot"><div class="gxLegend"></div><p>Drag a node to move it. Drag the background to pan. Scroll or pinch to zoom.</p></div>
    </section>
    <section class="card gxInfo" aria-label="Node inspector"></section></div>
    <section class="card gxAudit"><div></div>${action("export", "Export projects", "download", "btn")}</section>
    <details class="card gxHelp"><summary>How to read this graph</summary><p>Each point represents an actual funded project or one of its context nodes. The full graph groups projects by primary topic. Depth and distance are layout choices. Select a project for its measured cosine similarities. In 3D, Orbit rotates the camera. Start dragging or select a node to pause. Use Fit graph to return to the initial angle. The same institution code identifies one institution node within a year.</p><p>Each project has two directed links with each context node, plus ten incoming links from similar titles. Opposite directions share one line. Select a node for arrows, relation counts and similarities. The input view shows the selected project’s three membership pairs and ten incoming title links.</p><p>Show Labels controls the text on the graph and in the PNG export. The overview shows a few labels per view. Zoom in or choose a node to see more. Only projects receive class labels. TP and TN are correct positive and negative predictions. FP and FN mark false positives and false negatives. The predicted class uses the selected model’s calibrated probability and threshold. Top K uses the global ranking. Each model uses the threshold with the highest mean macro-F1 across the 2024 and 2025 validation cohorts. Filtering keeps scores and ranks fixed. Topic keywords describe the 2026 reference topics. Theme and guideline similarities are features, not extra nodes.</p></details>`
    byId('[data-g="in"]').textContent = "+"
    byId('[data-g="out"]').textContent = "−"
    const panel = byId(".gxInfo"),
      stage = byId(".gxStage"),
      canvas = byId("canvas"),
      ctx = canvas.getContext("2d"),
      tip = byId(".gxHover")
    const find = byId(".gxSearch input"),
      matches = byId(".gxMatches")
    let width = 1,
      height = 1,
      dpr = 1,
      scale = 1,
      tx = 0,
      ty = 0,
      visible = [],
      links = [],
      inView = new Set(),
      adj = new Map(),
      hover = null,
      frame = 0,
      zoomStart = 0
    let baseRadius = 4,
      small = false,
      drag = null,
      moved = false,
      pointers = new Map(),
      pinch = null,
      disposed = false
    const selected = () => (f.selected === null ? null : nodes[f.selected])
    const anchor = () => (f.focus === null ? null : nodes[f.focus])

    // perspective camera
    let yaw = 0,
      pitch = 0,
      focal = 1300,
      orbit = false,
      tick = 0
    let ox = 0,
      oy = 0,
      oz = 0,
      order = [],
      pinchCenter = null
    const orbitButton = byId('[data-g="orbit"]')
    function spin(on) {
      orbit = on && spatial && visible.length > 1
      tick = 0
      orbitButton.setAttribute("aria-pressed", String(orbit))
      orbitButton.setAttribute("aria-label", orbit ? "Pause rotation" : "Rotate automatically")
      orbitButton.title = orbitButton.getAttribute("aria-label")
      orbitButton.innerHTML = orbit
        ? '<svg width="16" height="16" viewBox="0 0 20 20" fill="currentColor"><rect x="5" y="3" width="3" height="14" rx="1"/><rect x="12" y="3" width="3" height="14" rx="1"/></svg>Pause'
        : '<svg width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M15 13.6c2.4-.8 4-2 4-3.6 0-2.5-4-4.5-9-4.5s-9 2-9 4.5c0 2.1 3 4 7 4.4m-2.6-3 3 3-3 2.6"/><circle cx="10" cy="10" r="1.7"/></svg>Orbit'
      if (orbit) {
        hover = null
        tip.hidden = true
      }
      schedule()
    }
    function modeUI() {
      all("[data-view]").forEach((b) =>
        b.setAttribute("aria-pressed", String(b.dataset.view === (spatial ? "3d" : "2d"))),
      )
      orbitButton.hidden = !spatial
      byId(".gxMapFoot p").textContent = spatial
        ? "Drag the background to rotate or a node to move it. Shift-drag or use two fingers to pan. Scroll or pinch to zoom."
        : "Drag a node to move it. Drag the background to pan. Scroll or pinch to zoom."
      canvas.setAttribute(
        "aria-label",
        "Interactive graph. " +
          (spatial ? "Arrow keys rotate, Shift with arrows pans. " : "Arrow keys pan. ") +
          "Plus and minus zoom. Press zero to reset the view.",
      )
    }
    function project() {
      const cy = Math.cos(yaw),
        sy = Math.sin(yaw),
        cp = Math.cos(pitch),
        sp = Math.sin(pitch)
      for (const v of visible) {
        const x = v.x - ox,
          y = v.y - oy,
          z = v.z - oz
        const right = cy * x + sy * z,
          forward = cy * z - sy * x
        v.depth = sp * y + cp * forward
        v.factor = focal / Math.max(focal * 0.25, focal - v.depth)
        v.u = right * v.factor
        v.v = (cp * y - sp * forward) * v.factor
      }
      order.sort((a, b) => a.depth - b.depth)
    }
    function rotate(dx, dy) {
      yaw += dx * 0.007
      pitch = Math.max(-1.55, Math.min(1.55, pitch - dy * 0.007))
      schedule()
    }
    function shiftNode(v, dx, dy) {
      if (!spatial) {
        v.x += dx / scale
        v.y += dy / scale
        return
      }
      const x = dx / (scale * v.factor),
        y = dy / (scale * v.factor)
      v.x += Math.cos(yaw) * x + Math.sin(yaw) * Math.sin(pitch) * y
      v.y += Math.cos(pitch) * y
      v.z += Math.sin(yaw) * x - Math.cos(yaw) * Math.sin(pitch) * y
    }
    function setupCamera() {
      yaw = small ? -0.21 : -0.32
      pitch = small ? 0.19 : 0.3
      ox = oy = oz = 0
      if (!anchor() && !small) {
        for (const key of ["x", "y", "z"]) {
          const values = visible.map((v) => v[key])
          const mid = (Math.min(...values) + Math.max(...values)) / 2
          if (key === "x") ox = mid
          if (key === "y") oy = mid
          if (key === "z") oz = mid
        }
      }
      const reach = Math.max(1, ...visible.map((v) => Math.hypot(v.x - ox, v.y - oy, v.z - oz)))
      focal = Math.max(740, reach * 3.35)
      project()
    }
    // dense edge rendering
    const wires = document.createElement("canvas"),
      brush = wires.getContext("2d")
    let field = null
    function drawWires(focus) {
      const ratio = Math.min(1, 780 / width, 570 / height)
      const w = Math.ceil(width * ratio),
        h = Math.ceil(height * ratio)
      if (wires.width !== w || wires.height !== h || !field) {
        wires.width = w
        wires.height = h
        field = brush.createImageData(w, h)
      }
      const rgba = field.data
      rgba.fill(0)
      for (const v of visible) {
        v.px = X(v) * ratio
        v.py = Yp(v) * ratio
      }
      for (const e of links) {
        let x = e.from.px,
          y = e.from.py
        const u = e.to.px,
          b = e.to.py
        if ((x < 0 && u < 0) || (x >= w && u >= w) || (y < 0 && b < 0) || (y >= h && b >= h)) continue
        const length = Math.ceil(Math.max(Math.abs(u - x), Math.abs(b - y)))
        if (!length) continue
        const dx = (u - x) / length,
          dy = (b - y) / length
        let start = 0,
          end = length
        if (dx !== 0) {
          const a = -x / dx,
            c = (w - x) / dx
          start = Math.max(start, Math.ceil(Math.min(a, c)))
          end = Math.min(end, Math.floor(Math.max(a, c)))
        }
        if (dy !== 0) {
          const a = -y / dy,
            c = (h - y) / dy
          start = Math.max(start, Math.ceil(Math.min(a, c)))
          end = Math.min(end, Math.floor(Math.max(a, c)))
        }
        x += dx * start
        y += dy * start
        const opacity = e.type === 6 ? 20 : 13
        for (let k = start; k <= end; k++, x += dx, y += dy) {
          const offset = 4 * ((y | 0) * w + (x | 0))
          if (rgba[offset + 3] >= opacity) continue
          rgba[offset] = 61
          rgba[offset + 1] = 118
          rgba[offset + 2] = 169
          rgba[offset + 3] = opacity
        }
      }
      brush.putImageData(field, 0, 0)
      ctx.globalAlpha =
        (focus ? 0.32 : 1) * (visible.length > 2000 ? 0.68 : 1) * Math.min(1.9, Math.sqrt(scale / zoomStart))
      ctx.drawImage(wires, 0, 0, width, height)
    }

    // matte nodes
    const beads = new Map()
    function bead(v, x, y, r) {
      const paint = color(v),
        key = v.type + paint
      let sprite = beads.get(key)
      if (!sprite) {
        sprite = document.createElement("canvas")
        sprite.width = sprite.height = 100
        const g = sprite.getContext("2d")
        g.translate(50, 50)
        g.beginPath()
        if (!v.type) g.arc(0, 0, 38, 0, 2 * Math.PI)
        else if (v.type === 1) g.roundRect(-36, -36, 72, 72, 9)
        else {
          const count = v.type === 2 ? 6 : 4
          for (let j = 0; j < count; j++) {
            const a = (j * 2 * Math.PI) / count
            g.lineTo(44 * Math.cos(a), 44 * Math.sin(a))
          }
          g.closePath()
        }
        g.fillStyle = paint
        g.fill()
        const light = v.type
          ? g.createLinearGradient(-18, -38, 15, 38)
          : g.createRadialGradient(-13, -15, 2, -8, -9, 49)
        light.addColorStop(0, v.type ? "#ffffff44" : "#ffffff88")
        light.addColorStop(0.46, "#ffffff06")
        light.addColorStop(1, "#102c505a")
        g.fillStyle = light
        g.fill()
        g.lineWidth = 3
        g.strokeStyle = "#ffffffce"
        g.stroke()
        beads.set(key, sprite)
      }
      const span = (r * 50) / 38
      ctx.drawImage(sprite, x - span, y - span, span * 2, span * 2)
    }

    // graph filters
    function pass(i) {
      if (f.community && network.projects[i][3] !== +f.community) return false
      if (f.scheme && a.scheme[i] !== f.scheme) return false
      if (f.campus !== "" && a.campus[i] !== +f.campus) return false
      if (f.topic && a.topic[i] !== +f.topic) return false
      if (f.outcome === "p" || f.outcome === "n") return !!a.actual[i] === (f.outcome === "p")
      if (f.outcome === "1" || f.outcome === "0") return yes(i) === (f.outcome === "1")
      if (f.outcome === "top") return ranking[i] <= s.k
      return !f.outcome || f.outcome === result(i)
    }
    function filter() {
      hover = null
      tip.hidden = true
      const focus = anchor(),
        eligible = new Set()
      for (const p of groups[0])
        if (pass(p.id)) {
          eligible.add(p.id)
          for (const l of p.links) if (l.type < 6) eligible.add(other(l, p).id)
        }
      const allowed = (e) =>
        f.relations[e.type] &&
        f.types[e.from.type] &&
        f.types[e.to.type] &&
        eligible.has(e.from.id) &&
        eligible.has(e.to.id)
      links = (focus ? focus.links : edges).filter(
        (e) => allowed(e) && (f.scope !== "inputs" || e.type !== 6 || e.to === focus),
      )
      if (focus) {
        inView = new Set(links.flatMap((e) => [e.from.id, e.to.id]))
        if (f.types[focus.type] && eligible.has(focus.id)) inView.add(focus.id)
      } else inView = new Set([...eligible].filter((i) => f.types[nodes[i].type]))
      visible = nodes.filter((v) => inView.has(v.id))
      adj = new Map(visible.map((v) => [v.id, []]))
      for (const e of links) {
        adj.get(e.from.id).push(e)
        adj.get(e.to.id).push(e)
      }
      if (!inView.has(f.selected)) f.selected = focus && inView.has(focus.id) ? focus.id : null
      const projects = visible.filter((v) => !v.type)
      const counts = types.map((_, t) => visible.filter((v) => v.type === t).length)
      all("[data-gt]").forEach((b, i) => {
        b.setAttribute("aria-pressed", String(f.types[i]))
        b.querySelector("b").textContent = num(counts[i])
      })
      byId(".gxRelations summary span").textContent = f.relations.filter(Boolean).length + "/7"
      byId(".gxCounts").textContent =
        num(visible.length) + " nodes · " + num(links.length) + " directed edges"
      byId(".gxEmpty").hidden = visible.length > 0
      byId(".gxScope").innerHTML = focus ? action("all", "Return to graph", "arrow-left") : ""
      const audit = test
        ? Object.entries(errors).map(([k, v]) => [v, projects.filter((p) => result(p.id) === k).length])
        : [
            ["Finalists", projects.filter((p) => a.actual[p.id]).length],
            ["Funded only", projects.filter((p) => !a.actual[p.id]).length],
          ]
      byId(".gxAudit>div").innerHTML = [["Visible projects", projects.length], ...audit]
        .map(([v, c]) => `<div><small>${v}</small><b>${num(c)}</b></div>`)
        .join("")
      byId('[data-g="export"]').disabled = !projects.length
      byId(".gxLegend").innerHTML =
        (f.color === "errors"
          ? Object.entries(errors).map(([k, v]) => [colors[k], v])
          : [
              [positive, "Finalist"],
              [negative, "Funded only"],
            ]
        )
          .map(([c, v]) => `<span><i style="background:${c}"></i>${v}</span>`)
          .join("") +
        `<small>${test && f.color !== "actual" ? "Threshold ≥ " + pct(model.Threshold, 1) : "Observed · " + y}</small>`
      layout()
      inspect()
      fit()
    }

    // topic layout
    function layout() {
      lastPositions.clear()
      order = visible.slice()
      for (const v of visible) {
        v.z = 0
        v.factor = 1
      }
      orbitButton.disabled = visible.length < 2

      const focus = anchor()
      small = visible.length <= 40
      baseRadius = small ? 10 : visible.length > 2500 ? 2.3 : visible.length > 900 ? 3.45 : 5.3
      if (focus || small) {
        const hub = focus || selected() || visible.find((v) => !v.type) || visible[0]
        if (hub) {
          hub.x = hub.y = 0
        }
        const ring = visible.filter((v) => v !== hub)
        ring.sort((a, b) => a.type - b.type || a.id - b.id)
        ring.forEach((v, j) => {
          const angle = (j * 2 * Math.PI) / ring.length - Math.PI / 2
          const r = ring.length <= 26 ? 1 : Math.sqrt((j + 2) / (ring.length + 1))
          const theta = ring.length > 26 ? j * 2.39996 : angle
          v.x = (width < 530 ? 211 : 326) * r * Math.cos(theta)
          v.y = (width < 530 ? 243 : 221) * r * Math.sin(theta)
          if (spatial) {
            v.z =
              ring.length <= 26
                ? Math.sin(2 * theta + 0.42) * 138
                : Math.cos(1.72 * j) * 172 * Math.sqrt(1 - r * r)
          }
        })
        return
      }
      const hubs = groups[3].filter(
        (g) => visible.some((v) => !v.type && a.topic[v.id] === g.index + 1) || inView.has(g.id),
      )
      const centers = [
        [-223, -151],
        [223, -151],
        [-223, 151],
        [223, 151],
      ]
      const sector = new Map()
      hubs.forEach((v, j) => {
        const [x, z] = hubs.length === 1 ? [0, 0] : hubs.length === 2 ? [j ? 220 : -220, 0] : centers[j]
        v.x = x
        v.y = z
        const depth = spatial && hubs.length > 1 ? (j === 1 || j === 2 ? -64 : 64) : 0
        v.z = depth
        sector.set(v.index + 1, { x, z, depth, campuses: [] })
        const cluster = visible.filter((u) => !u.type && a.topic[u.id] === v.index + 1)
        cluster.sort(
          (u, w) =>
            a.scheme[u.id].localeCompare(a.scheme[w.id]) || a.campus[u.id] - a.campus[w.id] || u.id - w.id,
        )
        const size = cluster.length,
          gain = Math.min(1, Math.sqrt((size + 30) / (visible.length / hubs.length + 20)))
        const radius = hubs.length === 1 ? 350 : 161
        cluster.forEach((u, k) => {
          const rad = Math.sqrt(0.012 + (0.988 * (k + 0.5)) / size),
            theta = k * 2.3999632 + j
          u.x = x + radius * rad * Math.cos(theta) * gain
          u.y = z + (hubs.length < 3 ? 193 : 103) * rad * Math.sin(theta) * gain
          if (spatial) {
            const t = 2 * ((k * 0.75487766624669 + 0.21) % 1) - 1
            u.z = depth + t * Math.sqrt(1 - rad * rad) * (hubs.length === 1 ? 262 : 155) * gain
          }
        })
      })
      const schools = visible.filter((v) => v.type === 1)
      schools.forEach((v, j) => {
        const counts = [0, 0, 0, 0]
        v.links.forEach((e) => {
          if (e.type === 0 && pass(e.from.id)) counts[a.topic[e.from.id] - 1]++
        })
        const c = sector.get(counts.indexOf(Math.max(...counts)) + 1)
        if (c) c.campuses.push(v)
        else {
          const t = j * 2.4
          v.x = Math.cos(t) * 398 * Math.sqrt((j + 1) / schools.length)
          v.y = Math.sin(t) * 227 * Math.sqrt((j + 1) / schools.length)
          if (spatial) v.z = Math.cos(1.72 * j) * 110
        }
      })
      for (const { x, z, depth, campuses } of sector.values())
        campuses.forEach((v, k) => {
          const theta = ((k + 0.25) * Math.PI * 2) / campuses.length
          v.x = x + (hubs.length === 1 ? 388 : 186) * Math.cos(theta)
          v.y = z + (hubs.length < 3 ? 221 : 120) * Math.sin(theta)
          if (spatial) v.z = depth + (hubs.length < 3 ? 140 : 85) * Math.sin(theta + (x > 0 ? 1.35 : -0.64))
        })
      const schemes = visible.filter((v) => v.type === 2)
      schemes.forEach((v, j) => {
        v.x = (j - (schemes.length - 1) / 2) * 100
        v.y = hubs.length < 3 ? -265 : 0
        if (spatial) {
          v.z = 80 + 80 * Math.cos((j - 3.5) * 0.56)
          v.y += v.z * 0.25
        }
      })
    }
    // canvas rendering
    const X = (v) => (spatial ? v.u : v.x) * scale + tx,
      Yp = (v) => (spatial ? v.v : v.y) * scale + ty
    function radius(v) {
      const r = v.type ? (small ? 15 : [0, visible.length > 2500 ? 3.5 : 4.9, 10, 12][v.type]) : baseRadius
      return Math.max(
        1.35,
        Math.min(
          v.type ? 25 : 20,
          r *
            (spatial ? v.factor * (small ? 1.24 : 1.06) : 1) *
            Math.pow(scale / Math.max(0.1, zoomStart), 0.39) *
            (width < 530 ? 0.72 : 1),
        ),
      )
    }
    function fit() {
      spin(false)
      if (!visible.length) {
        schedule()
        return
      }
      if (spatial) setupCamera()
      const xs = visible.map((v) => (spatial ? v.u : v.x)),
        ys = visible.map((v) => (spatial ? v.v : v.y))
      if (spatial) {
        const ex = Math.max(...xs.map(Math.abs)),
          ey = Math.max(...ys.map(Math.abs))
        xs.push(-ex, ex)
        ys.push(-ey, ey)
      }
      const x = Math.min(...xs),
        z = Math.min(...ys),
        right = Math.max(...xs),
        bottom = Math.max(...ys)
      const pad = small ? Math.min(88, width * 0.14) : Math.min(38, width * 0.09)
      scale = zoomStart = Math.min(
        2.6,
        (width - 2 * pad) / Math.max(1, right - x),
        (height - (small ? (width < 530 ? 148 : 142) : 84)) / Math.max(1, bottom - z),
      )
      tx = (width - (x + right) * scale) / 2
      ty = (height - (z + bottom) * scale) / 2
      schedule()
    }
    function resize() {
      const w = stage.clientWidth,
        h = stage.clientHeight
      if (!w || !h) return
      const changed = w < 530 !== width < 530
      if (width !== w) textCache.clear()
      width = w
      height = h
      dpr = Math.min(devicePixelRatio || 1, 2)
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      if (changed) layout()
      fit()
    }
    function schedule() {
      if (!frame && !disposed)
        frame = requestAnimationFrame((now) => {
          frame = 0
          if (orbit) {
            if (tick) yaw += Math.min(90, now - tick) * 0.00023
            tick = now
            schedule()
          }
          draw()
        })
    }
    function arrow(e) {
      const x = X(e.from),
        z = Yp(e.from),
        u = X(e.to),
        b = Yp(e.to)
      const len = Math.hypot(u - x, b - z)
      const r = radius(e.to) + 3
      if (len < r + 10) return
      const dx = (u - x) / len,
        dy = (b - z) / len,
        px = u - dx * r,
        py = b - dy * r
      ctx.beginPath()
      ctx.moveTo(px, py)
      ctx.lineTo(px - dx * 7 - dy * 3.5, py - dy * 7 + dx * 3.5)
      ctx.lineTo(px - dx * 7 + dy * 3.5, py - dy * 7 - dx * 3.5)
      ctx.closePath()
      ctx.fill()
    }
    function shape(v, r) {
      const x = X(v),
        z = Yp(v)
      ctx.beginPath()
      if (!v.type) ctx.arc(x, z, r, 0, Math.PI * 2)
      else if (v.type === 1) ctx.roundRect(x - r, z - r, r * 2, r * 2, r * 0.25)
      else {
        const n = v.type === 2 ? 6 : 4
        for (let k = 0; k < n; k++)
          ctx.lineTo(
            x + Math.cos((k * 2 * Math.PI) / n) * r * 1.18,
            z + Math.sin((k * 2 * Math.PI) / n) * r * 1.18,
          )
        ctx.closePath()
      }
    }
    // label preferences
    const labelPanel = byId(".gxLabels")
    const summary = labelPanel.querySelector("summary")
    const labelRects = []
    const textCache = new Map()
    const lastPositions = new Map()
    let labelCount = 0
    function updateLabels() {
      labelCount = available.filter(([key]) => fields.has(key)).length
      summary.querySelector("b").textContent = String(labelCount)
      all("[data-label]").forEach((input) => {
        input.checked = !input.disabled && fields.has(input.dataset.label)
      })
      textCache.clear()
      lastPositions.clear()
      labelRects.length = 0
      schedule()
    }
    function closeLabels(e) {
      if (labelPanel.open && !e.composedPath().includes(labelPanel)) labelPanel.open = false
    }
    labelPanel.ontoggle = () => {
      if (labelPanel.open) {
        spin(false)
        tip.hidden = true
        hover = null
        schedule()
      }
    }
    const labelAt = (x, y) =>
      labelRects.find((r) => x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h)?.node
    const clamp = (x, min, max) => Math.max(min, Math.min(max, x))
    function nodeText(v, primary, size) {
      const compact = width < 530 || !primary
      const cacheId = v.id * 128 + size * 4 + Number(primary) * 2 + Number(compact)
      if (textCache.has(cacheId)) return textCache.get(cacheId)
      const rows = []
      const i = v.index
      const bold = "bold " + size + 'px "Atkinson Hyperlegible", sans-serif'
      const normal = size - 0.25 + 'px "Atkinson Hyperlegible", sans-serif'
      const add = (str, kind, heavy = false) => {
        const font = heavy ? bold : normal
        ctx.font = font
        rows.push({ str, kind, font, w: ctx.measureText(str).width })
      }
      const keys = []
      if (fields.has("type")) keys.push(types[v.type])
      if (fields.has("id")) keys.push(v.type !== 0 || primary ? v.short : v.short.slice(-4))
      const probability = !v.type && test && fields.has("prob") ? pct(prob[i], 2) : ""
      if (compact && probability) keys.push(probability)
      if (!v.type && test && fields.has("result")) keys.push(result(i))
      if (keys.length) add(keys.join(" · "), "key", true)
      if (!v.type) {
        if (fields.has("title")) {
          const maxWidth = Math.min(width - 42, primary ? 216 : 149)
          const words = v.name.split(/\s+/)
          ctx.font = normal
          for (let j = 0; j < (primary ? 2 : 1) && words.length; j++) {
            let text = words.shift()
            while (words.length && ctx.measureText(text + " " + words[0]).width <= maxWidth)
              text += " " + words.shift()
            const trimmed = ctx.measureText(text).width > maxWidth
            if (trimmed || (words.length && (!primary || j === 1))) {
              while (text && ctx.measureText(text + "…").width > maxWidth) text = text.slice(0, -1)
              text += "…"
            }
            add(text, "title")
          }
        }

        if (test && fields.has("pred")) {
          const suffix = !compact && probability ? " (" + probability + ")" : ""
          add((primary ? "Predicted: " : "Pred. ") + label(yes(i)) + suffix, "pred", true)
        } else if (probability && !compact) add("Probability: " + probability, "pred", true)
        if (fields.has("actual")) add("Actual: " + label(a.actual[i]), "actual")
      }
      const line = size + 3
      const box = {
        rows,
        line,
        w: Math.ceil(Math.max(0, ...rows.map((o) => o.w))) + 17,
        h: line * rows.length + 8,
      }
      if (textCache.size > 1400) textCache.clear()
      textCache.set(cacheId, box)
      return box
    }
    // label placement
    function paintLabels(hot, nearby, zoom) {
      labelRects.length = 0
      if (!labelCount) return
      const phone = width < 530,
        large = !small && visible.length > 80
      const busy = orbit || (drag && moved) || pointers.size > 1
      const occupied = []
      const avoid = (x, y, w, h) => occupied.push({ x, y, w, h })
      if (anchor()) avoid(7, 7, 157, 43)
      if (spatial && visible.length > 1) avoid(width - 100, 6, 98, 46)
      avoid(width - 56, height - 126, 56, 126)
      if (selected() && byId(".gxPeek").offsetWidth) avoid(0, height - 52, 190, 52)
      const intersects = (r, o, g = 3) =>
        r.x < o.x + o.w + g && r.x + r.w + g > o.x && r.y < o.y + o.h + g && r.y + r.h + g > o.y
      const visibleNode = (v) => X(v) >= 0 && X(v) < width && Yp(v) >= 0 && Yp(v) < height
      const candidates = new Set()
      const prioritize = (v) => {
        if (v && inView.has(v.id) && visibleNode(v)) candidates.add(v)
      }
      prioritize(selected())
      prioritize(hot)
      prioritize(anchor())
      const pins = candidates.size
      const maxLabels = small
        ? 40
        : clamp(Math.floor(((width * height) / (phone ? 15400 : 20800)) * Math.min(zoom, 2.2)), 3, 85)
      if (!large || zoom > 1.4 || pins) {
        if (nearby.size <= 36) for (const id of nearby) prioritize(nodes[id])
        if (!large || zoom > 1.4) {
          for (const v of visible) if (v.type >= 2) prioritize(v)
          for (const v of visible) prioritize(v)
        }
      }
      const overview = large && zoom <= 1.4 && !pins
      if (overview && !busy) {
        const fronts = new Map()
        for (const v of visible) {
          if (!visibleNode(v)) continue
          const key = !v.type ? a.topic[v.id] : v.type === 3 ? v.index + 1 : v.type
          const score =
            Math.abs(Yp(v) - height / 2) / height -
            0.42 * Math.abs(Math.abs(X(v) - width / 2) / width - 0.218)
          const prior = fronts.get(key)
          if (
            (!v.type || fields.has("type") || fields.has("id")) &&
            (!prior ||
              (prior.node.type && !v.type) ||
              (!!prior.node.type === !!v.type && score > prior.score))
          )
            fronts.set(key, { score, node: v })
        }
        for (const { node } of fronts.values()) prioritize(node)
      }
      const blockers = []
      for (const v of visible) {
        if (large && !(v.type >= 2 || nearby.has(v.id) || (overview && candidates.has(v)))) continue
        if (!visibleNode(v)) continue
        const r = radius(v) + 2
        blockers.push({ x: X(v) - r, y: Yp(v) - r, w: r * 2, h: r * 2, node: v })
        if (blockers.length > 270) break
      }
      let tried = 0
      for (const v of candidates) {
        const primary = selected() === v || (!selected() && hot === v)
        if (labelRects.length >= maxLabels || ++tried > Math.max(60, maxLabels * 4)) break
        const size = primary
          ? phone
            ? 12
            : 13
          : clamp(Math.round((phone ? 10 : 11) + Math.log2(Math.max(0.6, zoom))), 10, 14)
        const { w, h, rows, line } = nodeText(v, primary, size)
        if (!rows.length || w > width - 8 || h > height - 8) continue
        const x = X(v),
          y = Yp(v),
          gap = radius(v) + (primary ? 10 : 6)
        const under = [x - w / 2, y + gap],
          above = [x - w / 2, y - gap - h]
        const left = [x - gap - w, y - h / 2],
          right = [x + gap, y - h / 2]
        const places = [
          under,
          above,
          left,
          right,
          [x - gap - w, y + gap],
          [x + gap, y + gap],
          [x - gap - w, y - gap - h],
          [x + gap, y - gap - h],
        ]
        const prefer = y < height * 0.38 ? [1, 0] : [0, 1]
        const sides = x < width / 2 ? [2, 3] : [3, 2]
        const choices = [
          ...(busy && lastPositions.has(v.id) ? [lastPositions.get(v.id)] : []),
          ...prefer,
          ...sides,
          4,
          5,
          6,
          7,
        ]
        if (overview) {
          const side = x < width / 2 ? 1 : -1
          const y0 = y < height / 2 ? y - gap - h - 12 : y + gap + 12
          places.push([x - w / 2, y0], [x - w / 2 + side * w * 0.4, y0])
          choices.unshift(8, 9)
        }
        if (small) {
          for (const distance of [18, 36]) {
            for (const k of [...prefer, ...sides]) {
              const [px, py] = places[k]
              choices.push(places.length)
              places.push([
                px + (k === 2 ? -distance : k === 3 ? distance : 0),
                py + (k === 0 ? distance : k === 1 ? -distance : 0),
              ])
            }
          }
        }
        let chosen, backup
        for (const k of choices) {
          if (!places[k]) continue
          const [px, py] = places[k]
          const box = { x: clamp(px, 5, width - w - 5), y: clamp(py, 5, height - h - 5), w, h, node: v, k }
          if (occupied.some((o) => intersects(box, o))) continue
          const dist = Math.hypot(clamp(x, box.x, box.x + w) - x, clamp(y, box.y, box.y + h) - y)
          if (dist < gap - 1) continue
          if (primary || hot === v || overview) backup ??= box
          if (blockers.some((o) => o.node !== v && intersects(box, o, 1))) continue
          chosen = box
          break
        }
        if (!chosen && (primary || hot === v || overview)) chosen = backup
        if (!chosen) continue
        lastPositions.set(v.id, chosen.k)
        occupied.push(chosen)
        labelRects.push(chosen)
        const leftX = Math.round(chosen.x) + 0.5,
          topY = Math.round(chosen.y) + 0.5
        const x2 = clamp(x, leftX + 6, leftX + w - 6),
          y2 = clamp(y, topY + 5, topY + h - 5)
        const length = Math.max(1, Math.hypot(x2 - x, y2 - y))
        ctx.beginPath()
        ctx.moveTo(x + ((x2 - x) * (gap - 4)) / length, y + ((y2 - y) * (gap - 4)) / length)
        ctx.lineTo(x2, y2)
        ctx.strokeStyle = primary ? "#153959" : "#7893ad"
        ctx.lineWidth = 1
        ctx.stroke()
        ctx.beginPath()
        ctx.roundRect(leftX, topY, w, h, primary ? 8 : 6)
        ctx.fillStyle = primary ? "#12365c" : "#fffffffa"
        ctx.fill()
        ctx.strokeStyle = primary ? "#12365c" : "#cadbec"
        ctx.stroke()
        ctx.textAlign = "left"
        ctx.textBaseline = "middle"
        for (let j = 0; j < rows.length; j++) {
          const row = rows[j]
          ctx.font = row.font
          ctx.fillStyle = primary
            ? row.kind === "pred"
              ? "#ffdb83"
              : "#fff"
            : row.kind === "pred"
              ? "#194b84"
              : row.kind === "key"
                ? "#122f51"
                : "#435e79"
          ctx.fillText(row.str, leftX + 8.5, topY + 5 + line * (j + 0.5))
        }
      }
    }
    function draw() {
      ctx.fillStyle = "#f5f9fe"
      ctx.fillRect(0, 0, width, height)
      labelRects.length = 0
      if (!visible.length) return
      if (spatial) project()
      const hot = hover || selected()
      const nearby = new Set(hot ? [hot.id, ...(adj.get(hot.id) || []).map((e) => other(e, hot).id)] : [])
      const main = hot && nearby.size < visible.length
      const mark = small || !!anchor()
      const focus = hot && !mark
      const zoom = scale / zoomStart
      if (spatial && !anchor() && links.length > 10000 && (orbit || (drag && moved) || pointers.size > 1))
        drawWires(focus)
      else if (!small && !anchor()) {
        for (const sem of [false, true]) {
          ctx.beginPath()
          for (const e of links) {
            if ((e.type === 6) !== sem) continue
            const x = X(e.from),
              z = Yp(e.from),
              u = X(e.to),
              b = Yp(e.to)
            if (
              (x < 0 && u < 0) ||
              (z < 0 && b < 0) ||
              (x > width && u > width) ||
              (z > height && b > height)
            )
              continue
            ctx.moveTo(x, z)
            ctx.lineTo(u, b)
          }
          ctx.lineWidth = sem ? 0.77 : 0.62
          ctx.strokeStyle = sem ? "#477bb3" : "#407d9d"
          ctx.globalAlpha =
            (sem ? 0.14 : 0.095) *
            (visible.length > 2000 ? 0.44 : 1) *
            (focus ? 0.32 : 1) *
            Math.min(2, zoom ** 0.35)
          ctx.stroke()
        }
      }
      ctx.globalAlpha = 1
      for (const e of mark ? links : hot ? adj.get(hot.id) || [] : []) {
        const c = e.type === 6 ? "#4e80bb" : color(e.from.type ? e.from : e.to)
        ctx.strokeStyle = ctx.fillStyle = c
        ctx.globalAlpha = mark && !small && visible.length > 60 ? 0.42 : 0.88
        ctx.lineWidth = small ? 1.7 : 1.25
        ctx.beginPath()
        ctx.moveTo(X(e.from), Yp(e.from))
        ctx.lineTo(X(e.to), Yp(e.to))
        ctx.stroke()
        arrow(e)
      }
      function drawNode(v) {
        const x = X(v),
          z = Yp(v),
          r = radius(v),
          chosen = hot === v
        if (x < -30 || z < -30 || x > width + 30 || z > height + 30) return
        ctx.globalAlpha =
          (main && !nearby.has(v.id) && !mark ? 0.26 : 1) *
          (spatial && !chosen ? Math.max(0.49, Math.min(1, 0.89 + (v.depth / focal) * 1.44)) : 1)
        if (chosen) {
          shape(v, r + 5)
          ctx.lineWidth = 2
          ctx.strokeStyle = "#103762"
          ctx.stroke()
        }
        if (spatial) bead(v, x, z, r)
        else {
          shape(v, r)
          ctx.fillStyle = color(v)
          ctx.fill()
          ctx.strokeStyle = "white"
          ctx.lineWidth = r > 6 ? 1.7 : 0.72
          ctx.stroke()
        }
        if (fields.has("id") && (v.type === 3 || (v.type === 2 && r >= 9))) {
          ctx.fillStyle = "white"
          ctx.textAlign = "center"
          ctx.textBaseline = "middle"
          ctx.font = "bold " + Math.min(13, Math.max(9, r * 0.95)) + 'px "Atkinson Hyperlegible", sans-serif'
          ctx.fillText(v.type === 3 ? v.short : v.name.slice(4), x, z + 0.8)
        }
      }
      for (const v of order) if (!nearby.has(v.id)) drawNode(v)
      if (hot) for (const v of order) if (v !== hot && nearby.has(v.id)) drawNode(v)
      if (hot) drawNode(hot)
      ctx.globalAlpha = 1
      paintLabels(hot, nearby, zoom)
    }

    // node inspector
    const pair = (key, value) => `<div><dt>${esc(key)}</dt><dd>${esc(value)}</dd></div>`
    function vector(values, name) {
      if (!values) return ""
      return `<details class="gxValues"><summary>${name} · ${values.length} values</summary><pre>${values.map((v, i) => String(i + 1).padStart(3, "0") + "  " + dec(v, 6)).join("\n")}</pre></details>`
    }
    function nodeLink(v, extra = "") {
      return `<button data-gn="${v.id}" class="gxNeighbor">${symbol(v.type)}<span><b>${esc(v.type === 0 ? v.short : v.name)}</b><small>${esc(v.type === 0 ? v.name : v.type === 1 ? v.short : v.caption)}</small></span><em>${esc(extra)}</em></button>`
    }
    function inspect() {
      const v = selected()
      panel.setAttribute("data-active", v?.short || "")
      byId(".gxPeek").hidden = !v
      if (v) byId(".gxPeek").textContent = v.short + " · Details ↓"
      if (!v) {
        const example = test ? a.ids.indexOf(payload.sample) : 0
        const pick = inView.has(example) ? nodes[example] : visible[0]
        panel.innerHTML = `<div class="gxPanelTitle">${icon("mouse-pointer-click")} Node inspector</div>
        <h3>Select a node</h3><p>Choose a node on the graph or search by title, project ID, scheme, topic or institution.</p>
        ${pick ? "<div class='gxKicker'>Explore a project or node</div>" + nodeLink(pick) : ""}
        <div class="gxKicker">Visible relations</div>${relationTable(links)}
        <p>Each membership counts in both directions. Similar titles send information to the target project.</p>`
        panel.scrollTop = 0
        return
      }
      const i = v.index
      let body = "",
        inputs = ""
      const projectIds = v.type ? [...new Set(v.links.map((e) => other(e, v).id))] : []
      if (v.type === 0) {
        const campus = a.institutions[a.campus[i]],
          pred = test ? yes(i) : null,
          actual = !!a.actual[i],
          refs = a.alignment[i]
        const title = a.titles[i], stats = network.projects[i]
        body = `<h3>${esc(title)}</h3><p>${esc(campus[1])} · ${esc(a.scheme[i])}</p>
        <div class="gxOutcome">${test ? `<div><span>Predicted</span><strong>${label(pred)}</strong></div>` : ""}<div><span>Observed</span><strong>${label(actual)}</strong></div></div>
        ${test ? `<div class="gxScore"><span>${errors[result(i)]}</span><b>${pct(prob[i], 2)}</b></div><p>${esc(model.Model)} · threshold ${pct(model.Threshold)} · rank #${ranking[i]} / ${num(n)} · score ${dec(D.score[s.model][i], 3)}</p>` : ""}
        <div class="gxActions">${action("inputs", "Input graph", "waypoints", "btn primary")}${action("focus", "All links", "", "btn")}${test ? action("detail", "Project details", "", "link") : ""}</div>
        ${stats ? `<div class="gxKicker">Title network · ${y}</div><dl>
        ${pair("Community", "C"+stats[3])}${pair("Degree", stats[4])}
        ${pair("Closeness", dec(stats[5],4))}${pair("Betweenness (est.)", dec(stats[6],6))}
        ${pair("Clustering", dec(stats[7],4))}${pair("Mean cosine", dec(stats[12],4))}</dl>` : ""}
        <div class="gxKicker">Project features</div><dl>
        ${pair("Title length", title.trim().split(/\s+/).length + " words")}
        ${pair("Primary topic", a.topic[i] + " · " + pct(a.weights[i]))}
        ${pair("Secondary topic", a.second[i] + " · " + pct(1 - a.weights[i]))}
        ${pair("Topic margin", dec(a.margins[i], 4))}
        ${pair("Guideline cosine", dec(refs[0], 4))}
        ${pair("Scheme margin", dec(refs[1], 4))}
        ${pair("Prior theme cosine", a.hasTheme[i] ? dec(refs[2], 4) : "Unavailable")}
        ${pair("Prior campus projects", campus[2])}${pair("Prior campus finalists", campus[3])}
        ${test ? pair("Domains", D.projects[i].Domains || "Unassigned") + pair("Methods", D.projects[i].Methods || "Unassigned") : ""}</dl>`
        inputs = vector(a.inputs?.[i], "Graph input")
      } else {
        const cnt = projectIds.filter((j) => a.actual[j]).length
        body = `<h3>${esc(v.name)}</h3>${v.caption ? `<p>${esc(v.caption)}</p>` : ""}
        <div class="gxActions">${action("focus", "Show linked projects", "network", "btn primary")}</div>
        <div class="gxKicker">Full cohort · ${y}</div><dl>
        ${pair("Linked projects", num(projectIds.length))}${pair("Actual finalists", num(cnt))}
        ${test ? pair("Predicted finalists", num(projectIds.filter(yes).length)) : ""}
        ${pair("Observed rate", projectIds.length ? pct(cnt / projectIds.length) : "—")}
        ${pair("Distinct schemes", new Set(projectIds.map((j) => a.scheme[j])).size)}
        ${pair("Institutions", new Set(projectIds.map((j) => a.campus[j])).size)}`
        if (v.type === 1) {
          const c = a.institutions[i]
          body +=
            pair("Source code", c[0]) +
            pair("Prior projects", c[2]) +
            pair("Prior finalists", c[3]) +
            pair("Authority", a.authority[projectIds[0]])
          inputs = vector(a.campusInputs?.[i], "Mean campus input")
        }
        if (v.type === 2) body += pair("Embedding index", i)
        if (v.type === 3) {
          body += pair("Center", "2022–2023 title embeddings")
          inputs = vector(payload.centers[i], "Topic center")
        }
        body += "</dl><p>Only project nodes have classification labels.</p>"
      }
      const outgoing = adj.get(v.id) || []
      panel.innerHTML = `<div class="gxPanelTitle">${symbol(v.type)} ${types[v.type]} · ${esc(v.short)}${action("clear", "Clear selection", "x", "gxIcon")}</div>${body}${inputs}
         <div class="gxKicker">Visible relations · ${num(outgoing.length)}</div>${relationTable(outgoing)}
         <div class="gxKicker">Connected nodes</div><div class="gxConnected"></div>`
      const seen = new Set(),
        connected = []
      for (const e of outgoing) {
        const u = other(e, v)
        if (seen.has(u.id)) continue
        seen.add(u.id)
        let hint = ""
        if (e.type === 6)
          hint =
            (outgoing.some((l) => l.from === e.to && l.to === e.from)
              ? "Both "
              : e.to === v
                ? "In "
                : "Out ") + dec(e.cos, 3)
        else if (!u.type) hint = test ? pct(prob[u.id], 1) : label(a.actual[u.id])
        connected.push(nodeLink(u, hint))
      }
      let count = 0
      const more = () => {
        count += 12
        byId(".gxConnected").innerHTML =
          connected.slice(0, count).join("") +
          (count < connected.length ? action("more", "Show more", "", "link") : "")
        const b = byId('[data-g="more"]')
        if (b) b.onclick = more
      }
      more()
      panel.scrollTop = 0
    }
    function relationTable(list) {
      const counts = relations.map(() => 0)
      for (const e of list) counts[e.type]++
      return "<dl>" + counts.map((n, i) => (n ? pair(relations[i], num(n)) : "")).join("") + "</dl>"
    }
    // pointer controls
    function zoom(k, x = width / 2, z = height / 2) {
      const next = Math.max(0.28 * zoomStart, Math.min(zoomStart * 22, scale * k))
      tx = x - ((x - tx) * next) / scale
      ty = z - ((z - ty) * next) / scale
      scale = next
      schedule()
    }
    function point(e) {
      const box = canvas.getBoundingClientRect()
      return [e.clientX - box.left, e.clientY - box.top]
    }
    function hit(x, z, touch = false) {
      let best = Infinity,
        pick = null
      for (const v of visible) {
        const dx = x - X(v),
          dy = z - Yp(v),
          dist = dx * dx + dy * dy
        const distance = dist / (spatial ? v.factor : 1)
        if (distance < best && dist < (radius(v) + (touch ? 9 : 4)) ** 2) {
          best = distance
          pick = v
        }
      }
      return pick
    }
    function choose(id, center = false) {
      spin(false)
      if (id !== null && !inView.has(id)) {
        const paintMode = f.color
        f = defaults(y)
        f.color = paintMode
        f.selected = id
        active(payload)
        return
      }
      f.selected = id
      hover = null
      tip.hidden = true
      if (center) {
        const v = nodes[id]
        tx = width / 2 - (spatial ? v.u : v.x) * scale
        ty = height / 2 - (spatial ? v.v : v.y) * scale
      }
      inspect()
      schedule()
    }
    function focusNode(node, mode) {
      if (!node) return
      const curr = f.color
      f = defaults(y)
      f.color = curr
      f.focus = f.selected = node.id
      f.scope = mode
      active(payload)
    }
    canvas.onpointerdown = (e) => {
      if (e.button !== 0) return
      e.preventDefault()
      spin(false)
      canvas.setPointerCapture(e.pointerId)
      const [x, z] = point(e)
      pointers.set(e.pointerId, [x, z])
      tip.hidden = true
      hover = null
      if (pointers.size === 1) {
        drag = {
          v: e.shiftKey ? null : labelAt(x, z) || hit(x, z, e.pointerType === "touch"),
          x,
          z,
          pan: e.shiftKey,
        }
        moved = false
        canvas.style.cursor = "grabbing"
      } else if (pointers.size === 2) {
        const [[a, b], [c, d]] = [...pointers.values()]
        pinch = Math.max(1, Math.hypot(a - c, b - d))
        pinchCenter = [(a + c) / 2, (b + d) / 2]
        drag = null
        moved = true
      }
    }
    canvas.onpointermove = (e) => {
      const [x, z] = point(e)
      if (pointers.has(e.pointerId)) pointers.set(e.pointerId, [x, z])
      if (pointers.size > 1) {
        const [[a, b], [c, d]] = [...pointers.values()]
        const dist = Math.max(1, Math.hypot(a - c, b - d))
        const mx = (a + c) / 2,
          my = (b + d) / 2
        if (pinchCenter) {
          tx += mx - pinchCenter[0]
          ty += my - pinchCenter[1]
        }
        pinchCenter = [mx, my]
        zoom(dist / pinch, mx, my)
        pinch = dist
        return
      }
      if (drag) {
        const dx = x - drag.x,
          dy = z - drag.z
        if (!moved && Math.hypot(dx, dy) < 3) return
        moved = true
        if (drag.v) {
          shiftNode(drag.v, dx, dy)
        } else if (spatial && !drag.pan) {
          rotate(dx, dy)
        } else {
          tx += dx
          ty += dy
        }
        drag.x = x
        drag.z = z
        schedule()
        return
      }
      if (e.pointerType === "touch" || orbit) return
      if (labelAt(x, z)) {
        tip.hidden = true
        canvas.style.cursor = "pointer"
        return
      }
      const v = hit(x, z)
      if (v !== hover) {
        hover = v
        schedule()
      }
      canvas.style.cursor = v ? "pointer" : "grab"
      tip.hidden = !v
      if (v) {
        tip.textContent = v.type
          ? v.name + " · " + types[v.type]
          : v.short +
            " · " +
            (test ? "Predicted " + label(yes(v.id)) + " (" + pct(prob[v.id]) + ") · " : "") +
            "Observed " +
            label(a.actual[v.id]) +
            " · " +
            v.name
        tip.style.left = Math.max(5, Math.min(width - tip.offsetWidth - 6, x + 14)) + "px"
        tip.style.top =
          Math.max(5, z + tip.offsetHeight + 24 > height ? z - tip.offsetHeight - 15 : z + 16) + "px"
      }
    }
    canvas.onpointerleave = () => {
      hover = null
      tip.hidden = true
      schedule()
    }
    canvas.onpointerup = canvas.onpointercancel = (e) => {
      if (e.type === "pointerup" && drag && !moved) choose(drag.v?.id ?? null)
      pointers.delete(e.pointerId)
      drag = null
      schedule()
      canvas.style.cursor = "grab"
    }
    canvas.ondblclick = (e) => {
      const v = labelAt(...point(e)) || hit(...point(e))
      if (v) focusNode(v, v.type ? "links" : "inputs")
      else fit()
    }
    canvas.onwheel = (e) => {
      e.preventDefault()
      if (orbit) spin(false)
      zoom(Math.exp(-Math.max(-240, Math.min(240, e.deltaY)) * 0.0018), ...point(e))
    }
    canvas.onkeydown = (e) => {
      const dx = { ArrowLeft: 35, ArrowRight: -35 }[e.key] || 0,
        dy = { ArrowUp: 35, ArrowDown: -35 }[e.key] || 0
      if (dx || dy) {
        e.preventDefault()
        spin(false)
        if (spatial && !e.shiftKey) {
          rotate(-dx, -dy)
          return
        }
        tx += dx
        ty += dy
        schedule()
      }
      if (e.key === "+" || e.key === "=") zoom(1.32)
      if (e.key === "-") zoom(1 / 1.32)
      if (e.key === "0") fit()
    }
    function results() {
      const q = find.value.trim().toLowerCase()
      const found = q
        ? nodes
            .filter((u) => u.search.includes(q))
            .sort((a, b) => Number(inView.has(b.id)) - Number(inView.has(a.id)) || b.type - a.type)
            .slice(0, 14)
        : []
      matches.innerHTML =
        found.map((v) => nodeLink(v, inView.has(v.id) ? "" : "Full graph")).join("") ||
        "<p>No matching nodes</p>"
      matches.hidden = !q
    }
    find.oninput = results
    find.onfocus = results
    find.onkeydown = (e) => {
      if (e.key === "Escape") {
        matches.hidden = true
        e.preventDefault()
      }
      if (e.key === "Enter") {
        e.preventDefault()
        matches.querySelector("button")?.click()
      }
      if (e.key === "ArrowDown") {
        e.preventDefault()
        matches.querySelector("button")?.focus()
      }
    }
    host.onfocusout = (e) => {
      if (!e.relatedTarget?.closest(".gxSearch")) matches.hidden = true
    }
    function save() {
      if (orbit) spin(false)
      draw()
      const link = document.createElement("a")
      const out = document.createElement("canvas"),
        g = out.getContext("2d")
      out.width = canvas.width
      out.height = canvas.height + Math.round(95 * dpr)
      g.fillStyle = "#f5f9fe"
      g.fillRect(0, 0, out.width, out.height)
      g.drawImage(canvas, 0, Math.round(55 * dpr))
      g.scale(dpr, dpr)
      g.fillStyle = "#12345d"
      g.font = "bold 16px sans-serif"
      g.fillText(
        "PKMGraph  /  " + y + "  /  " + (test ? model.Model : "Observed outcomes"),
        14,
        21,
        width - 28,
      )
      g.font = "13px sans-serif"
      g.fillText(
        byId(".gxCounts").textContent +
          "  ·  " +
          (test
            ? f.color === "pred"
              ? "Predicted"
              : f.color === "errors"
                ? "Classification result"
                : "Observed"
            : "Observed"),
        14,
        43,
        width - 28,
      )
      g.fillText(
        f.color === "errors" ? "Blue TP · Gold FP · Purple FN · Gray TN" : "Blue finalist · Gray funded only",
        14,
        height + 72,
        width - 28,
      )
      g.fillText(
        "Teal square  Institution    /    Violet hexagon  Scheme    /    Gold diamond  Topic",
        14,
        height + 90,
        width - 28,
      )
      link.href = out.toDataURL("image/png")
      link.download = "PKMGraph_" + y + ".png"
      link.click()
    }
    host.onclick = (e) => {
      const b = e.target.closest("button")
      if (!e.target.closest(".gxSearch")) matches.hidden = true
      if (!e.target.closest(".gxRelations")) byId(".gxRelations").open = false
      if (!b) return
      if (b.dataset.labels) {
        const mode = b.dataset.labels
        fields.clear()
        if (mode !== "none")
          for (const key of mode === "all" ? options.map((o) => o[0]) : defaultFields) fields.add(key)
        updateLabels()
        return
      }
      if (b.dataset.gt != null) {
        const i = +b.dataset.gt
        f.types[i] = !f.types[i]
        if (anchor()?.type === i) {
          f.focus = null
          f.scope = "all"
        }
        filter()
        return
      }
      if (b.dataset.gn != null) {
        const src = b.closest(".gxMatches")
        find.value = ""
        matches.hidden = true
        choose(+b.dataset.gn, !!src)
        return
      }
      if (b.dataset.view) {
        const enable = b.dataset.view === "3d"
        if (spatial !== enable) {
          spatial = enable
          hover = null
          tip.hidden = true
          modeUI()
          layout()
          fit()
        }
        return
      }
      const op = b.dataset.g
      if (op === "orbit") spin(!orbit)
      if (op === "peek") panel.scrollIntoView({ behavior: s.motion ? "smooth" : "instant", block: "nearest" })
      if (op === "in") zoom(1.4)
      if (op === "out") zoom(1 / 1.4)
      if (op === "fit") fit()
      if (op === "save") save()
      if (op === "example") focusNode(nodes[Math.max(0, a.ids.indexOf(payload.sample))], "inputs")
      if (op === "clear") choose(null)
      if (op === "detail" && isProject(f.selected)) openProject(f.selected)
      if (op === "focus" || op === "inputs") focusNode(selected(), op === "inputs" ? op : "links")
      if (op === "all") {
        f.focus = null
        f.scope = "all"
        filter()
      }
      if (op === "reset") {
        f = defaults(y)
        active(payload)
      }
      if (op === "expand") {
        host.classList.toggle("gxWide")
        const wide = host.classList.contains("gxWide")
        b.title = wide ? "Restore layout" : "Expand graph"
        b.setAttribute("aria-label", b.title)
        b.innerHTML = icon(wide ? "x" : "expand", 17)
      }
      if (op === "export")
        download(
          visible
            .filter((v) => !v.type)
            .map(({ id: i }) => ({
              Year: y,
              ID: a.ids[i],
              Title: a.titles[i],
              Institution: a.institutions[a.campus[i]][1],
              Scheme: a.scheme[i],
              Topic: a.topic[i],
              Observed: a.actual[i],
              ...(test
                ? {
                    Model: model.Model,
                    Threshold: model.Threshold,
                    Probability: prob[i],
                    Predicted: Number(yes(i)),
                    Result: result(i),
                    Rank: ranking[i],
                  }
                : {}),
            })),
          "graph_" + y,
        )
    }
    host.onchange = (e) => {
      const el = e.target
      if (el.dataset.label) {
        if (el.checked) fields.add(el.dataset.label)
        else fields.delete(el.dataset.label)
        updateLabels()
        return
      }
      if (el.dataset.gr != null) {
        f.relations[+el.dataset.gr] = el.checked
        filter()
        return
      }
      const key = el.dataset.gfield
      if (!key) return
      if (key === "year") {
        f = defaults(+el.value)
        if (cache.has(f.year)) active(cache.get(f.year))
        else {
          cleanup()
          host.innerHTML =
            '<section class="card gxLoad" role="status">Loading the ' + f.year + " graph…</section>"
          request(f.year)
        }
        return
      }
      f[key] = el.value
      if (key !== "color") {
        f.focus = null
        f.scope = "all"
      }
      filter()
    }
    function escape(e) {
      if (e.key === "Escape") {
        if (labelPanel.open) {
          labelPanel.open = false
          summary.focus()
          return
        }
        if (host.classList.contains("gxWide")) byId('[data-g="expand"]').click()
        matches.hidden = true
        byId(".gxRelations").open = false
      }
    }
    const observer = new ResizeObserver(resize)
    observer.observe(stage)
    document.addEventListener("keydown", escape)
    document.addEventListener("pointerdown", closeLabels, true)
    document.addEventListener("focusin", closeLabels, true)
    function cleanup() {
      disposed = true
      cancelAnimationFrame(frame)
      observer.disconnect()
      host.onclick = host.onchange = host.onfocusout = null
      document.removeEventListener("keydown", escape)
      document.removeEventListener("pointerdown", closeLabels, true)
      document.removeEventListener("focusin", closeLabels, true)
    }
    updateLabels()
    modeUI()
    filter()
    resize()
    return cleanup
  }
  return { page, mount, receive, jump, resetYear: (year) => { f = defaults(year) } }
}
