// ---------------------------------------------------------------------------
// Extra diagnostics and annotation coverage. Loaded after app.js; renderDiagExtras() is called by renderAll().
//   Diagnostics > Growth & medium > Growth conditions (nutrient sources)
//   Diagnostics > Network integrity > Energy cycles, Model checks
//   Annotation > ID namespaces & annotation: per-database annotation coverage
//   Network Gaps > blocked reactions: the "Why?" panel (showWhyBlocked)
// ---------------------------------------------------------------------------
async function diagPost(url, body) {
  if (!MODEL_ID) throw new Error("Model session expired — please re-run the initial analysis.");
  const res = await fetch(url, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model_id: MODEL_ID, ...body }),
  });
  const data = await res.json();
  if (!res.ok || data.error) throw new Error(data.error || "The analysis failed");
  return data;
}

function diagCsv(name, columns, rows) {
  const lines = [columns.map(c => csvCell(c.label)).join(",")];
  rows.forEach(r => lines.push(columns.map(c => csvCell(c.value ? c.value(r) : r[c.key])).join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
  a.download = name; a.click(); URL.revokeObjectURL(a.href);
}

// A sortable table with a CSV button. `cells(row)` returns the inner HTML of each <td>.
function diagTable(holderId, tableId, columns, rows, cells, csvName) {
  const holder = $(holderId);
  if (!rows.length) { holder.innerHTML = `<div class="note">Nothing to show.</div>`; return; }
  const draw = (list) => {
    holder.innerHTML = `
      <div class="toolbar"><button type="button" class="secondary" data-csv>Download CSV</button> <span class="muted">${list.length} row(s)</span></div>
      <div class="table-wrap"><table id="${tableId}"><thead><tr>${columns.map(c => `<th data-key="${c.key}">${escapeHtml(c.label)}</th>`).join("")}</tr></thead>
      <tbody>${list.map(r => `<tr>${cells(r).map(h => `<td>${h}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    holder.querySelector("[data-csv]").addEventListener("click", () => diagCsv(csvName, columns, list));
    setTimeout(() => makeSortable(tableId, rows, draw), 0);
  };
  draw(rows);
}

function diagPanel(panelId, title, note, extraToolbar, key) {
  $(panelId).innerHTML = `
    <h2>${title}</h2>
    <div class="note">${note}</div>
    <div class="toolbar">${extraToolbar || ""}<button id="${key}RunBtn" type="button">Run</button><span id="${key}Count"></span></div>
    <div id="${key}Status" class="debug-status"></div>
    ${progressBarHtml(key + "Progress")}
    <div id="${key}Results"></div>`;
}

async function diagRun(key, call, show) {
  const btn = $(key + "RunBtn");
  btn.disabled = true; $(key + "Status").textContent = "Running…"; $(key + "Results").innerHTML = ""; $(key + "Count").textContent = "";
  progressStart(key + "Progress");
  try {
    const data = await call();
    $(key + "Status").textContent = data.note || "";
    show(data);
  } catch (err) {
    $(key + "Status").innerHTML = `<span class="error">${escapeHtml(err.message)}</span>`;
  } finally {
    progressDone(key + "Progress"); btn.disabled = false;
  }
}

// ---- Growth conditions: nutrient sources -------------------------------------
// Three views of the same question ("what can this model grow on?"), in the style of a Biolog phenotype array:
//   single source  – one compound is the only supply of C, N, P or S (rest of the medium unchanged);
//   C x N matrix   – every carbon source paired with every nitrogen source (both are needed for growth);
//   experiment     – paste the compounds that are known to support growth and compare with the model.
const SRC_ELEMENTS = { C: "Carbon", N: "Nitrogen", P: "Phosphorus", S: "Sulfur" };
let SRC_LAST = null;   // last single-source result, for the experiment comparison

function renderSourceScreen() {
  $("cnscreen").innerHTML = `
    <h2>Growth conditions: nutrient sources</h2>
    <div class="note">A cell needs a source of <strong>carbon, nitrogen, phosphorus and sulfur</strong> at the same time, so every test here supplies all four and varies one
      (or two) of them: the other nutrients stay as in the current medium. Compare the result with what is known for the organism &mdash; growth that is missing points to a
      missing transporter or pathway, growth that should not exist points to an over-permissive reaction. Nothing here changes the model.</div>
    <div class="subtabs src-modes">
      <button type="button" class="active" data-srcmode="single">Single source (C, N, P, S)</button>
      <button type="button" data-srcmode="matrix">Carbon × nitrogen matrix</button>
      <button type="button" data-srcmode="exp">Compare with experiment</button>
    </div>
    <div class="toolbar">
      <span id="srcElWrap"><select id="cnsElement">${Object.entries(SRC_ELEMENTS).map(([k, v]) => `<option value="${k}">${v} sources</option>`).join("")}</select></span>
      <label>Uptake rate <input id="cnsUptake" type="number" min="0.1" step="0.5" value="10" style="width:70px"> mmol/gDW/h</label>
      <button id="cnsRunBtn" type="button">Run</button><span id="cnsCount"></span>
    </div>
    <div id="cnsStatus" class="debug-status"></div>
    ${progressBarHtml("cnsProgress")}
    <div id="srcExpBox" class="hidden"></div>
    <div id="cnsResults"></div>`;
  let mode = "single";
  const setMode = m => {
    mode = m;
    $("cnscreen").querySelectorAll("[data-srcmode]").forEach(b => b.classList.toggle("active", b.dataset.srcmode === m));
    $("srcElWrap").style.display = m === "matrix" ? "none" : "";
    $("srcExpBox").classList.toggle("hidden", m !== "exp");
    $("cnsResults").innerHTML = ""; $("cnsStatus").textContent = ""; $("cnsCount").textContent = "";
    if (m === "exp") drawExperimentBox();
    $("cnsRunBtn").textContent = m === "exp" ? "Run screen & compare" : "Run";
  };
  $("cnscreen").querySelectorAll("[data-srcmode]").forEach(b => b.addEventListener("click", () => setMode(b.dataset.srcmode)));

  const uptake = () => Number($("cnsUptake").value) || 10;
  $("cnsRunBtn").addEventListener("click", () => {
    if (mode === "matrix") return diagRun("cns", () => diagPost("/api/source-matrix", { uptake: uptake() }), showMatrix);
    return diagRun("cns", () => diagPost("/api/source-screen", { element: $("cnsElement").value, uptake: uptake() }), data => {
      SRC_LAST = data; showSingle(data); if (mode === "exp") compareExperiment(data);
    });
  });
}

function showSingle(data) {
  const el = data.element.toLowerCase(), name = SRC_ELEMENTS[data.element] || data.element;
  const grows = data.rows.filter(r => r.supports_growth).length;
  $("cnsCount").textContent = `${grows} / ${data.rows.length} support growth`;
  const cols = [
    { key: "exchange_id", label: "Exchange" }, { key: "name", label: "Metabolite" }, { key: "formula", label: "Formula" },
    { key: `${el}_atoms`, label: `${data.element} atoms` }, { key: "in_medium", label: "In current medium", value: r => r.in_medium ? "Yes" : "No" },
    { key: "growth", label: "Growth (1/h)" }, { key: "growth_fraction", label: "% of current-medium growth", value: r => r.growth_fraction == null ? "" : Math.round(100 * r.growth_fraction) },
    { key: "supports_growth", label: "Supports growth", value: r => r.supports_growth ? "Yes" : "No" },
  ];
  $("cnsResults").innerHTML = `
    <div class="mini-stats">
      <div class="mini-stat"><div class="mini-stat-value">${grows}</div><div class="mini-stat-label">${name.toLowerCase()} sources that support growth</div></div>
      <div class="mini-stat"><div class="mini-stat-value">${data.rows.length - grows}</div><div class="mini-stat-label">tested, no growth</div></div>
      <div class="mini-stat"><div class="mini-stat-value">${fmt(data.baseline_growth)}</div><div class="mini-stat-label">growth in the current medium (1/h)</div></div>
    </div><div id="cnsTableHolder"></div>`;
  diagTable("cnsTableHolder", "cnsTable", cols, data.rows, r => [
    `<strong>${escapeHtml(r.exchange_id)}</strong>`, escapeHtml(r.name), escapeHtml(r.formula || "—"), r[`${el}_atoms`],
    r.in_medium ? "Yes" : "—", fmt(r.growth), r.growth_fraction == null ? "—" : `${Math.round(100 * r.growth_fraction)}%`,
    r.supports_growth ? `<span class="badge good">grows</span>` : `<span class="badge bad">no growth</span>`,
  ], `${el}_source_screen.csv`);
}

const cmpShort = x => { x = String(x || "").replace(/\s+(?:[A-Z][a-z]?\d*){2,}$/, ""); return x.length > 26 ? x.slice(0, 25) + "…" : x; };

function showMatrix(data) {
  const max = data.max_growth || 1;
  const nGrow = data.growth.flat().filter(v => v > 1e-6).length;
  $("cnsCount").textContent = `${nGrow} / ${data.carbon.length * data.nitrogen.length} pairs grow`;
  const cell = (v, c, n) => {
    const f = Math.max(0, Math.min(1, (v || 0) / max));
    return `<td class="mx-cell${v > 1e-6 ? "" : " mx-zero"}" style="--mx:${f.toFixed(3)}" title="${escapeHtml(c.name)} + ${escapeHtml(n.name)}: ${fmt(v)} 1/h">${v > 1e-6 ? fmt(v, 2) : ""}</td>`;
  };
  const rowSum = data.growth.map(r => r.filter(v => v > 1e-6).length);
  const colSum = data.nitrogen.map((_, j) => data.growth.filter(r => r[j] > 1e-6).length);
  $("cnsResults").innerHTML = `
    <p class="stoich">Rows: carbon source &middot; columns: nitrogen source &middot; colour: growth rate (darker = faster, up to ${fmt(max)} 1/h). Empty rows or columns are sources the model cannot use.</p>
    <div class="toolbar"><button type="button" class="secondary" id="mxCsv">Download matrix (CSV)</button></div>
    <div class="table-wrap"><table class="mx"><thead><tr><th></th>${data.nitrogen.map((n, j) => `<th class="mx-col" title="${escapeHtml(n.name)} (${escapeHtml(n.id)}) — grows with ${colSum[j]} carbon sources"><span>${escapeHtml(cmpShort(n.name))}</span></th>`).join("")}</tr></thead>
    <tbody>${data.carbon.map((c, i) => `<tr><th class="mx-row" title="${escapeHtml(c.name)} (${escapeHtml(c.id)}) — grows with ${rowSum[i]} nitrogen sources">${escapeHtml(cmpShort(c.name))}</th>${data.nitrogen.map((n, j) => cell(data.growth[i][j], c, n)).join("")}</tr>`).join("")}</tbody></table></div>`;
  $("mxCsv").addEventListener("click", () => {
    const lines = [["carbon \\ nitrogen", ...data.nitrogen.map(n => n.name)].map(csvCell).join(",")];
    data.carbon.forEach((c, i) => lines.push([c.name, ...data.growth[i]].map(csvCell).join(",")));
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
    a.download = "carbon_nitrogen_matrix.csv"; a.click(); URL.revokeObjectURL(a.href);
  });
}

function drawExperimentBox() {
  $("srcExpBox").innerHTML = `
    <div class="note">Paste the compounds that were <strong>observed to support growth</strong> in the lab (e.g. from a Biolog PM1/PM2 plate), one per line &mdash; by name, exchange id
      (<code>EX_glc__D_e</code>) or metabolite id. The model's single-source screen for the element chosen above is then compared with your list: agreement, model-only growth
      (possible over-permissive reactions) and experiment-only growth (missing transport or pathway).</div>
    <textarea id="srcExpList" rows="5" placeholder="D-Glucose&#10;EX_succ_e&#10;L-Alanine" style="width:100%;max-width:520px"></textarea>`;
}

function compareExperiment(data) {
  const lines = ($("srcExpList").value || "").split(/\n/).map(x => x.trim().toLowerCase()).filter(Boolean);
  if (!lines.length) return;
  const norm = x => x.toLowerCase().replace(/^ex_/, "").replace(/_[a-z]$/, "").replace(/__/g, "_");
  const bare = n => (n || "").replace(/\s+(?:[A-Z][a-z]?\d*){2,}$/, "");   // model names often end in the formula: "Sucrose C12H22O11"
  const keys = r => new Set([r.exchange_id, r.name, bare(r.name), r.metabolite_id || "", r.exchange_id.replace(/^EX_/i, "")].filter(Boolean).flatMap(k => [k.toLowerCase(), norm(k)]));
  const obs = new Set(lines.flatMap(l => [l, norm(l)]));
  const rows = data.rows.map(r => ({ ...r, observed: [...keys(r)].some(k => obs.has(k)) }));
  const both = rows.filter(r => r.observed && r.supports_growth), expOnly = rows.filter(r => r.observed && !r.supports_growth),
        modelOnly = rows.filter(r => !r.observed && r.supports_growth);
  const matched = new Set(rows.filter(r => r.observed).flatMap(r => [...keys(r)]));
  const unmatched = lines.filter(l => !matched.has(l) && !matched.has(norm(l)));
  const list = (title, items, cls, hint) => `<details class="check-sec" ${items.length ? "open" : ""}><summary><strong>${title}</strong> <span class="badge ${cls}">${items.length}</span></summary>
    <div class="muted">${hint}</div><div>${items.map(r => `<span class="badge">${escapeHtml(r.name || r.exchange_id)}</span>`).join(" ") || "—"}</div></details>`;
  $("cnsResults").insertAdjacentHTML("afterbegin", `
    <h3>Comparison with your experiment</h3>
    <div class="mini-stats">
      <div class="mini-stat"><div class="mini-stat-value">${both.length}</div><div class="mini-stat-label">agree: grows in both</div></div>
      <div class="mini-stat"><div class="mini-stat-value">${expOnly.length}</div><div class="mini-stat-label">experiment only</div></div>
      <div class="mini-stat"><div class="mini-stat-value">${modelOnly.length}</div><div class="mini-stat-label">model only</div></div>
    </div>
    ${list("Grows in the lab, not in the model", expOnly, "bad", "Candidates for a missing transporter, a missing pathway or a wrong bound.")}
    ${list("Grows in the model, not observed", modelOnly, "warn", "Only meaningful if your plate tested these compounds: otherwise an unlisted compound is simply untested. Otherwise suspect an over-permissive reaction.")}
    ${list("Entries I could not match to an exchange", unmatched.map(u => ({ name: u })), "", "Check spelling, or use the exchange id.")}`);
}

// ---- Energy-generating cycles -------------------------------------------
function renderEnergyCycles() {
  diagPanel("energy", "Energy-generating cycles",
    `A mass- and charge-balanced model should not be able to make ATP, NADH or any other energy or redox carrier <strong>from nothing</strong>. When it can, a thermodynamically
     impossible loop is feeding it, and growth and ATP yield are inflated. <strong>Method</strong> (after Fritzemeier et al. 2017): <em>uptake</em> is blocked on every
     boundary reaction &mdash; exchanges, <strong>and also demand and sink reactions</strong> &mdash; so nothing can enter the model; outflow stays open so products can still leave,
     and any lower bound that forces flux (such as the ATP-maintenance reaction) is relaxed to zero. Then one dissipation reaction at a time is added (ATP + H<sub>2</sub>O → ADP + Pi + H<sup>+</sup>,
     NADH → NAD<sup>+</sup> + H<sup>+</sup>, and the same for NADPH, FAD(H<sub>2</sub>), FMN(H<sub>2</sub>), quinols, acetyl-CoA, glutamate, the nucleotide triphosphates and the proton
     gradient) and its flux is maximised. Any positive value is a cycle; the reactions that carry flux are listed so you can find the reversible reaction or transporter that is too permissive.
     <br><span class="stoich">Fritzemeier CJ, Hartleb D, Szappanos B, Papp B, Lercher MJ. Erroneous energy-generating cycles in published genome scale metabolic networks: identification and removal.
     <em>PLoS Comput Biol</em> 13(4):e1005494, 2017, doi:10.1371/journal.pcbi.1005494 &mdash; 68% of 350 published models contained such cycles. Their protocol closes the model's uptake; demand and sink
     reactions are not discussed separately, so this tool treats them like exchanges. Works on a copy; nothing is changed.</span>`,
    "", "energy");
  $("energyRunBtn").addEventListener("click", () => diagRun("energy", () => diagPost("/api/energy-cycles", {}), data => {
    $("energyCount").textContent = `${data.found} of ${data.tested} tests show a cycle`;
    $("energyResults").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Compound</th><th>Max flux</th><th>Result</th></tr></thead><tbody>${
      data.rows.map(r => `<tr><td><strong>${escapeHtml(r.compound)}</strong></td><td class="num">${fmt(r.flux)}</td>
        <td>${r.cycle ? `<span class="badge bad">cycle</span>` : `<span class="badge good">none</span>`}</td></tr>
        ${r.cycle ? `<tr><td colspan="3"><details><summary>${r.reactions.length} reaction(s) carrying flux in the loop</summary>
          <div class="table-wrap"><table><thead><tr><th>Reaction</th><th>Flux</th><th>Equation</th></tr></thead><tbody>${r.reactions.map(x =>
            `<tr><td>${entityLink("rxn", x.id)}</td><td class="num">${fmt(x.flux)}</td><td class="wrap ent-eq">${equationHtml(x.equation)}</td></tr>`).join("")}</tbody></table></div>
          </details></td></tr>` : ""}`).join("")}</tbody></table></div>`;
  }));
}

// ---- Model checks --------------------------------------------------------
function renderModelChecks() {
  diagPanel("checks", "Model checks",
    `Structural checks that need no solver: <strong>duplicate reactions</strong> (same metabolites and coefficients, or the exact reverse),
     <strong>reactions without a gene rule</strong> (candidate orphan reactions; spontaneous and non-enzymatic ones may legitimately have none),
     <strong>genes that catalyse nothing</strong>, <strong>metabolites in no reaction</strong> and <strong>reactions with no metabolites</strong>.`,
    "", "checks");
  $("checksRunBtn").addEventListener("click", () => diagRun("checks", () => diagPost("/api/model-checks", {}), data => {
    const s = data.summary;
    $("checksCount").textContent = "";
    const section = (title, count, hint, id) => `<details class="check-sec" ${count ? "open" : ""}><summary><strong>${title}</strong> <span class="badge ${count ? "warn" : "good"}">${count}</span></summary>
      <div class="muted">${hint}</div><div id="${id}"></div></details>`;
    $("checksResults").innerHTML =
      section("Duplicate reactions", s.duplicate_reactions, "Each row is one member of a duplicate group.", "chkDup") +
      section("Reactions without a gene rule", s.no_gpr, s.no_gpr_pct != null ? `${s.no_gpr_pct}% of internal and transport reactions.` : "", "chkGpr") +
      section("Genes with no reaction", s.unused_genes, "Genes defined in the model that no reaction uses.", "chkGene") +
      section("Metabolites in no reaction", s.orphan_metabolites, "Safe to delete, or the reactions they belong to are missing.", "chkMet") +
      section("Reactions with no metabolites", s.empty_reactions, "", "chkEmpty");
    diagTable("chkDup", "chkDupTable", [{ key: "id", label: "Reaction" }, { key: "equation", label: "Equation" }, { key: "duplicates", label: "Duplicates", value: r => r.duplicates.join("; ") },
      { key: "relation", label: "Relation" }, { key: "gene_reaction_rule", label: "GPR" }], data.duplicates,
      r => [entityLink("rxn", r.id), `<span class="wrap ent-eq">${equationHtml(r.equation)}</span>`, entityLinkList("rxn", r.duplicates), escapeHtml(r.relation), gprHtml(r.gene_reaction_rule)], "duplicate_reactions.csv");
    diagTable("chkGpr", "chkGprTable", [{ key: "id", label: "Reaction" }, { key: "name", label: "Name" }, { key: "type", label: "Type" }, { key: "subsystem", label: "Subsystem" }, { key: "equation", label: "Equation" }], data.no_gpr,
      r => [entityLink("rxn", r.id), escapeHtml(r.name), reactionTypeBadge(r.type), escapeHtml(r.subsystem || "—"), `<span class="wrap ent-eq">${equationHtml(r.equation)}</span>`], "reactions_without_gpr.csv");
    diagTable("chkGene", "chkGeneTable", [{ key: "id", label: "Gene" }, { key: "name", label: "Name" }], data.unused_genes, r => [escapeHtml(r.id), escapeHtml(r.name || "—")], "unused_genes.csv");
    diagTable("chkMet", "chkMetTable", [{ key: "id", label: "Metabolite" }, { key: "name", label: "Name" }, { key: "compartment", label: "Compartment" }], data.orphan_metabolites,
      r => [entityLink("met", r.id), escapeHtml(r.name || "—"), escapeHtml(r.compartment || "—")], "orphan_metabolites.csv");
    diagTable("chkEmpty", "chkEmptyTable", [{ key: "id", label: "Reaction" }, { key: "name", label: "Name" }], data.empty_reactions, r => [escapeHtml(r.id), escapeHtml(r.name || "—")], "empty_reactions.csv");
  }));
}

// ---- Annotation coverage per database -----------------------------------
async function renderAnnotationCoverage() {
  const host = $("annotation");
  if (!host || !MODEL_ID) return;
  if (!$("annCoverage")) host.insertAdjacentHTML("beforeend", `<div id="annCoverage"><h3>Annotation coverage per database</h3><div class="note">Reading the model's cross-references…</div></div>`);
  try {
    const d = await diagPost("/api/annotation-coverage", {});
    const card = (e, key) => `
      <article class="ann-cov-card">
        <h4>${escapeHtml(e.label)} <span class="stoich">${e.annotated} of ${e.total} have at least one cross-reference${e.pct_annotated != null ? ` (${Math.round(e.pct_annotated)}%)` : ""}</span></h4>
        ${e.databases.length ? `<table class="ann-cov-table"><tbody>${e.databases.map(x => `<tr title="${escapeHtml(x.example || "")}">
          <td class="ann-db">${escapeHtml(x.database)}</td>
          <td class="ann-bar"><span style="width:${Math.max(2, x.pct)}%"></span></td>
          <td class="num">${x.count}</td><td class="num">${Math.round(x.pct)}%</td></tr>`).join("")}</tbody></table>` : `<div class="note">No cross-references found.</div>`}
        ${e.unannotated ? `<button type="button" class="secondary" data-ann-dl="${key}">Download the ${e.unannotated} without any (CSV)</button>` : ""}
      </article>`;
    $("annCoverage").innerHTML = `<h3>Annotation coverage per database</h3><div class="note">${escapeHtml(d.note)}</div>
      <div class="ann-cov-grid">${card(d.metabolites, "metabolites")}${card(d.reactions, "reactions")}${card(d.genes, "genes")}</div>`;
    $("annCoverage").querySelectorAll("[data-ann-dl]").forEach(b => b.addEventListener("click", () =>
      diagCsv(`unannotated_${b.dataset.annDl}.csv`, [{ key: "id", label: "ID" }, { key: "name", label: "Name" }], d[b.dataset.annDl].unannotated_entities)));
  } catch (err) {
    $("annCoverage").innerHTML = `<h3>Annotation coverage per database</h3><div class="note error">${escapeHtml(err.message)}</div>`;
  }
}

// ---- "Why is it blocked?" ------------------------------------------------
async function showWhyBlocked(reactionId) {
  const box = $("gapsWhy");
  if (!box) return;
  box.innerHTML = `<div class="note">Looking at the network around ${escapeHtml(reactionId)}…</div>`;
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  try {
    const d = await diagPost("/api/why-blocked", { reaction_id: reactionId });
    const status = (m, dir) => m.problems[dir] === undefined ? "" :
      m.problems[dir] === null ? `<span class="badge good">ok</span>` :
      m.problems[dir] === "no_supply" ? `<span class="badge bad">nothing supplies it</span>` : `<span class="badge bad">nothing uses it</span>`;
    const dirs = Object.keys((d.metabolites[0] || { problems: {} }).problems);
    box.innerHTML = `
      <div class="why-card">
        <div class="why-head"><h3>Why is ${escapeHtml(d.id)} blocked?</h3><button type="button" class="secondary" id="whyClose">Close</button></div>
        <div class="ent-eq wrap">${equationHtml(d.equation)}</div>
        <div class="stoich">${escapeHtml(d.name || "")} · bounds ${fmt(d.lower_bound, 2)} to ${fmt(d.upper_bound, 2)}${d.gene_reaction_rule ? " · GPR: " + escapeHtml(d.gene_reaction_rule) : ""}</div>
        ${d.scenario ? `<div class="note why-scenario"><strong>Probably not a problem.</strong> ${escapeHtml(d.scenario)}</div>` : ""}
        <ul class="why-reasons">${d.reasons.map(r => `<li>${escapeHtml(r)}</li>`).join("")}</ul>
        ${d.scenario ? `<details class="why-detail"><summary>Show the metabolites around this reaction</summary>` : ""}
        <div class="table-wrap"><table><thead><tr><th>Metabolite</th><th>Role</th><th>Makers (live / all)</th><th>Users (live / all)</th><th>GapFind</th>${dirs.map(x => `<th>${x}</th>`).join("")}<th>Neighbouring reactions that could help</th></tr></thead><tbody>${
          d.metabolites.map(m => `<tr class="${d.culprits.includes(m.id) ? "why-culprit" : ""}">
            <td>${entityLink("met", m.id)}<div class="stoich">${escapeHtml(m.name)}</div></td><td>${m.role}</td>
            <td class="num">${m.live_producers} / ${m.producers}</td><td class="num">${m.live_consumers} / ${m.consumers}</td>
            <td>${m.dead_end ? `<span class="badge bad">${escapeHtml(m.dead_end)}</span>` : "—"}</td>
            ${dirs.map(x => `<td>${status(m, x)}</td>`).join("")}
            <td class="wrap">${m.neighbours.length ? m.neighbours.map(n => `${entityLink("rxn", n.id)}${n.blocked ? " (blocked)" : ""}`).join(", ") : "—"}</td></tr>`).join("")}</tbody></table></div>
        ${d.scenario ? `</details>` : ""}
        ${d.suggestions.length ? `<ul class="why-fixes">${d.suggestions.map(r => `<li>${escapeHtml(r)}</li>`).join("")}</ul>` : ""}
        <div class="toolbar"><button type="button" id="whyTrace">Trace it in the Pathway Tracer</button>
          <span class="muted">Starts at this reaction and follows every possible route to ${escapeHtml(d.culprits[0] || (d.metabolites[0] || {}).id || "its first metabolite")}.</span></div>
      </div>`;
    $("whyClose").addEventListener("click", () => { box.innerHTML = ""; });
    $("whyTrace").addEventListener("click", () => {
      goToTab("tracer");
      $("trcStart").value = d.id; $("trcTarget").value = d.culprits[0] || (d.metabolites[0] || {}).id || "";
      ["trcStart", "trcTarget"].forEach(i => $(i).dispatchEvent(new Event("input")));
      $("trcMode").value = "all"; $("trcHops").value = "2";
      runTracer();
    });
  } catch (err) {
    box.innerHTML = `<div class="note error">${escapeHtml(err.message)}</div>`;
  }
}

document.addEventListener("click", ev => {
  const b = ev.target.closest && ev.target.closest("[data-why]");
  if (b) showWhyBlocked(b.dataset.why);
});

function renderDiagExtras() {
  renderSourceScreen();
  renderEnergyCycles();
  renderModelChecks();
  renderAnnotationCoverage();
}
