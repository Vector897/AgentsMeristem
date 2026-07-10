const $ = (sel, el = document) => el.querySelector(sel);
const el = (html) => {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstChild;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let SYMPTOMS = [];
let active = null;

async function loadSymptoms() {
  SYMPTOMS = await (await fetch("/api/symptoms")).json();
  const box = $("#symptoms");
  box.innerHTML = "";
  for (const s of SYMPTOMS) {
    const card = el(`
      <div class="symptom" data-id="${s.id}">
        <div class="st">${s.title}</div>
        <div class="sd">${s.detail}</div>
        <span class="pill">${s.platform} · ${s.kind}</span>
      </div>`);
    card.addEventListener("click", () => triage(s, card));
    box.appendChild(card);
  }
}

const STEP_LABELS = ["Detect anomaly", "Trace lineage", "Probe data signals", "Localize root cause", "Ready to write back"];

function renderSteps(activeIdx) {
  return `<div class="steps">${STEP_LABELS.map(
    (l, i) => `<span class="step ${i <= activeIdx ? "on" : ""}">${i + 1}. ${l}</span>`,
  ).join("")}</div>`;
}

async function triage(s, card) {
  document.querySelectorAll(".symptom").forEach((c) => c.classList.remove("active"));
  card.classList.add("active");
  const d = $("#detail");

  // animate the pipeline steps while the request runs
  d.innerHTML = `<h1 style="font-size:22px">${s.title}</h1>
    <p style="color:var(--text-dim);margin-bottom:18px">Symptom: “${s.symptom}”</p>
    <div id="stepbar">${renderSteps(0)}</div>
    <p style="color:var(--text-dim)"><span class="spinner"></span> walking the lineage graph…</p>`;

  const reqP = fetch("/api/triage", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ urn: s.urn, symptom: s.symptom }),
  }).then((r) => r.json());

  for (let i = 1; i <= 3; i++) {
    await sleep(450);
    $("#stepbar").innerHTML = renderSteps(i);
  }

  let res;
  try {
    res = await reqP;
  } catch (e) {
    d.innerHTML = `<div class="empty">Triage failed: ${e}. Is DataHub running on :8080?</div>`;
    return;
  }
  active = { s, res };
  $("#stepbar").innerHTML = renderSteps(4);
  renderResult(s, res);
}

function renderResult(s, res) {
  const d = $("#detail");
  const chain = res.stages
    .map((st) => {
      const roleLabel = { root: "broke here", carrying: "carrying", healthy: "source / healthy" }[st.verdict];
      return `<div class="node ${st.verdict}">
        <div class="role">hop ${st.hop} · ${roleLabel}</div>
        <div class="nm">${st.name}</div>
        <div class="sig">${st.signal}</div>
        <span class="badge ${st.verdict}">${st.verdict.toUpperCase()}</span>
      </div>`;
    })
    .join("");

  const diagnosed = res.status === "diagnosed";
  const verdict = diagnosed
    ? `<div class="verdict">
         <h2>Root cause: <span class="rc">${res.root_name}</span></h2>
         <div class="conf">confidence ${(res.confidence * 100).toFixed(0)}% · status: ${res.status}</div>
         <div class="action">${res.suggested_action}</div>
       </div>`
    : `<div class="verdict" style="border-left-color:var(--amber)">
         <h2>Lineage traced</h2>
         <div class="conf">status: ${res.status} — no data-level signal configured for this asset</div>
       </div>`;

  d.innerHTML = `
    <h1 style="font-size:22px">${s.title}</h1>
    <p style="color:var(--text-dim);margin-bottom:16px">Symptom: “${s.symptom}”</p>
    ${renderSteps(4)}
    ${verdict}
    <h3 style="font-size:13px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-dim);margin:22px 0 10px">Evidence along the lineage (symptom → source)</h3>
    <div class="chain">${chain}</div>
    <div id="wbzone"></div>`;

  if (diagnosed) {
    const zone = $("#wbzone");
    const btn = el(`<button class="btn">Write incident back to DataHub</button>`);
    btn.addEventListener("click", () => writeback(btn));
    zone.appendChild(btn);
  }
}

async function writeback(btn) {
  const { s, res } = active;
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span> writing…`;
  try {
    const w = await (
      await fetch("/api/writeback", {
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
      })
    ).json();
    const out = el(`<div class="result-ok">
        ✓ Incident raised on <b>${s.title}</b> in DataHub. The finding now lives on the asset —
        the next agent inherits it.<br />
        <span class="inc">${w.incident_urn}</span>
      </div>`);
    btn.replaceWith(out);
  } catch (e) {
    btn.disabled = false;
    btn.textContent = "Write incident back to DataHub";
    alert("Write-back failed: " + e);
  }
}

loadSymptoms();
