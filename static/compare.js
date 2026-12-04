// ---------------------------------------------------------------------------
// Debugging Toolkit: Compare Models tab.
// Compares the loaded model (A) with a second uploaded model (B): similarity scores and growth first, then naming
// conventions, then genes / metabolites / reactions / biomass components split into shared, shared-but-different
// (with the exact differences) and only-in-one lists, then subsystem, compartment and medium comparisons.
// Every list can be searched, filtered by difference type and exported. Loaded after app.js and list_export.js.
// ---------------------------------------------------------------------------
let COMPARE_RESULT = null;
const COMPARE_PREVIEW_LIMIT = 300;
const CMP_GROUPS = {};      // "section:group" -> { columns, rows, types }

const COMPARE_SECTIONS = [
  { key: "genes", title: "Genes" },
  { key: "metabolites", title: "Metabolites" },
  { key: "reactions", title: "Reactions" },
  { key: "biomass", title: "Biomass components" },
];

function renderModelCompare() {
  COMPARE_RESULT = null;
  $("compare").innerHTML = `
    <h2>Compare models</h2>
    <div class="note">
      Compare the loaded model (<strong>A</strong>) with a second model (<strong>B</strong>). The report starts with similarity scores, growth and the
      <strong>medium</strong> of both models, then the naming conventions, then genes, metabolites, reactions and biomass components split into what both models
      share, what is <strong>shared but different</strong> and what is only in one of them. Items are matched by identical id, then MetaNetX id, then (metabolites)
      id without the compartment tag, then (genes) name, and finally (reactions) by <strong>equation once the metabolites are paired</strong>, so a reaction renamed between
      the models is still found. For paired items the exact differences are listed: flux bounds, reversibility, stoichiometry, direction, gene rule, subsystem,
      objective coefficient, and metabolite formula and charge. Subsystem, compartment and medium comparisons follow. Nothing is changed in either model.
    </div>
    <div class="toolbar">
      <label for="compareFile">Model B</label>
      <input id="compareFile" type="file" accept=".xml,.sbml,.json,.yml,.yaml,.mat,.gz,.zip,.bz2">
      <button id="compareRunBtn" type="button" disabled>Compare models</button>
    </div>
    <div id="compareStatus" class="debug-status"></div>
    <div id="compareResults"></div>
    <div class="bench-sec">
      <h3>In-depth benchmark</h3>
      <div class="note">Goes further than the lists above: reactions and metabolites matched by formula, charge and stoichiometry (not only by id) with Jaccard scores,
        biomass components, GAM/NGAM, uptake and secretion, main carbon and nitrogen source, essential exchanges and FVA flux ranges of the core carbon reactions.
        Model A is the loaded model.</div>
      ${benchControlsHtml("cmpb")}
    </div>
  `;
  $("compareFile").addEventListener("change", () => { $("compareRunBtn").disabled = !$("compareFile").files[0]; });
  $("compareRunBtn").addEventListener("click", runModelCompare);
  benchSetup("cmpb", { name: (typeof MODEL_NAME !== "undefined" && MODEL_NAME) || "Loaded model", id: () => MODEL_ID });
}

async function runModelCompare() {
  const file = $("compareFile").files[0];
  if (!file) return;
  if (!MODEL_ID) { $("compareStatus").innerHTML = `<span class="error">Model session expired — please re-run the initial analysis.</span>`; return; }
  $("compareRunBtn").disabled = true;
  $("compareStatus").textContent = "Comparing the two models…";
  $("compareResults").innerHTML = "";
  try {
    const form = new FormData();
    form.append("model_id", MODEL_ID);
    form.append("model_b", file);
    const res = await fetch("/api/compare-models", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "Comparison failed");
    COMPARE_RESULT = data;
    $("compareStatus").textContent = "";
    drawModelCompare();
  } catch (err) {
    $("compareStatus").innerHTML = `<span class="error">${escapeHtml(err.message)}</span>`;
  } finally {
    $("compareRunBtn").disabled = false;
  }
}

// --- Columns ---------------------------------------------------------------

const cmpTail = key => key === "genes" ? [{ key: "name", label: "Name" }] : [{ key: "metanetx_id", label: "MetaNetX id" }, { key: "name", label: "Name" }];
const cmpPct = x => x == null ? "—" : `${Math.round(100 * x)}%`;

function compareColumns(sectionKey, group) {
  const idA = { key: "id_a", label: "Model A id" }, idB = { key: "id_b", label: "Model B id" };
  const side = (g) => {
    if (sectionKey === "reactions") return [{ key: "equation_" + g, label: "Equation" }, { key: "subsystem_" + g, label: "Subsystem" }, { key: "gpr_" + g, label: "GPR" },
      { key: "lb_" + g, label: "LB" }, { key: "ub_" + g, label: "UB" }];
    if (sectionKey === "metabolites") return [{ key: "formula_" + g, label: "Formula" }, { key: "charge_" + g, label: "Charge" }, { key: "compartment_" + g, label: "Compartment" }];
    if (sectionKey === "genes") return [{ key: "n_reactions", label: "# Reactions" }];
    return [];
  };
  if (group === "only_a") return [idA, ...cmpTail(sectionKey), ...side("a")];
  if (group === "only_b") return [idB, ...cmpTail(sectionKey), ...side("b")];
  const cols = [idA, idB, ...cmpTail(sectionKey), { key: "matched_by", label: "Matched by" }, { key: "differences", label: "Differences" }];
  if (sectionKey === "reactions") {
    cols.push({ key: "lb_a", label: "LB A" }, { key: "ub_a", label: "UB A" }, { key: "lb_b", label: "LB B" }, { key: "ub_b", label: "UB B" },
      { key: "equation_a", label: "Equation A" }, { key: "equation_b", label: "Equation B" }, { key: "gpr_a", label: "GPR A" }, { key: "gpr_b", label: "GPR B" },
      { key: "subsystem_a", label: "Subsystem A" }, { key: "subsystem_b", label: "Subsystem B" });
  }
  if (sectionKey === "metabolites") cols.push({ key: "formula_a", label: "Formula A" }, { key: "formula_b", label: "Formula B" }, { key: "charge_a", label: "Charge A" }, { key: "charge_b", label: "Charge B" });
  if (sectionKey === "genes") cols.push({ key: "n_reactions_a", label: "# Reactions A" }, { key: "n_reactions_b", label: "# Reactions B" });
  if (sectionKey === "biomass") cols.push({ key: "coefficient_a", label: "Coefficient A" }, { key: "coefficient_b", label: "Coefficient B" });
  return cols;
}

// --- Drawing ---------------------------------------------------------------

function compareNamingCell(info) {
  const cov = info.coverage ? ` · ${(info.coverage * 100).toFixed(0)}% of ids` : "";
  const ex = info.example ? `<div class="stoich">e.g. ${escapeHtml(info.example)}${cov}</div>` : "";
  return `<strong>${escapeHtml(info.label)}</strong>${ex}`;
}

function compareConsistencyBadge(consistent) {
  if (consistent === true) return `<span class="badge good">consistent</span>`;
  if (consistent === false) return `<span class="badge bad">differs</span>`;
  return `<span class="badge warn" title="Neither model's ids were recognized, so this can't be confirmed">can't tell</span>`;
}

function compareNamingHtml(naming) {
  const verdict = naming.any_inconsistent
    ? `<div class="note">The two models use <strong>different conventions</strong>. Identical-id matching will miss items, so matching falls back to MetaNetX ids, compartment-stripped ids and equations.</div>`
    : naming.all_consistent
      ? `<div class="note" style="background:#ecfdf5;border-color:#a7f3d0;color:#047857;">Both models use the same naming conventions.</div>`
      : `<div class="note">Some conventions could not be recognized in either model, so consistency can't be confirmed for them.</div>`;
  return `
    <h3>Naming conventions</h3>${verdict}
    <div class="table-wrap" style="max-height:none;"><table>
      <thead><tr><th></th><th>Model A: ${escapeHtml(COMPARE_RESULT.labels.a)}</th><th>Model B: ${escapeHtml(COMPARE_RESULT.labels.b)}</th><th>Consistent?</th></tr></thead>
      <tbody>${naming.rows.map(r => `<tr><td>${escapeHtml(r.aspect)}</td><td>${compareNamingCell(r.model_a)}</td><td>${compareNamingCell(r.model_b)}</td><td>${compareConsistencyBadge(r.consistent)}</td></tr>`).join("")}</tbody>
    </table></div>`;
}

function compareOverviewHtml(r) {
  const card = (value, label, tip) => `<div class="mini-stat"${tip ? ` title="${escapeHtml(tip)}"` : ""}><div class="mini-stat-value">${value}</div><div class="mini-stat-label">${label}</div></div>`;
  const g = r.growth || {}, fa = g.a && g.a.objective, fb = g.b && g.b.objective;
  const delta = fa != null && fb != null && fa > 0 ? ` <span class="stoich">(${fb >= fa ? "+" : ""}${fmt(100 * (fb - fa) / fa, 1)}%)</span>` : "";
  const differ = ["genes", "metabolites", "reactions"].reduce((n, k) => n + (r[k].counts.differ || 0), 0);
  return `
    <h3>At a glance</h3>
    <div class="mini-stats">
      ${card(cmpPct(r.overall_similarity), "overall similarity", "Average of shared / (shared + only A + only B) over genes, metabolites and reactions")}
      ${COMPARE_SECTIONS.filter(s => r[s.key].counts).map(s => card(cmpPct(r[s.key].counts.similarity), `${s.title.toLowerCase()} in common`, `${r[s.key].counts.shared} of ${r[s.key].counts.shared + r[s.key].counts.only_a + r[s.key].counts.only_b} items are in both models`)).join("")}
      ${card(differ, "paired items that differ", "Genes, metabolites and reactions found in both models but not identical")}
      ${card(`${fa == null ? "—" : fmt(fa)} → ${fb == null ? "—" : fmt(fb)}${delta}`, "growth A → B (1/h)", `Objective value of each model with its own bounds. A: ${g.a ? g.a.status : ""}, B: ${g.b ? g.b.status : ""}`)}
    </div>`;
}

function compareSummaryHtml(result) {
  const rows = COMPARE_SECTIONS.filter(s => result[s.key].counts).map(s => {
    const c = result[s.key].counts;
    return `<tr><td>${s.title}</td><td>${c.total_a}</td><td><strong>${c.shared}</strong></td><td>${c.identical}</td><td>${c.differ ? `<strong>${c.differ}</strong>` : 0}</td><td>${c.only_a}</td><td>${c.only_b}</td><td>${c.total_b}</td><td>${cmpPct(c.similarity)}</td></tr>`;
  }).join("");
  const typeBits = ["metabolites", "reactions", "genes", "biomass"].filter(k => result[k].diff_types && Object.keys(result[k].diff_types).length).map(k =>
    `<div><strong>${k[0].toUpperCase() + k.slice(1)}:</strong> ${Object.entries(result[k].diff_types).sort((a, b) => b[1] - a[1]).map(([t, n]) => `<span class="badge warn">${escapeHtml(t)} ${n}</span>`).join(" ")}</div>`).join("");
  return `
    <h3>Summary</h3>
    <div class="table-wrap" style="max-height:none;"><table>
      <thead><tr><th></th><th>In model A</th><th>Shared</th><th>…identical</th><th>…but differ</th><th>Only in A</th><th>Only in B</th><th>In model B</th><th>In common</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
    ${typeBits ? `<div class="note" style="margin-top:8px"><strong>What differs in paired items</strong>${typeBits}</div>` : ""}`;
}

// A list (one group of one section) with its own search box and difference-type filter.
function compareGroupHtml(sectionKey, group, label, rows, columnGroup, open) {
  const key = `${sectionKey}:${group}`;
  const columns = compareColumns(sectionKey, columnGroup || group);
  const types = [...new Set(rows.flatMap(r => r.diff_types || []))].sort();
  CMP_GROUPS[key] = { columns, rows, types };
  const filter = rows.length ? `<div class="toolbar">${exportButtonsHtml(key)}
      <input type="text" data-cmp-search="${key}" placeholder="Search this list…" style="max-width:220px">
      ${types.length ? `<select data-cmp-type="${key}"><option value="">Any difference</option>${types.map(t => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join("")}</select>` : ""}
      <span class="stoich" data-cmp-count="${key}"></span></div><div data-cmp-body="${key}"></div>` : "Nothing in this group.";
  return `
    <details class="memote-issue" ${open ? "open" : ""}>
      <summary><strong>${escapeHtml(label)}</strong><span class="badge">${rows.length}</span></summary>
      <div class="memote-issue-body">${filter}</div>
    </details>`;
}

function compareDrawGroupBody(key) {
  const g = CMP_GROUPS[key]; if (!g) return;
  const root = $("compareResults");
  if (!root.querySelector(`[data-cmp-body="${key}"]`)) return;     // empty group: no table drawn
  const q = ((root.querySelector(`[data-cmp-search="${key}"]`) || {}).value || "").toLowerCase();
  const t = (root.querySelector(`[data-cmp-type="${key}"]`) || {}).value || "";
  const rows = g.rows.filter(r => (!t || (r.diff_types || []).includes(t) || r.status === t) &&
    (!q || g.columns.some(c => String(r[c.key] ?? "").toLowerCase().includes(q))));
  g.filtered = rows;
  root.querySelector(`[data-cmp-body="${key}"]`).innerHTML = previewTableHtml(g.columns, rows, COMPARE_PREVIEW_LIMIT);
  root.querySelector(`[data-cmp-count="${key}"]`).textContent = rows.length === g.rows.length ? "" : `${rows.length} of ${g.rows.length}`;
}

function compareBiomassHeaderHtml(b) {
  const one = (side, r) => r
    ? `<div><strong>Model ${side}:</strong> ${escapeHtml(r.id)} <span class="stoich">${escapeHtml(r.name)} · ${r.n_components} metabolites</span></div>`
    : `<div><strong>Model ${side}:</strong> not found</div>`;
  return `<div class="note" style="background:#f8fafc;border-color:var(--line);color:var(--text);">${one("A", b.reaction_a)}${one("B", b.reaction_b)}${b.error ? `<div class="error">${escapeHtml(b.error)}</div>` : ""}</div>`;
}

function compareSectionHtml(result, section) {
  const data = result[section.key];
  const header = section.key === "biomass" ? compareBiomassHeaderHtml(data) : "";
  if (!data.counts) return `<h3>${section.title}</h3>${header}`;
  return `
    <h3 id="cmp-${section.key}">${section.title}</h3>${header}
    ${data.differ.length ? compareGroupHtml(section.key, "differ", "In both models, but different", data.differ, "shared", true) : ""}
    ${compareGroupHtml(section.key, "only_a", "Only in model A", data.only_a)}
    ${compareGroupHtml(section.key, "only_b", "Only in model B", data.only_b)}
    ${compareGroupHtml(section.key, "shared", "In both models (all paired items)", data.shared)}`;
}

// A flat table with a status filter and search (subsystems, compartments, medium).
function compareTableHtml(key, title, note, columns, rows, statusLabels) {
  CMP_GROUPS[key] = { columns, rows, types: [] };
  const opts = statusLabels ? Object.entries(statusLabels).map(([v, l]) => `<option value="${v}">${escapeHtml(l)}</option>`).join("") : "";
  return `
    <h3>${title}</h3>
    ${note ? `<div class="note">${note}</div>` : ""}
    <div class="toolbar">${exportButtonsHtml(key)}
      <input type="text" data-cmp-search="${key}" placeholder="Search…" style="max-width:220px">
      ${opts ? `<select data-cmp-type="${key}"><option value="">All</option>${opts}</select>` : ""}
      <span class="stoich" data-cmp-count="${key}"></span></div>
    <div data-cmp-body="${key}"></div>`;
}

function compareExtraSectionsHtml(r) {
  const sub = r.subsystems;
  const subNote = sub.none_a || sub.none_b
    ? `<strong>${sub.none_a && sub.none_b ? "Neither model has" : sub.none_a ? "Model A has no" : "Model B has no"} subsystem annotation.</strong> Subsystem counts are only meaningful when both models are annotated.`
    : `Reactions per subsystem in each model. “Paired” is how many of them were matched to a reaction in the other model. Sorted by the largest size difference.`;
  const subRows = sub.rows.map(x => ({ ...x, status_label: { both: "in both", only_a: "only in A", only_b: "only in B" }[x.status] }));
  const comp = r.compartments.rows;
  const med = r.medium;
  const medNote = `Uptake rates (mmol/gDW/h) of every exchange that allows uptake. Exchanges are paired through their metabolite. A: <strong>${med.counts.open_a}</strong> open, B: <strong>${med.counts.open_b}</strong> open;
    ${med.counts.both} identical, ${med.counts.differ} with a different rate, ${med.counts.only_a} open only in A, ${med.counts.only_b} open only in B. Growth differences between models usually start here.`;
  return [
    compareTableHtml("subsystems:all", "Subsystems", subNote,
      [{ key: "subsystem", label: "Subsystem" }, { key: "n_a", label: "Reactions A" }, { key: "n_b", label: "Reactions B" }, { key: "delta", label: "B − A" }, { key: "paired", label: "Paired" }, { key: "status_label", label: "Present" }],
      subRows, { both: "in both", only_a: "only in A", only_b: "only in B" }),
    compareTableHtml("compartments:all", "Compartments", "", [{ key: "compartment", label: "Compartment" }, { key: "name_a", label: "Name in A" }, { key: "name_b", label: "Name in B" },
      { key: "mets_a", label: "Metabolites A" }, { key: "mets_b", label: "Metabolites B" }, { key: "rxns_a", label: "Reactions A" }, { key: "rxns_b", label: "Reactions B" }], comp, null),
    compareTableHtml("medium:all", "Medium (open uptakes)", medNote, [{ key: "metabolite", label: "Metabolite" }, { key: "name", label: "Name" }, { key: "exchange_a", label: "Exchange A" }, { key: "exchange_b", label: "Exchange B" },
      { key: "uptake_a", label: "Uptake A" }, { key: "uptake_b", label: "Uptake B" }, { key: "status", label: "Status" }, { key: "note", label: "Note" }], med.rows,
      { differ: "different rate", only_a: "open only in A", only_b: "open only in B", both: "identical" }),
  ].join("");
}

function compareReportButtonsHtml() {
  const base = `/api/compare-models/${encodeURIComponent(MODEL_ID)}/report`;
  return `<div class="toolbar">
    <strong>Comparison report:</strong>
    <a href="${base}?format=xlsx" download><button type="button" style="background:var(--accent);color:#fff;">Download Excel (.xlsx)</button></a>
    <a href="${base}?format=html" download><button type="button">Download HTML</button></a>
  </div>`;
}

function drawModelCompare() {
  const r = COMPARE_RESULT;
  if (!r) return;
  Object.keys(CMP_GROUPS).forEach(k => delete CMP_GROUPS[k]);
  const root = $("compareResults");
  root.innerHTML = [compareReportButtonsHtml(), compareOverviewHtml(r), compareNamingHtml(r.naming), compareSummaryHtml(r),
    ...COMPARE_SECTIONS.map(s => compareSectionHtml(r, s)), compareExtraSectionsHtml(r)].join("");
  Object.keys(CMP_GROUPS).forEach(k => {
    compareDrawGroupBody(k);
    root.querySelectorAll(`[data-cmp-search="${k}"], [data-cmp-type="${k}"]`).forEach(el => el.addEventListener("input", () => compareDrawGroupBody(k)));
  });
  wireExportButtons(root, key => {
    const [sectionKey, group] = key.split(":");
    const g = CMP_GROUPS[key];
    return { filename: `model_comparison_${sectionKey}_${group}.csv`, columns: g.columns, rows: g.filtered || g.rows };
  });
}
