/* AgentsMeristem Console — a single-page root-cause product over the real engine.
   No build step: vanilla JS + Cytoscape (lineage graph) + Lucide (icons). */

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const h = (html) => {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstChild;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = (p, opts) => fetch(p, opts).then((r) => r.json());
const icons = () => window.lucide && window.lucide.createIcons();

// ── shared state ──
const store = { symptoms: [], overview: null, cache: {} };
const SEV = { P1: { label: "P1 · High", cls: "sev-high" }, P2: { label: "P2 · Medium", cls: "sev-med" }, P3: { label: "P3 · Low", cls: "sev-low" } };

// ── tiny hash router ──
const routes = {};
const route = (name, fn) => (routes[name] = fn);
function currentRoute() {
  const raw = (location.hash || "#/overview").slice(2);
  const [name, ...rest] = raw.split("/");
  return { name: name || "overview", arg: rest.join("/") };
}
async function render() {
  const { name, arg } = currentRoute();
  const fn = routes[name] || routes.overview;
  $$("#railnav a").forEach((a) => a.classList.toggle("active", a.dataset.view === name));
  const view = $("#view");
  view.classList.add("fading");
  await sleep(60);
  view.innerHTML = "";
  view.classList.remove("fading");
  await fn(view, arg);
  icons();
}
window.addEventListener("hashchange", render);

// ── chrome helpers ──
function setCrumbs(...parts) {
  $("#crumbs").innerHTML = parts.map((p, i) => (i ? `<span class="sep">/</span>` : "") + `<span>${esc(p)}</span>`).join("");
}
async function refreshChrome() {
  try {
    const ov = await api("/api/overview");
    store.overview = ov;
    $("#navOpen").textContent = ov.open || "";
    $("#navOpen").style.display = ov.open ? "" : "none";
  } catch (e) {
    /* leave chrome as-is */
  }
}
async function probeHealth() {
  const el = $("#railHealth");
  try {
    const r = await fetch("/api/overview");
    if (!r.ok) throw new Error();
    el.innerHTML = `<span class="dot-live ok"></span> DataHub connected`;
  } catch {
    el.innerHTML = `<span class="dot-live bad"></span> DataHub offline`;
  }
}

// ── reusable bits ──
const sevBadge = (s) => `<span class="badge ${SEV[s]?.cls || "sev-low"}">${SEV[s]?.label || s}</span>`;
const statusBadge = (st) =>
  st === "resolved"
    ? `<span class="badge st-resolved"><i data-lucide="check"></i> Resolved</span>`
    : `<span class="badge st-open"><i data-lucide="circle-dot"></i> Open</span>`;
const kindIcon = (k) => (k === "freshness" ? "clock-alert" : "shield-alert");

function statTile({ icon, label, value, sub, tone = "" }) {
  return `<div class="tile ${tone}">
    <div class="tile-ico"><i data-lucide="${icon}"></i></div>
    <div class="tile-body">
      <div class="tile-val">${value}</div>
      <div class="tile-label">${esc(label)}</div>
      ${sub ? `<div class="tile-sub">${sub}</div>` : ""}
    </div>
  </div>`;
}

function relTime(iso) {
  if (!iso) return "";
  const d = (Date.now() - new Date(iso).getTime()) / 1000;
  if (d < 60) return "just now";
  if (d < 3600) return `${Math.floor(d / 60)}m ago`;
  if (d < 86400) return `${Math.floor(d / 3600)}h ago`;
  return `${Math.floor(d / 86400)}d ago`;
}

/* ════════════════════════ OVERVIEW ════════════════════════ */
route("overview", async (view) => {
  setCrumbs("Overview");
  const ov = await api("/api/overview").catch(() => null);
  store.overview = ov;
  if (!ov) {
    view.innerHTML = `<div class="banner err"><i data-lucide="triangle-alert"></i> Backend unreachable.</div>`;
    return;
  }
  const p1 = ov.by_severity?.P1 || 0;
  const cov = ov.coverage;
  const assetsVal = cov ? cov.assets : "—";
  const assetsSub = cov
    ? `${ov.pipelines.length} pipelines · ${cov.edges} lineage edges`
    : "DataHub offline";
  view.innerHTML = `
    <div class="page-head">
      <div>
        <h1>Data reliability overview</h1>
        <p class="muted">Lineage-native root-cause across your monitored pipelines.</p>
      </div>
      <a class="btn primary" href="#/incidents"><i data-lucide="siren"></i> Triage incidents</a>
    </div>

    <div class="tiles">
      ${statTile({ icon: "siren", label: "Open incidents", value: ov.open, sub: `${p1} at P1`, tone: ov.open ? "warn" : "good" })}
      ${statTile({ icon: "circle-check-big", label: "Root causes localized", value: ov.resolved, sub: "written back to DataHub", tone: "good" })}
      ${statTile({ icon: "boxes", label: "Assets monitored", value: assetsVal, sub: assetsSub })}
      ${statTile({ icon: "shield-check", label: "Data egress", value: "0", sub: "runs local", tone: "good" })}
    </div>

    <div class="grid-2">
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="chart-column"></i> Open incidents by severity</h2>
          <span class="muted sm">${ov.open} open</span></div>
        <div id="sevChart"></div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="network"></i> Lineage coverage</h2>
          ${cov ? `<span class="muted sm">depth ${cov.max_depth} hops</span>` : ""}</div>
        <div id="covChart"></div>
      </section>
    </div>

    <div class="grid-2">
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="siren"></i> Incident queue</h2><a class="link" href="#/incidents">View all →</a></div>
        <div id="ovQueue" class="stack"></div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="activity"></i> Activity</h2></div>
        <div id="ovActivity" class="feed"></div>
      </section>
    </div>

    <section class="panel">
      <div class="panel-head"><h2><i data-lucide="scan-search"></i> How it localizes a cause</h2></div>
      <div class="method">
        <div class="method-step"><span class="mn">1</span><b>Walk lineage</b><p>Traverse the DataHub graph upstream from the symptom.</p></div>
        <i data-lucide="chevron-right"></i>
        <div class="method-step"><span class="mn">2</span><b>Probe real data</b><p>Read the actual table at each stage — staleness/defects invisible in metadata.</p></div>
        <i data-lucide="chevron-right"></i>
        <div class="method-step"><span class="mn">3</span><b>Localize the break</b><p>Pin the first stage where the signal breaks — not the report, not the raw source.</p></div>
        <i data-lucide="chevron-right"></i>
        <div class="method-step"><span class="mn">4</span><b>Write it back</b><p>Raise a DataHub incident so the next agent inherits the finding.</p></div>
      </div>
    </section>`;

  // incident queue (top 3)
  const q = $("#ovQueue");
  ov.incidents.slice(0, 3).forEach((s) => {
    const row = h(`<a class="qrow" href="#/incidents/${s.id}">
      <span class="q-ico ${s.kind}"><i data-lucide="${kindIcon(s.kind)}"></i></span>
      <span class="q-main"><b>${esc(s.title)}</b><span class="muted">${esc(s.platform)} · ${esc(s.impact)}</span></span>
      <span class="q-right">${sevBadge(s.severity)} ${statusBadge(s.status)}</span>
    </a>`);
    q.appendChild(row);
  });

  const feed = $("#ovActivity");
  if (!ov.activity.length) {
    feed.innerHTML = `<div class="muted feed-empty">No activity yet — open an incident to triage it.</div>`;
  } else {
    ov.activity.forEach((a) => {
      const ico = a.kind === "writeback" ? "upload" : "search";
      feed.appendChild(h(`<div class="fitem"><span class="f-ico ${a.kind}"><i data-lucide="${ico}"></i></span>
        <span class="f-main">${esc(a.text)}<span class="f-time">${relTime(a.at)}</span></span></div>`));
    });
  }

  renderSeverityChart($("#sevChart"), ov);
  renderCoverageChart($("#covChart"), ov.coverage);
});

const SEV_META = [
  { key: "P1", label: "P1 · High", color: "var(--red)" },
  { key: "P2", label: "P2 · Medium", color: "var(--amber)" },
  { key: "P3", label: "P3 · Low", color: "var(--text-mute)" },
];
function renderSeverityChart(host, ov) {
  const counts = ov.by_severity || {};
  const total = SEV_META.reduce((n, m) => n + (counts[m.key] || 0), 0);
  if (!total) {
    host.innerHTML = `<div class="muted feed-empty"><i data-lucide="party-popper"></i> No open incidents — all clear.</div>`;
    return;
  }
  const bar = SEV_META.filter((m) => counts[m.key])
    .map((m) => `<span style="width:${((counts[m.key] / total) * 100).toFixed(1)}%;background:${m.color}"></span>`)
    .join("");
  const legend = SEV_META.map(
    (m) => `<div class="lg-row"><span class="lg-dot" style="background:${m.color}"></span>
      <span class="lg-lbl">${m.label}</span><span class="lg-val">${counts[m.key] || 0}</span></div>`
  ).join("");
  host.innerHTML = `<div class="stackbar">${bar}</div><div class="lg-list">${legend}</div>`;
}

function renderCoverageChart(host, cov) {
  if (!cov) {
    host.innerHTML = `<div class="muted feed-empty"><i data-lucide="unplug"></i> DataHub offline — start it on :8080 to measure coverage.</div>`;
    return;
  }
  const max = Math.max(...cov.by_platform.map((p) => p.assets), 1);
  const bars = cov.by_platform
    .map(
      (p) => `<div class="cov-row"><span class="cov-name">${esc(p.platform)}</span>
        <span class="cov-track"><span class="cov-fill" style="width:${((p.assets / max) * 100).toFixed(0)}%"></span></span>
        <span class="cov-val">${p.assets}</span></div>`
    )
    .join("");
  host.innerHTML = `
    <div class="cov-top">
      <div><span class="cov-big">${cov.assets}</span><span class="muted"> assets</span></div>
      <div class="cov-sub"><span><b>${cov.edges}</b> edges</span><span><b>${cov.max_depth}</b> max hops</span></div>
    </div>
    <div class="cov-bars">${bars}</div>`;
}

/* ════════════════════════ INCIDENTS LIST ════════════════════════ */
async function renderIncidentsList(view) {
  setCrumbs("Incidents");
  const syms = await api("/api/symptoms");
  store.symptoms = syms;
  view.innerHTML = `
    <div class="page-head">
      <div><h1>Incidents</h1><p class="muted">Symptoms you'd be paged about — click one to trace the root cause.</p></div>
    </div>
    <div class="panel table-panel">
      <table class="tbl">
        <thead><tr>
          <th>Severity</th><th>Incident</th><th>Platform</th><th>Type</th><th>Status</th><th></th>
        </tr></thead>
        <tbody id="tbody"></tbody>
      </table>
    </div>`;
  const tb = $("#tbody");
  syms.forEach((s) => {
    const tr = h(`<tr class="trow">
      <td>${sevBadge(s.severity)}</td>
      <td><div class="cell-title"><span class="q-ico ${s.kind}"><i data-lucide="${kindIcon(s.kind)}"></i></span>
        <div><b>${esc(s.title)}</b><div class="muted sm">${esc(s.detail)}</div></div></div></td>
      <td><span class="chip">${esc(s.platform)}</span></td>
      <td class="muted">${esc(s.kind)}</td>
      <td>${statusBadge(s.status)}</td>
      <td class="ta-r"><i data-lucide="chevron-right" class="muted"></i></td>
    </tr>`);
    tr.addEventListener("click", () => (location.hash = `#/incidents/${s.id}`));
    tb.appendChild(tr);
  });
}

/* ════════════════════════ INCIDENT DETAIL (triage + graph) ════════════════════════ */
const STEP_LABELS = ["Detect anomaly", "Trace lineage", "Probe data signals", "Localize root cause", "Ready to write back"];
const stepsHtml = (active) =>
  `<div class="steps">${STEP_LABELS.map(
    (l, i) => `<span class="step ${i < active ? "done" : ""} ${i === active ? "on" : ""}">
      <span class="sdot">${i < active ? "✓" : i + 1}</span>${l}</span>`
  ).join("")}</div>`;

async function renderIncidentDetail(view, arg) {
  const syms = store.symptoms.length ? store.symptoms : await api("/api/symptoms");
  store.symptoms = syms;
  const s = syms.find((x) => x.id === arg);
  if (!s) return renderIncidentsList(view);
  setCrumbs("Incidents", s.title);

  view.innerHTML = `
    <div class="page-head">
      <div class="ph-left">
        <a class="back" href="#/incidents"><i data-lucide="arrow-left"></i></a>
        <div>
          <h1>${esc(s.title)}</h1>
          <p class="muted">${sevBadge(s.severity)} <span class="chip">${esc(s.platform)}</span> · owner <b>${esc(s.owner)}</b></p>
        </div>
      </div>
      <div id="detStatus">${statusBadge(s.status)}</div>
    </div>

    <div class="banner sym"><i data-lucide="${kindIcon(s.kind)}"></i>
      <div><b>Symptom.</b> ${esc(s.detail)} <span class="muted">Impact: ${esc(s.impact)}</span></div></div>

    <div id="stepbar">${stepsHtml(0)}</div>

    <div class="grid-detail">
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="workflow"></i> Lineage · root-cause path</h2>
          <span class="muted sm">symptom → source (upstream)</span></div>
        <div id="graph" class="graph"></div>
        <div id="legend" class="legend">
          <span><i class="lg root"></i> root cause</span>
          <span><i class="lg carrying"></i> carrying symptom</span>
          <span><i class="lg healthy"></i> healthy source</span>
        </div>
      </section>
      <aside class="panel side">
        <div class="panel-head"><h2><i data-lucide="gavel"></i> Diagnosis</h2></div>
        <div id="verdict" class="verdict-slot"><div class="muted"><span class="spinner"></span> tracing…</div></div>
        <div id="evidence"></div>
        <div id="wbzone"></div>
      </aside>
    </div>`;

  // animate step chips while the real request runs
  const reqP = api("/api/triage", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ urn: s.urn, symptom: s.symptom }),
  });
  for (let i = 1; i <= 3; i++) {
    await sleep(480);
    $("#stepbar").innerHTML = stepsHtml(i);
    icons();
  }
  let res;
  try {
    res = await reqP;
  } catch (e) {
    $("#verdict").innerHTML = `<div class="banner err"><i data-lucide="triangle-alert"></i> Triage failed. Is DataHub running on :8080?</div>`;
    icons();
    return;
  }
  $("#stepbar").innerHTML = stepsHtml(4);
  store.cache[s.id] = res;
  renderGraph(res);
  renderDiagnosis(s, res);
  icons();
}

route("incidents", async (view, arg) => (arg ? renderIncidentDetail(view, arg) : renderIncidentsList(view)));

/* Cytoscape lineage graph */
function renderGraph(res) {
  const stages = res.stages || [];
  const colors = { root: "#e24b4a", carrying: "#c98a1e", healthy: "#5a9e3a" };
  const elements = [];
  stages.forEach((st, i) => {
    elements.push({
      data: {
        id: st.urn,
        name: st.name,
        role: { root: "ROOT CAUSE", carrying: "carrying", healthy: "source" }[st.verdict] || st.verdict,
        signal: st.signal,
        verdict: st.verdict,
        hop: st.hop,
      },
    });
    if (i > 0) {
      // upstream: previous stage (nearer symptom) depends on this one
      elements.push({ data: { id: `e${i}`, source: stages[i].urn, target: stages[i - 1].urn } });
    }
  });

  const cy = cytoscape({
    container: $("#graph"),
    elements,
    userZoomingEnabled: false,
    userPanningEnabled: true,
    autoungrabify: true,
    style: [
      {
        selector: "node",
        style: {
          shape: "round-rectangle",
          width: 190,
          height: 74,
          "background-color": "#161b23",
          "border-width": 2,
          "border-color": (n) => colors[n.data("verdict")] || "#2a323d",
          label: (n) => `${n.data("role")}\n${n.data("name")}\n${n.data("signal")}`,
          "text-wrap": "wrap",
          "text-max-width": 170,
          "text-valign": "center",
          "text-halign": "center",
          color: "#e6edf3",
          "font-size": 10,
          "font-family": "ui-monospace, Consolas, monospace",
          "line-height": 1.35,
          "text-margin-y": 0,
        },
      },
      {
        selector: 'node[verdict="root"]',
        style: {
          "background-color": "#2a1416",
          "border-width": 3,
          "underlay-color": "#e24b4a",
          "underlay-padding": 10,
          "underlay-opacity": 0.35,
        },
      },
      {
        selector: "edge",
        style: {
          width: 2.5,
          "line-color": "#3a4552",
          "target-arrow-color": "#3a4552",
          "target-arrow-shape": "triangle",
          "curve-style": "bezier",
          "arrow-scale": 1.1,
        },
      },
    ],
    layout: { name: "breadthfirst", directed: true, spacingFactor: 1.35, orientation: "horizontal" },
  });
  // horizontal left-to-right: breadthfirst is top-down; rotate by transposing positions
  cy.nodes().forEach((n) => {
    const p = n.position();
    n.position({ x: p.y * 1.15, y: p.x * 0.5 });
  });
  // resize + fit on the next frame so we measure the container after layout settles
  const fit = () => {
    cy.resize();
    cy.fit(undefined, 30);
  };
  fit();
  requestAnimationFrame(fit);
  window.addEventListener("resize", () => cy.fit(undefined, 30), { once: false });

  cy.on("tap", "node", (evt) => {
    const d = evt.target.data();
    $("#verdict").scrollIntoView({ behavior: "smooth", block: "nearest" });
    flashStage(d);
  });
}

function flashStage(d) {
  const box = h(`<div class="stage-pop ${d.verdict}"><b>${esc(d.name)}</b>
    <span class="muted">hop ${d.hop} · ${esc(d.role)}</span><div>${esc(d.signal)}</div></div>`);
  const slot = $("#evidence");
  const old = $(".stage-pop", slot);
  if (old) old.remove();
  slot.prepend(box);
  icons();
}

function renderDiagnosis(s, res) {
  const diagnosed = res.status === "diagnosed";
  const v = $("#verdict");
  if (diagnosed) {
    v.innerHTML = `<div class="rc-card">
        <div class="rc-name"><i data-lucide="target"></i> ${esc(res.root_name)}</div>
        <div class="conf"><div class="conf-bar"><span style="width:${(res.confidence * 100).toFixed(0)}%"></span></div>
          <span>${(res.confidence * 100).toFixed(0)}% confidence</span></div>
        <p class="rc-action">${esc(res.suggested_action || "")}</p>
      </div>`;
  } else {
    v.innerHTML = `<div class="banner warn"><i data-lucide="info"></i> Lineage traced — no data-level signal configured for this asset.</div>`;
  }

  // evidence list
  const ev = $("#evidence");
  const items = (res.evidence || []).slice(0, 6);
  if (items.length) {
    ev.innerHTML = `<h3 class="side-h">Evidence</h3>` + items.map((e) => `
      <div class="ev"><i data-lucide="dot" class="ev-dot"></i>
        <div><code>${esc((e.asset_urn || "").split(",")[1] || e.asset_urn || "")}</code>
        <div class="muted sm">${esc(e.detail || "")}</div></div></div>`).join("");
  }

  // write-back
  const zone = $("#wbzone");
  if (diagnosed && s.status !== "resolved") {
    const btn = h(`<button class="btn primary full"><i data-lucide="upload"></i> Write incident back to DataHub</button>`);
    btn.addEventListener("click", () => writeback(s, res, btn));
    zone.appendChild(btn);
  } else if (s.status === "resolved") {
    zone.innerHTML = resolvedBanner(s.resolution?.incident_urn);
  }
}

const resolvedBanner = (inc) => `<div class="result-ok"><i data-lucide="check-check"></i>
  <div>Incident live in DataHub — the finding lives on the asset; the next agent inherits it.
  <div class="inc">${esc(inc || "")}</div></div></div>`;

async function writeback(s, res, btn) {
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span> writing…`;
  try {
    const w = await api("/api/writeback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        urn: s.urn,
        root_cause_urn: res.root_cause_urn,
        verdict: res.suggested_action,
        confidence: res.confidence,
        incident_type: res.incident_type || "CUSTOM",
        evidence: res.evidence,
      }),
    });
    btn.replaceWith(h(resolvedBanner(w.incident_urn)));
    $("#detStatus").innerHTML = statusBadge("resolved");
    s.status = "resolved";
    icons();
    refreshChrome();
  } catch (e) {
    btn.disabled = false;
    btn.innerHTML = `<i data-lucide="upload"></i> Write incident back to DataHub`;
    icons();
    alert("Write-back failed: " + e);
  }
}

/* ════════════════════════ LINEAGE (global) ════════════════════════ */
route("lineage", async (view) => {
  setCrumbs("Lineage");
  const syms = store.symptoms.length ? store.symptoms : await api("/api/symptoms");
  view.innerHTML = `
    <div class="page-head"><div><h1>Lineage explorer</h1>
      <p class="muted">Pick a monitored asset to walk its upstream graph and probe each stage.</p></div></div>
    <div class="cards-3">${syms.map((s) => `
      <a class="pick-card" href="#/incidents/${s.id}">
        <span class="q-ico ${s.kind}"><i data-lucide="${kindIcon(s.kind)}"></i></span>
        <b>${esc(s.title)}</b>
        <span class="muted sm">${esc(s.platform)} · ${esc(s.kind)}</span>
        <span class="link">Trace upstream →</span>
      </a>`).join("")}</div>`;
});

/* ════════════════════════ CONNECT AN AGENT (MCP) ════════════════════════ */
const MCP_SNIPPET = `{
  "mcpServers": {
    "agentsmeristem": {
      "command": "python",
      "args": ["-m", "agentsmeristem_mcp"],
      "env": { "DATAHUB_GMS_URL": "http://localhost:8080" }
    }
  }
}`;
route("connect", async (view) => {
  setCrumbs("Connect an agent");
  view.innerHTML = `
    <div class="page-head"><div><h1>Connect an agent</h1>
      <p class="muted">The console is one way to use it. The point: any agent plugs into the same four tools over MCP.</p></div></div>
    <div class="grid-2">
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="terminal"></i> MCP config</h2>
          <button class="btn small" id="copyMcp"><i data-lucide="copy"></i> Copy</button></div>
        <pre class="code" id="mcpCode">${esc(MCP_SNIPPET)}</pre>
        <p class="muted sm">Drop this into Claude, Cursor, Cline, or Goose — they get the same capability.</p>
      </section>
      <section class="panel">
        <div class="panel-head"><h2><i data-lucide="wrench"></i> Four tools</h2></div>
        <div class="stack">
          ${[["route", "trace_root_cause", "Walk lineage + probe data → localize the break."],
            ["gauge", "assess_impact", "Walk forward lineage → who breaks if you change this."],
            ["history", "trace_provenance", "Trace to source → an auditable data trail."],
            ["upload", "record_finding", "Write the finding back to DataHub as an incident."]]
            .map(([i, n, d]) => `<div class="tool"><span class="q-ico"><i data-lucide="${i}"></i></span>
              <div><code>${n}</code><div class="muted sm">${d}</div></div></div>`).join("")}
        </div>
      </section>
    </div>`;
  $("#copyMcp").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(MCP_SNIPPET); } catch {}
    const b = $("#copyMcp");
    b.innerHTML = `<i data-lucide="check"></i> Copied`;
    icons();
    setTimeout(() => { b.innerHTML = `<i data-lucide="copy"></i> Copy`; icons(); }, 1400);
  });
});

/* ════════════════════════ SETTINGS ════════════════════════ */
route("settings", async (view) => {
  setCrumbs("Settings");
  const ov = store.overview || (await api("/api/overview").catch(() => ({})));
  view.innerHTML = `
    <div class="page-head"><div><h1>Settings</h1><p class="muted">Connections and runtime for this console.</p></div></div>
    <div class="panel">
      <div class="kv"><span>DataHub GMS</span><code>${esc(ov.gms_url || "http://localhost:8080")}</code></div>
      <div class="kv"><span>Detection</span><span>${esc(ov.detection || "lineage + data probe")}</span></div>
      <div class="kv"><span>Data egress</span><span class="ok-txt"><i data-lucide="shield-check"></i> ${esc(ov.egress || "0 — runs local")}</span></div>
      <div class="kv"><span>Pipelines</span><span>${(ov.pipelines || []).map((p) => `<span class="chip">${esc(p)}</span>`).join(" ")}</span></div>
      <div class="kv"><span>License</span><span>Apache-2.0 · <a href="https://github.com/Vector897/AgentsMeristem">source</a></span></div>
    </div>`;
});

/* ── boot ── */
(async function boot() {
  probeHealth();
  await refreshChrome();
  await render();
  icons();
})();
