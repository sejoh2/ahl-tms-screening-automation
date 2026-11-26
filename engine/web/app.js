// TMS Screening web app. Plain JavaScript, no build step. Talks to the engine's /api routes.
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const view = $("#view");
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x, d = 1) => (x == null ? "–" : (x * 100).toFixed(d) + "%");
const num = (x) => (x == null ? "–" : x < 0 ? `(${Math.abs(x).toLocaleString("en-US")})` : x.toLocaleString("en-US"));
const when = (iso) => (iso ? new Date(iso).toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "–");
const STATUS_TEXT = { READY: "Ready", NEEDS_REVIEW: "Needs review", FAILED: "Failed", RUNNING: "Running", RESUMED: "Resuming" };
const STAGE_TEXT = { uploaded: "Uploaded", extracting: "Extracting", verifying: "Verifying", drafting_scores: "Drafting scores", writing: "Writing template", done: "Done" };
const badge = (status) => `<span class="badge s-${esc(status)}">${esc(STATUS_TEXT[status] || status)}</span>`;
const sev = (s) => `<span class="badge sev-${esc(s)}">${esc(s)}</span>`;
let timer = null;
let me = { user: null, demo_mode: false };

async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login"; throw new Error("login"); }
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || `HTTP ${r.status}`);
  return body;
}

function setNav(name) {
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("on", a.dataset.nav === name));
}

// ---------- router ----------
async function route() {
  clearTimeout(timer);
  const h = location.hash || "#/";
  try {
    if (h.startsWith("#/runs/")) { setNav("runs"); await runPage(decodeURIComponent(h.slice(7))); }
    else if (h === "#/new") { setNav("new"); newPage(); }
    else if (h === "#/system") { setNav("system"); await systemPage(); }
    else { setNav("runs"); await runsPage(); }
  } catch (e) {
    if (e.message !== "login") view.innerHTML = `<div class="alert err">${esc(e.message)}</div>`;
  }
}
window.addEventListener("hashchange", route);

// ---------- screenings list ----------
async function runsPage() {
  const [runs, health] = await Promise.all([api("/api/runs"), api("/api/health")]);
  const c = health.runs;
  view.innerHTML = `
    <div class="head"><div><h1>Screenings</h1><p>Every deal screened, newest first. Open one to see its score, exceptions and sources.</p></div>
      ${me.demo_mode ? "" : `<a class="btn primary" href="#/new">New screening</a>`}</div>
    <div class="grid g4">
      ${tile("Screenings", c.total, "all runs")}
      ${tile("Needs review", c.needs_review, "High exceptions open")}
      ${tile("Ready", c.ready, "no High exceptions")}
      ${tile("Failed", c.failed, c.running ? `${c.running} running now` : "can be resumed")}
    </div>
    <div class="card mt tbl-wrap">${runs.length ? `
      <table><thead><tr><th>Company</th><th>Started</th><th>Status</th><th class="num">Score</th><th>Exceptions (H / M / L)</th><th>Citations verified</th><th>Model</th></tr></thead>
      <tbody>${runs.map((r) => `<tr class="click" data-id="${esc(r.run_id)}">
        <td><strong>${esc(r.company || "Untitled")}</strong><div class="sub mono">${esc(r.run_id)}</div></td>
        <td>${when(r.started_utc)}</td>
        <td>${badge(r.status)}${r.status === "FAILED" ? `<div class="sub">at ${esc(r.failed_stage || "?")}</div>` : r.status === "RUNNING" ? `<div class="sub">${esc(STAGE_TEXT[r.stage] || r.stage || "")}</div>` : ""}</td>
        <td class="num">${r.score == null ? "–" : `<strong>${pct(r.score)}</strong>`}</td>
        <td>${r.fail_by_severity ? `${r.fail_by_severity.High} / ${r.fail_by_severity.Medium} / ${r.fail_by_severity.Low}` : "–"}</td>
        <td>${esc(r.quotes_verified || "–")} quotes · ${esc(r.numbers_verified || "–")} numbers</td>
        <td class="sub">${esc((r.models || []).join(", ") || "–")}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">No screenings yet. <a href="#/new">Start one</a>.</div>`}</div>`;
  view.querySelectorAll("tr[data-id]").forEach((tr) => tr.addEventListener("click", () => (location.hash = `#/runs/${tr.dataset.id}`)));
  if (runs.some((r) => r.status === "RUNNING" || r.status === "RESUMED")) timer = setTimeout(route, 5000);
}

const tile = (label, value, note) => `<div class="card stat"><div class="label">${esc(label)}</div><div class="value">${esc(value)}</div><div class="note">${esc(note)}</div></div>`;

// ---------- new screening ----------
function newPage() {
  if (me.demo_mode) { view.innerHTML = `<div class="alert warn">This is a read-only demo. New screenings run on the full system.</div>`; return; }
  view.innerHTML = `
    <div class="head"><div><h1>New screening</h1><p>Upload the investment memo and the financial statements. The workflow takes about 3 minutes.</p></div></div>
    <div id="msg"></div>
    <div class="drops">
      ${drop("memo", "Investment memo", "PDF")}
      ${drop("financials", "Financial statements and budget", "PDF")}
    </div>
    <div class="card mt"><h3>What happens next</h3>
      <ol class="dd">
        <li>n8n sends both PDFs to Gemini, once for facts and claims and once for the financial tables.</li>
        <li>The engine checks every quote and number against the PDF pages, then runs the tie-out and claim checks.</li>
        <li>Rule-based rows are scored by code; judgement rows are drafted by Gemini and capped where evidence is missing.</li>
        <li>AHL's TMS template is filled in and an Exceptions &amp; Sources sheet is added. You can follow each step on the next page.</li>
      </ol></div>
    <div class="btns mt"><button id="go" class="btn primary" disabled>Start screening</button></div>`;
  const files = {};
  for (const key of ["memo", "financials"]) {
    const box = $(`#d-${key}`), input = $(`#f-${key}`);
    const take = (f) => {
      if (!f) return;
      if (f.type !== "application/pdf" && !f.name.toLowerCase().endsWith(".pdf")) { showMsg("err", `${f.name} is not a PDF.`); return; }
      files[key] = f; box.classList.add("ok"); $(".fname", box).textContent = f.name; $("#msg").innerHTML = "";
      $("#go").disabled = !(files.memo && files.financials);
    };
    box.addEventListener("click", () => input.click());
    box.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    input.addEventListener("change", () => take(input.files[0]));
    box.addEventListener("dragover", (e) => { e.preventDefault(); box.classList.add("over"); });
    box.addEventListener("dragleave", () => box.classList.remove("over"));
    box.addEventListener("drop", (e) => { e.preventDefault(); box.classList.remove("over"); take(e.dataTransfer.files[0]); });
  }
  $("#go").addEventListener("click", async () => {
    const btn = $("#go"); btn.disabled = true; btn.textContent = "Starting…";
    const fd = new FormData(); fd.append("memo", files.memo); fd.append("financials", files.financials);
    try {
      const r = await api("/api/screenings", { method: "POST", body: fd });
      location.hash = `#/runs/${r.run_id}`;
    } catch (e) {
      if (e.message !== "login") showMsg("err", e.message);
      btn.disabled = false; btn.textContent = "Start screening";
    }
  });
}
const drop = (key, title, kind) => `<div class="drop" id="d-${key}" tabindex="0" role="button" aria-label="Choose ${esc(title)}">
  <strong>${esc(title)}</strong><span class="muted">Drop a ${kind} here or click to choose</span><div class="fname"></div>
  <input id="f-${key}" type="file" accept="application/pdf,.pdf" hidden></div>`;
function showMsg(kind, text) { $("#msg").innerHTML = `<div class="alert ${kind}">${esc(text)}</div>`; }

// ---------- run page ----------
let runTab = "exceptions";
async function runPage(id) {
  const d = await api(`/api/runs/${encodeURIComponent(id)}`);
  const s = d.summary;
  const live = s.status === "RUNNING" || s.status === "RESUMED";
  view.innerHTML = `
    <div class="head"><div><a href="#/">← Screenings</a><h1 style="margin-top:6px">${esc(s.company || "Screening in progress")}</h1>
      <p class="mono">${esc(s.run_id)} · started ${when(s.started_utc)}${s.finished_utc ? " · finished " + when(s.finished_utc) : ""}</p></div>
      <div class="btns">${badge(s.status)}
        ${s.has_output ? `<a class="btn primary" href="/runs/${encodeURIComponent(s.run_id)}/file">Download workbook</a><a class="btn" href="/runs/${encodeURIComponent(s.run_id)}/exceptions">Exceptions CSV</a>` : ""}
        ${s.status === "FAILED" && !me.demo_mode ? `<button id="resume" class="btn primary">Resume run</button>` : ""}</div></div>
    ${progress(d)}
    ${s.status === "FAILED" ? `<div class="alert err"><strong>Stopped at ${esc(s.failed_stage || "unknown stage")}.</strong> ${esc(s.error || "")}<br>
      Resume continues from the last saved step, so the PDFs are not read again.</div>` : ""}
    ${d.sensitivity ? overview(d) : live ? `<div class="card"><div class="empty">Working… this page updates by itself.</div></div>` : ""}
    ${d.checks || d.facts ? tabs(d) : ""}`;
  const rb = $("#resume");
  if (rb) rb.addEventListener("click", async () => {
    rb.disabled = true; rb.textContent = "Resuming…";
    try { await api(`/api/runs/${encodeURIComponent(s.run_id)}/resume`, { method: "POST" }); setTimeout(route, 1500); }
    catch (e) { rb.disabled = false; rb.textContent = "Resume run"; alert(e.message); }
  });
  bindTabs(d);
  if (live) timer = setTimeout(route, 3000);
}

function progress(d) {
  const s = d.summary, stages = d.stages.filter((x) => x !== "uploaded");
  if (s.status === "READY" || s.status === "NEEDS_REVIEW") return "";
  const cur = s.stage || "extracting";
  const idx = stages.indexOf(cur);
  return `<div class="card" style="margin-bottom:16px"><h3>Progress</h3><div class="steps">${stages.map((st, i) => {
    let cls = i < idx ? "done" : i === idx ? (s.status === "FAILED" ? "fail" : "now") : "";
    return `<div class="step ${cls}">${esc(STAGE_TEXT[st])}</div>`;
  }).join("")}</div></div>`;
}

function overview(d) {
  const sens = d.sensitivity, base = sens.as_populated, m = d.meta.metrics || {};
  const sev = (d.checks || {}).summary?.fail_by_severity || {};
  const W = { team: ["Team", 35], business: ["Business model", 50], scale: ["Ability to scale", 15] };
  return `
    <div class="card hero">
      <div><div class="label muted">Draft TMS score</div><div class="score-big">${pct(base.score)}</div>
        <div class="band">${esc(base.band)}</div>
        <div class="sens">${pct(sens.judgement_down_one.score)} if every judgement row is one notch lower · ${pct(sens.rule_rows_only.score)} from rule-based rows only</div></div>
      <div class="bars">${Object.entries(W).map(([k, [name, w]]) => `
        <div class="bar-row"><span>${name} <span class="w">${w}%</span></span><div class="bar" title="${name}: ${pct(base.sections[k], 0)}"><i style="width:${(base.sections[k] * 100).toFixed(1)}%"></i></div><strong class="num">${pct(base.sections[k], 0)}</strong></div>`).join("")}
        <small>Section score = points ÷ (rows scored × 3). Weights from AHL's template. Blank rows (no information) are left out.</small></div>
    </div>
    <div class="grid g4 mt">
      ${tile("High exceptions", sev.High ?? "–", "must be cleared before IC")}
      ${tile("Medium / Low", `${sev.Medium ?? "–"} / ${sev.Low ?? "–"}`, "DD questions")}
      ${tile("Quotes verified", m.quotes_verified || "–", "found on the cited PDF page")}
      ${tile("Numbers verified", m.numbers_verified || "–", "printed on the cited page")}
    </div>`;
}

function tabs(d) {
  const ex = (d.checks?.results || []).filter((r) => r.status === "FAIL" || r.status === "INFO");
  const T = [
    ["exceptions", "Exceptions", ex.length], ["scores", "Risk matrix", d.scores ? Object.keys(d.scores).length : 0],
    ["fields", "TMS fields", d.header ? Object.keys(d.header).length : 0], ["dd", "DD areas", (d.dd || []).length],
    ["fin", "Financials", null], ["sources", "Sources", (d.facts || []).length], ["log", "Run log", null],
  ].filter(([k, , n]) => n !== 0 || k === "exceptions");
  if (!T.find((t) => t[0] === runTab)) runTab = T[0][0];
  return `<div class="tabs" role="tablist">${T.map(([k, label, n]) => `<button role="tab" data-tab="${k}" class="${k === runTab ? "on" : ""}">${label}${n != null ? `<span class="count">${n}</span>` : ""}</button>`).join("")}</div><div id="tab"></div>`;
}

function bindTabs(d) {
  const box = $("#tab");
  if (!box) return;
  const show = () => {
    view.querySelectorAll("[data-tab]").forEach((b) => b.classList.toggle("on", b.dataset.tab === runTab));
    box.innerHTML = ({ exceptions: tabExceptions, scores: tabScores, fields: tabFields, dd: tabDD, fin: tabFin, sources: tabSources, log: tabLog })[runTab](d);
    if (runTab === "exceptions") bindExceptionFilters(d);
    if (runTab === "sources") bindSourceSearch(d);
    if (runTab === "fin") bindFin(d);
  };
  view.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { runTab = b.dataset.tab; show(); }));
  show();
}

// exceptions
let exFilter = "All", exQuery = "";
function exRows(d) {
  const order = { High: 0, Medium: 1, Low: 2 };
  return (d.checks?.results || []).filter((r) => r.status === "FAIL" || r.status === "INFO")
    .map((r) => ({ ...r, level: r.status === "INFO" ? "Info" : r.severity }))
    .sort((a, b) => (order[a.level] ?? 3) - (order[b.level] ?? 3) || a.id.localeCompare(b.id));
}
function tabExceptions(d) {
  const rows = exRows(d);
  const counts = rows.reduce((a, r) => ((a[r.level] = (a[r.level] || 0) + 1), a), {});
  const shown = rows.filter((r) => (exFilter === "All" || r.level === exFilter) && (!exQuery || (r.message + r.id + r.year).toLowerCase().includes(exQuery)));
  return `<div class="filters">${["All", "High", "Medium", "Low", "Info"].map((f) => `<button class="chip ${f === exFilter ? "on" : ""}" data-f="${f}">${f}${f === "All" ? ` ${rows.length}` : counts[f] ? ` ${counts[f]}` : " 0"}</button>`).join("")}
    <input class="search" id="exq" placeholder="Search findings" value="${esc(exQuery)}"></div>
    <div class="card tbl-wrap" style="padding:0"><table><thead><tr><th>Severity</th><th>Check</th><th>Year</th><th>Finding and next step</th><th>Source</th></tr></thead><tbody>
    ${shown.map((r) => `<tr><td>${sev(r.level)}</td><td class="mono">${esc(r.id)}</td><td>${esc(r.year)}</td><td>${esc(r.message)}</td><td class="sub">${esc((r.sources || []).join(", "))}</td></tr>`).join("") || `<tr><td colspan="5" class="empty">Nothing matches.</td></tr>`}
    </tbody></table></div>
    <p class="muted">${d.checks.summary.pass} checks passed. Check catalogue and thresholds: <span class="mono">.claude/skills/financial-tieout</span>.</p>`;
}
function bindExceptionFilters(d) {
  view.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => { exFilter = b.dataset.f; $("#tab").innerHTML = tabExceptions(d); bindExceptionFilters(d); }));
  const q = $("#exq");
  q.addEventListener("input", () => { exQuery = q.value.toLowerCase(); const pos = q.selectionStart; $("#tab").innerHTML = tabExceptions(d); bindExceptionFilters(d); const n = $("#exq"); n.focus(); n.setSelectionRange(pos, pos); });
}

// risk matrix
function tabScores(d) {
  const groups = [["Team (35%)", [23, 24, 25, 26, 27, 28, 29]], ["Business model (50%)", [32, 33, 34, 35, 36, 37, 38]], ["Ability to scale (15%)", [41, 42, 43, 44]]];
  const kind = (s) => (s.type === "Rule" ? "Rule" : s.capped_from ? "Capped" : "Draft");
  return groups.map(([title, rows]) => `<div class="card tbl-wrap" style="padding:0;margin-bottom:14px"><table><thead><tr><th colspan="4">${title}</th></tr>
    <tr><th>Row</th><th>Item</th><th class="num">Score</th><th>Basis and evidence</th></tr></thead><tbody>
    ${rows.map((r) => { const s = d.scores[String(r)] || {}; const rb = d.rubric[String(r)] || {};
      return `<tr><td class="mono">${r}</td><td><strong>${esc(rb.item)}</strong><div class="sub">${esc(rb.question || "")}</div></td>
        <td class="num"><strong style="font-size:16px">${s.score ?? "–"}</strong><div><span class="badge t-${kind(s)}">${kind(s)}</span></div></td>
        <td>${esc(s.comment || "")}<details><summary class="sub">AHL guide</summary><div class="sub">${esc(rb.guide || "")}</div></details></td></tr>`; }).join("")}
    </tbody></table></div>`).join("") + `<p class="muted">Rule: scored by code from audited figures. Draft: Gemini's suggestion, to be confirmed by an analyst. Capped: lowered by code because the evidence AHL's guide needs is not in the documents.</p>`;
}

function tabFields(d) {
  const labels = { B2: "Deal leads (management call)", B3: "Business description", B4: "Competition with portfolio", B5: "Company name", B6: "Sector", B7: "Broad product alignment", B8: "Funding requested (USD)", B9: "Impact TOC", B10: "Climate", B11: "2X alignment", B12: "Project country", B13: "Local founder", B15: "Workable security structuring", C15: "Security and structuring" };
  return `<div class="card tbl-wrap" style="padding:0"><table><thead><tr><th>Cell</th><th>Field</th><th>Value</th><th>Basis</th></tr></thead><tbody>
    ${Object.entries(d.header).map(([k, h]) => `<tr><td class="mono">${k}</td><td>${esc(labels[k] || k)}</td><td><strong>${esc(typeof h.value === "number" ? h.value.toLocaleString("en-US") : h.value)}</strong></td><td class="sub">${esc(h.comment || "")}</td></tr>`).join("")}
    </tbody></table></div>`;
}

const tabDD = (d) => `<div class="card"><h3>Key DD areas (written to TMS Assessment row 49 onwards)</h3><ol class="dd">${(d.dd || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ol></div>`;

// financials
let finSt = "income_statement";
function tabFin(d) {
  const f = d.financials; if (!f) return `<div class="empty">No financials yet.</div>`;
  const names = { income_statement: "Income statement", balance_sheet: "Balance sheet", cash_flow: "Cash flow" };
  return `<div class="filters">${Object.entries(names).map(([k, v]) => `<button class="chip ${k === finSt ? "on" : ""}" data-st="${k}">${v}</button>`).join("")}<span class="muted">As extracted from the financial statements, USD '000. Brackets = negative.</span></div>
    <div class="card tbl-wrap" style="padding:0"><table><thead><tr><th>Line (as printed)</th>${f.years.map((y) => `<th class="num">${esc(y)}</th>`).join("")}<th class="num">Page</th></tr></thead><tbody>
    ${f.statements[finSt].map((r) => `<tr><td>${/^(total|gross profit|ebitda|operating profit|profit|net cash|net increase|cash at)/i.test(r.label) ? `<strong>${esc(r.label)}</strong>` : esc(r.label)}</td>${r.values.map((v) => `<td class="num">${v == null ? "–" : num(v)}</td>`).join("")}<td class="num sub">${esc(r.page)}</td></tr>`).join("")}
    </tbody></table></div>`;
}
function bindFin(d) { view.querySelectorAll("[data-st]").forEach((b) => b.addEventListener("click", () => { finSt = b.dataset.st; $("#tab").innerHTML = tabFin(d); bindFin(d); })); }

// sources
let srcQuery = "";
function tabSources(d) {
  const rows = (d.facts || []).filter((f) => !srcQuery || (f.key + " " + (f.value_text || "") + " " + (f.quote || "")).toLowerCase().includes(srcQuery));
  return `<div class="filters"><input class="search" id="srcq" placeholder="Search facts and quotes" value="${esc(srcQuery)}"><span class="muted">${d.citations ? `${d.citations.quotes_verified}/${d.citations.quotes_total} quotes found on the cited page` : ""}</span></div>
    <div class="card tbl-wrap" style="padding:0"><table><thead><tr><th>Field</th><th>Value</th><th>Source</th><th>Quote</th><th>Check</th></tr></thead><tbody>
    ${rows.map((f) => `<tr><td class="mono">${esc(f.key)}${f.item != null ? `[${f.item}]` : ""}</td><td>${esc(f.value_text ?? (f.value_number != null ? f.value_number.toLocaleString("en-US") : ""))}</td>
      <td class="sub">${f.doc === "FS" ? "Financials" : "Memo"} p.${esc(f.page)}</td><td class="quote">“${esc(f.quote)}”</td>
      <td>${f.check === "PASS" ? `<span class="ok-mark" title="Quote found on the cited page">✔ found</span>` : `<span class="bad-mark">✖ ${esc(f.check || "unchecked")}</span>`}</td></tr>`).join("")}
    </tbody></table></div>
    ${(d.not_found || []).length ? `<p class="muted">Not stated in the documents (left blank, not guessed): ${d.not_found.map((k) => `<span class="mono">${esc(k)}</span>`).join(", ")}</p>` : ""}`;
}
function bindSourceSearch(d) {
  const q = $("#srcq");
  q.addEventListener("input", () => { srcQuery = q.value.toLowerCase(); const pos = q.selectionStart; $("#tab").innerHTML = tabSources(d); bindSourceSearch(d); const n = $("#srcq"); n.focus(); n.setSelectionRange(pos, pos); });
}

// run log
function tabLog(d) {
  const m = d.meta, rep = d.populate_report || {};
  return `<div class="grid g2">
    <div class="card"><h3>Stages</h3><table><tbody>${(m.stage_log || []).map((s) => `<tr><td>${esc(STAGE_TEXT[s.stage] || s.stage)}</td><td class="num sub">${when(s.at)}</td></tr>`).join("")}
      ${(m.resumed_utc || []).map((t) => `<tr><td>Resumed</td><td class="num sub">${when(t)}</td></tr>`).join("")}</tbody></table></div>
    <div class="card"><h3>Model calls</h3><table><thead><tr><th>Call</th><th>Model</th><th class="num">Tokens</th></tr></thead><tbody>${(m.llm_calls || []).map((c) => `<tr><td>${esc(c.call)}</td><td>${esc(c.model || "–")}${c.via ? ` <span class="sub">(${esc(c.via)})</span>` : ""}</td><td class="num">${c.tokens ?? "–"}</td></tr>`).join("")}</tbody></table>
      ${m.model_probe ? `<p class="sub">Model check at start: ${esc(m.model_probe.join("; "))}</p>` : ""}
      ${["facts", "financials", "judgement"].filter((k) => m["fallback_" + k]).map((k) => `<p class="sub">Fallback used for ${k}: ${esc(m["fallback_" + k].model)} after ${esc((m["fallback_" + k].errors || []).join(", "))}</p>`).join("")}</div>
    <div class="card"><h3>Inputs</h3><dl class="kv"><dt>Memo</dt><dd>${esc(m.inputs?.memo_pages)} pages · <span class="mono">${esc((m.inputs?.memo_sha256 || "").slice(0, 16))}</span></dd>
      <dt>Financials</dt><dd>${esc(m.inputs?.fs_pages)} pages · <span class="mono">${esc((m.inputs?.fs_sha256 || "").slice(0, 16))}</span></dd>
      <dt>Text layer</dt><dd>${m.inputs?.text_layer_ok ? "OK" : "Missing on some pages (scanned?)"}</dd>
      ${m.n8n_execution_id ? `<dt>n8n execution</dt><dd><a href="http://localhost:5678/workflow/ahlTmsScreening1/executions/${esc(m.n8n_execution_id)}" target="_blank" rel="noopener">#${esc(m.n8n_execution_id)}</a></dd>` : ""}</dl></div>
    <div class="card"><h3>Template</h3><dl class="kv"><dt>Integrity</dt><dd>${rep.integrity ? (rep.integrity.ok ? `<span class="ok-mark">✔ image, comments, dropdowns intact</span>` : `<span class="bad-mark">✖ check failed</span>`) : "–"}</dd>
      <dt>Cells written</dt><dd>${esc(rep.cells_written ?? "–")}</dd></dl>
      ${(rep.template_fixes || []).length ? `<h3 style="margin-top:12px">Changes to the template</h3><ul>${rep.template_fixes.map((f) => `<li class="sub">${esc(f[0])} ${esc(f[1])}: ${esc(f[2])}</li>`).join("")}</ul>` : ""}</div>
  </div>`;
}

// ---------- system ----------
async function systemPage(probe = false) {
  view.innerHTML = `<div class="head"><div><h1>System</h1><p>Health of the parts the screening depends on.</p></div></div><div class="card"><div class="empty">Checking…</div></div>`;
  const h = await api(`/api/health${probe ? "?probe=1" : ""}`);
  const row = (name, ok, detail) => `<tr><td><span class="dot ${ok ? "up" : "down"}"></span>${esc(name)}</td><td>${ok ? "Up" : "Down"}</td><td class="sub">${detail}</td></tr>`;
  view.innerHTML = `<div class="head"><div><h1>System</h1><p>Health of the parts the screening depends on.</p></div>
      ${me.demo_mode ? "" : `<button id="probe" class="btn">Check Gemini models</button>`}</div>
    <div class="card tbl-wrap" style="padding:0"><table><thead><tr><th>Component</th><th>Status</th><th>Detail</th></tr></thead><tbody>
      ${row("Engine (checks, scoring, template)", h.engine.ok, `version ${esc(h.engine.version)}`)}
      ${me.demo_mode ? "" : row("n8n workflow", h.n8n.ok, h.n8n.ok ? `<a href="${esc(h.n8n.url)}" target="_blank" rel="noopener">${esc(h.n8n.url)}</a>` : `not reachable (${esc(h.n8n.detail)}). Run docker compose up -d`)}
      ${row("AHL template", true, `${esc(h.template.file)} · sha256 ${esc(h.template.sha256)}…`)}
      ${h.gemini ? row("Gemini", !h.gemini.probes.every((p) => !/ ok /.test(p)), `using ${esc(h.gemini.selected)} · ${esc(h.gemini.probes.join("; "))}`) : `<tr><td><span class="dot"></span>Gemini</td><td>–</td><td class="sub">Model order: ${esc(h.models.join(" → "))}. ${me.demo_mode ? "" : "Press “Check Gemini models” to test (uses one request per model)."}</td></tr>`}
    </tbody></table></div>
    <div class="grid g4 mt">${tile("Screenings", h.runs.total, "all runs")}${tile("Running", h.runs.running, "now")}${tile("Needs review", h.runs.needs_review, "")}${tile("Failed", h.runs.failed, "open a run to resume")}</div>`;
  const b = $("#probe");
  if (b) b.addEventListener("click", () => systemPage(true));
}

// ---------- boot ----------
(async () => {
  try { me = await api("/api/me"); } catch { return; }
  $("#user").textContent = me.user || "";
  $("#demo").hidden = !me.demo_mode;
  if (me.demo_mode) document.querySelector('[data-nav="new"]').hidden = true;
  $("#logout").addEventListener("click", async () => { await fetch("/api/logout", { method: "POST" }); location.href = "/login"; });
  route();
})();
