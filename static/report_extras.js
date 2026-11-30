// ---------------------------------------------------------------------------
// Extra sections of the "Generate report" HTML, mirroring newer parts of the live app:
// compartments, ATP maintenance (GAM / NGAM) with warnings, diet detail, annotation coverage,
// MEMOTE score (when it has been run), and the Uptake & secretion section.
// Everything here is static HTML (no links or scripts) built from DATA / MEMOTE_STATE.
// Loaded after app.js and uptake.js; app.js calls these from the report builders.
// ---------------------------------------------------------------------------
const REPORT_EXTRA_CSS = `
  .rx-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; margin:8px 0 16px; }
  .rx-card { border:1px solid var(--border); border-radius:12px; padding:14px 16px; background:var(--card-alt); min-width:0; }
  .rx-card.missing { border-style:dashed; }
  .rx-title { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); margin-bottom:6px; }
  .rx-value { font-size:20px; font-weight:700; line-height:1.25; }
  .rx-value span { font-size:12px; font-weight:400; color:var(--muted); }
  .rx-sub { font-size:12px; color:var(--muted); margin-top:4px; }
  .rx-chips span { display:inline-block; margin:2px 4px 2px 0; padding:2px 9px; border-radius:999px; background:var(--accent-soft); color:var(--accent-dark); font-size:12px; }
  .rx-bar { height:8px; border-radius:99px; background:var(--border-soft); overflow:hidden; }
  .rx-bar i { display:block; height:100%; }
  .rx-row { display:grid; grid-template-columns:minmax(120px,220px) 1fr 52px; gap:10px; align-items:center; font-size:12.5px; margin:5px 0; }
`;

function rxEsc(x) { return escapeHtml(x == null ? "" : x); }
function rxNote(items) { return items.map(w => `<div class="report-note">${w}</div>`).join(""); }

function reportCompartmentsHtml() {
  const s = DATA.stats || {};
  const chips = (s.compartment_details || []).map(c => `<span title="Compartment code: ${rxEsc(c.id)}">${rxEsc(c.name)}</span>`).join("");
  const conv = s.compartment_convention || {};
  return `<h3>Compartments</h3><div class="rx-chips">${chips || "—"}</div>
    ${conv.label ? `<div class="report-meta">Compartment convention: ${rxEsc(conv.label)}</div>` : ""}`;
}

function reportMaintenanceHtml() {
  const m = DATA.maintenance || { gam: [], ngam: [] };
  const card = (title, items, warns) => `<div class="rx-card ${items.length ? "" : "missing"}">
    <div class="rx-title">${title}</div>${items.length ? items.join("") : `<div class="rx-value">not found</div>`}${rxNote(warns)}</div>`;
  const gam = m.gam.map(g => `<div class="rx-value">${fmt(g.coefficient)} <span>mmol ATP / gDW biomass</span></div><div class="rx-sub">in <code>${rxEsc(g.reaction)}</code></div>`);
  const ngam = m.ngam.map(n => `<div class="rx-value">${fmt(n.lower_bound)} <span>mmol ATP / gDW / h minimum${n.forced ? "" : " (not forced)"}</span></div>
    <div class="rx-sub"><code>${rxEsc(n.id)}</code> ${rxEsc(n.name || "")} · bounds [${fmt(n.lower_bound)}, ${fmt(n.upper_bound)}]</div>`);
  const gw = [], nw = [];
  if (!m.gam.length) gw.push("<strong>No GAM found.</strong> The biomass/objective reaction does not consume ATP, so the energy cost of growth is not modelled.");
  if (!m.ngam.length) nw.push("<strong>No NGAM found.</strong> No ATP-hydrolysis maintenance reaction (such as ATPM) was found.");
  else if (!m.ngam.some(n => n.forced)) nw.push("The NGAM reaction has no forced lower bound (it is 0), so maintenance is optional.");
  if (m.ngam.some(n => n.forced) && ((DATA.stats || {}).wt_growth || 0) < 1e-9)
    nw.push("The model cannot grow while a forced NGAM must be met; broken ATP regeneration can be the cause.");
  return `<h3>ATP maintenance (GAM / NGAM)</h3><div class="rx-grid">${card("GAM — growth-associated", gam, gw)}${card("NGAM — non-growth-associated", ngam, nw)}</div>`;
}

function reportDietHtml() {
  const d = DATA.diet;
  if (!d) return "";
  const labels = { none: "Model's original bounds", complete: "Complete media", minimal: "Minimal media (computed)", custom: "Custom diet" };
  const unmatched = (d.unmatched || []).length
    ? `<div class="report-note">Unmatched diet entries (no matching exchange reaction in this model): ${d.unmatched.map(u => `<code>${rxEsc(u.id)}</code> (${fmt(u.flux, 4)})`).join(", ")}</div>` : "";
  return `<h3>Diet / media</h3><div class="report-meta"><strong>${rxEsc(labels[d.mode] || d.mode)}.</strong> ${rxEsc(d.note || "")}</div>${unmatched}`;
}

function reportReactionStatsHtml() {
  const rows = DATA.reactions || [];
  if (!rows.length) return "";
  const withGpr = rows.filter(r => (r.gene_reaction_rule || "").trim()).length;
  const withSub = rows.filter(r => (r.subsystem || "").trim()).length;
  const pct = n => `${fmt(100 * n / rows.length, 1)}% (${n} of ${rows.length})`;
  return `<h3>Annotation coverage</h3>${staticTableHtml([{ key: "k", label: "Reactions with" }, { key: "v", label: "Share" }], [
    { k: "A gene-protein-reaction (GPR) rule", v: pct(withGpr) }, { k: "A subsystem", v: pct(withSub) }])}`;
}

function reportMemoteHtml() {
  const st = typeof MEMOTE_STATE !== "undefined" ? MEMOTE_STATE : null;
  if (!st || st.status !== "done" || !st.result) return "";
  const r = st.result;
  const colour = x => x >= 0.8 ? "var(--good)" : x >= 0.5 ? "var(--warn)" : "var(--bad)";
  const bars = (r.sections || []).map(sec => `<div class="rx-row"><span>${rxEsc(sec.title)}</span>
    <div class="rx-bar"><i style="width:${Math.round((sec.score || 0) * 100)}%;background:${colour(sec.score || 0)}"></i></div><strong>${memotePct(sec.score)}</strong></div>`).join("");
  const partial = ((r.meta || {}).skipped_slow_tests || []).length ? " (partial: some slow checks were skipped)" : "";
  const issues = Object.values(r.tests || {}).filter(t => t.scored && t.status === "issue").sort((a, b) => b.impact - a.impact).slice(0, 15)
    .map(t => ({ t: t.title, n: t.data_count == null ? "—" : t.data_count, s: memotePct(t.score) }));
  return `<h3>MEMOTE</h3><div class="rx-card"><div class="rx-title">MEMOTE total score${partial}</div>
    <div class="rx-value" style="color:${colour(r.total_score || 0)}">${memotePct(r.total_score)}</div>${bars}</div>
    ${issues.length ? `<div class="report-meta">Largest issues</div>${staticTableHtml([{ key: "t", label: "Check" }, { key: "n", label: "Affected" }, { key: "s", label: "Score" }], issues)}` : ""}`;
}

// Extra blocks appended to the Overview section.
function reportOverviewExtrasHtml() {
  return reportCompartmentsHtml() + reportMaintenanceHtml() + reportDietHtml() + reportReactionStatsHtml() + reportMemoteHtml();
}

function reportUptakeSectionHtml() {
  const u = DATA.uptake_secretion;
  if (!u) return "";
  const card = (title, main, el, unit) => `<div class="rx-card ${main ? "" : "missing"}"><div class="rx-title">${title}</div>${main
    ? `<div class="rx-value">${rxEsc(main.name)}</div><div class="rx-sub"><code>${rxEsc(main.id)}</code> · ${rxEsc(main.formula || "")} · ${fmt(main.rate, 3)} mmol/gDW/h ·
       ${main[el === "C" ? "c_atoms" : "n_atoms"]} ${el} per molecule = ${fmt(main[el === "C" ? "carbon" : "nitrogen"], 3)} ${unit}</div>`
    : `<div class="rx-value">none found</div>`}</div>`;
  const warns = [];
  if (!u.carbon_main) warns.push("<strong>No carbon source found.</strong> Nothing containing carbon is taken up in the current solution (or the metabolites have no formulas).");
  if (!u.nitrogen_main) warns.push("<strong>No nitrogen source found.</strong> No nitrogen-containing uptake carries flux in the current solution.");
  if (u.no_formula) warns.push(`${u.no_formula} exchanged metabolite(s) have no formula, so their carbon/nitrogen content could not be counted.`);
  const base = [{ key: "id", label: "Exchange" }, { key: "name", label: "Metabolite" }, { key: "formula", label: "Formula" },
    { key: "rate", label: "Rate" }, { key: "lower_bound", label: "LB" }, { key: "upper_bound", label: "UB" }];
  const share = r => (r.share == null ? "inorganic" : `${fmt(r.share * 100, 3)} %`);
  const t = (cols, rows) => staticTableHtml(base.concat(cols), rows, { emptyMessage: "None in the current solution.", digits: 4 });
  return `<section class="report-section">
    <h2 id="sec-uptake">Uptake &amp; secretion</h2>
    <div class="report-meta">What the model takes in and gives off in the wild-type solution (mmol/gDW/h), under the diet chosen at upload.</div>
    <div class="rx-grid">${card("Main carbon source", u.carbon_main, "C", "C-mmol/gDW/h")}${card("Main nitrogen source", u.nitrogen_main, "N", "N-mmol/gDW/h")}</div>
    ${rxNote(warns)}
    <h3>Carbon sources</h3>${t([{ key: "c_atoms", label: "C atoms" }, { key: "carbon", label: "C taken up" }, { key: "share", label: "Share", value: share }], u.carbon || [])}
    <h3>Nitrogen sources</h3>${t([{ key: "n_atoms", label: "N atoms" }, { key: "nitrogen", label: "N taken up" }, { key: "share", label: "Share", value: share }], u.nitrogen || [])}
    <h3>All uptakes</h3>${t([], u.uptake || [])}
    <h3>All secretions</h3>${t([], u.secretion || [])}
  </section>`;
}
