// ---------------------------------------------------------------------------
// Pathway Tracer > Subsystem view. The model as a map of groups (subsystems or compartments): node size is the number
// of reactions, colour is how much of the group carries flux under the current diet, edges are shared metabolites
// (or, for compartments, the transport reactions between them). Click a group to list its reactions, or draw them.
// Backend: /api/subsystem-graph and /api/subsystem-detail (debugging/subsystem_view.py). Nothing changes the model.
// ---------------------------------------------------------------------------
const SUBV = { cy: null, graph: null, selected: null, detail: null, detailCy: null, mounted: false };

function subvPost(url, body) {
  return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model_id: MODEL_ID, ...body }) })
    .then(async res => { const d = await res.json(); if (!res.ok || d.error) throw new Error(d.error || "Request failed"); return d; });
}

function subvParams() {
  return {
    group_by: $("subvGroup").value, active_only: $("subvActive").checked, compartment: $("subvComp").value || null,
    focus: $("subvGroup").value === "subsystem" ? ($("subvFocus").value || null) : null,
    exclude_trivial_metabolites: $("subvHide").checked, currency_metabolites: currencyPayload(), min_shared: Number($("subvMin").value) || 1,
  };
}

function renderSubsystemView() {
  SUBV.cy = null; SUBV.detailCy = null; SUBV.graph = null; SUBV.selected = null; SUBV.detail = null;
  const comps = Object.keys(COMP_NAMES || {});
  $("trcSubView").innerHTML = `
    <div class="note">The whole model as a map of <strong>subsystems</strong> (or <strong>compartments</strong>). Node size is the number of reactions; colour shows how much of
      the group <strong>carries flux under the current diet</strong>. Two subsystems are joined when they share a metabolite (cofactors hidden by default), two compartments by the transport
      reactions between them. Tick <strong>Active flux only</strong> to keep just the reactions in use, pick a compartment to look at one place, and click a node to list or draw its reactions.</div>
    <div class="tracer-form">
      <div class="tracer-field"><label>Group by</label><select id="subvGroup"><option value="subsystem">Subsystem</option><option value="compartment">Compartment</option></select></div>
      <div class="tracer-field tracer-field-wide" id="subvFocusWrap"><label>Subsystem filter</label><select id="subvFocus" disabled><option value="">All subsystems</option></select></div>
      <div class="tracer-field"><label>Compartment</label><select id="subvComp"><option value="">All compartments</option>${comps.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(COMP_NAMES[c] || c)}</option>`).join("")}</select></div>
      <div class="tracer-field"><label>Colour by</label><select id="subvColor"><option value="fraction">Share of reactions active</option><option value="flux">Total flux</option><option value="comp">Main compartment</option></select></div>
      <div class="tracer-field"><label>Min. shared metabolites</label><input id="subvMin" type="number" min="1" max="50" value="1"></div>
      <div class="tracer-field"><label>&nbsp;</label><label class="debug-toggle tracer-inline-toggle"><input type="checkbox" id="subvActive"> Active flux only</label></div>
      <div class="tracer-field"><label>&nbsp;</label><label class="debug-toggle tracer-inline-toggle"><input type="checkbox" id="subvHide" checked> Hide cofactors</label></div>
      <div class="tracer-field"><label>&nbsp;</label>${currencyEditButton()}</div>
      <div class="tracer-field"><label>Find a group</label><input id="subvFind" type="text" placeholder="e.g. glycolysis"></div>
      <div class="tracer-field"><label>&nbsp;</label><button id="subvDraw" type="button">Draw</button></div>
    </div>
    <div id="subvNoSub" class="note hidden"></div>
    <div id="subvStatus" class="debug-status"></div>
    ${progressBarHtml("subvProgress")}
    <div id="subvMain" class="subv-main">
      <div class="subv-canvas"><div class="tracer-cy-wrap"><div id="subvCy" class="tracer-cy-container"></div></div>
        <div class="tracer-legend" id="subvLegend"></div></div>
      <aside id="subvSide" class="subv-side"><div class="note">Click a node to see its reactions.</div></aside>
    </div>
    <div id="subvTable"></div>`;
  $("subvDraw").addEventListener("click", drawSubsystemView);
  ["subvGroup", "subvFocus", "subvComp", "subvActive", "subvHide", "subvMin"].forEach(id => $(id).addEventListener("change", drawSubsystemView));
  $("subvGroup").addEventListener("change", () => { $("subvFocusWrap").classList.toggle("hidden", $("subvGroup").value !== "subsystem"); });
  $("subvColor").addEventListener("change", () => SUBV.graph && paintSubsystemGraph());
  $("subvFind").addEventListener("input", () => {
    if (!SUBV.cy) return;
    const q = $("subvFind").value.trim().toLowerCase();
    SUBV.cy.nodes().forEach(n => n.toggleClass("dim", !!q && !n.data("label").toLowerCase().includes(q)));
  });
}

// Lazy: draw the first time the sub-tab is opened.
function ensureSubsystemView() {
  if (!SUBV.mounted) { SUBV.mounted = true; renderSubsystemView(); drawSubsystemView(); }
}
function resetSubsystemView() { SUBV.mounted = false; SUBV.cy && SUBV.cy.destroy(); SUBV.detailCy && SUBV.detailCy.destroy(); SUBV.cy = SUBV.detailCy = null; }

async function drawSubsystemView() {
  $("subvStatus").textContent = "Building the map…"; progressStart("subvProgress");
  try {
    const g = await subvPost("/api/subsystem-graph", subvParams());
    SUBV.graph = g; SUBV.selected = null;
    fillSubsystemFilter(g);
    $("subvStatus").textContent = `${g.nodes.length} group(s), ${g.edges.length} link(s) · ${g.totals.shown} of ${g.totals.reactions} reactions shown, ${g.totals.active} carry flux.`;
    if (!g.nodes.length) { $("subvCy").innerHTML = `<div class="note">Nothing to show with these filters.</div>`; $("subvTable").innerHTML = ""; return; }
    paintSubsystemGraph();
    drawSubsystemTable();
  } catch (err) {
    $("subvStatus").innerHTML = `<span class="error">${escapeHtml(err.message)}</span>`;
  } finally { progressDone("subvProgress"); }
}

// Detect the model's subsystems and offer them as a filter; say so when the model has none.
function fillSubsystemFilter(g) {
  const info = g.subsystem_info || { has_subsystems: false, options: [] };
  const sel = $("subvFocus"), keep = sel.value, box = $("subvNoSub");
  if (!info.has_subsystems) {
    sel.innerHTML = `<option value="">No subsystems in this model</option>`; sel.disabled = true;
    box.classList.remove("hidden");
    box.innerHTML = `<strong>This model has no subsystem annotation.</strong> None of its ${info.total_reactions} reactions carries a subsystem (checked the subsystem field, notes, annotation and SBML groups),
      so there is nothing to filter by and every reaction falls into one “(no subsystem)” node. ${g.group_by === "subsystem" ? `<button type="button" id="subvToComp">Group by compartment instead</button>` : ""}`;
    const b = $("subvToComp");
    if (b) b.addEventListener("click", () => { $("subvGroup").value = "compartment"; $("subvFocusWrap").classList.add("hidden"); drawSubsystemView(); });
    return;
  }
  box.classList.add("hidden");
  sel.disabled = false;
  sel.innerHTML = `<option value="">All subsystems (${info.options.length})</option>` + info.options.map(o => `<option value="${escapeHtml(o.name)}">${escapeHtml(o.name)} (${o.n})</option>`).join("") +
    (info.unassigned ? `<option value="(no subsystem)">(no subsystem) (${info.unassigned})</option>` : "");
  if ([...sel.options].some(o => o.value === keep)) sel.value = keep;
  if (info.unassigned) box.classList.remove("hidden"), box.innerHTML = `${info.unassigned} of ${info.total_reactions} reactions have no subsystem and are grouped under “(no subsystem)”.`;
}

function subvColor(node, mode, compIndex) {
  if (mode === "comp") return LANE_COLORS[compIndex.indexOf(node.dominant_compartment) % LANE_COLORS.length] || "#64748b";
  const maxFlux = Math.max(...SUBV.graph.nodes.map(n => n.flux_sum), 1e-9);
  const t = mode === "flux" ? Math.sqrt(node.flux_sum / maxFlux) : node.active_fraction;
  // white -> green; groups with no flux at all stay grey
  if (node.n_active === 0) return "#cbd5e1";
  const l = 92 - 52 * t;
  return `hsl(145, 55%, ${l}%)`;
}

function paintSubsystemGraph() {
  const g = SUBV.graph, mode = $("subvColor").value;
  if (typeof cytoscape === "undefined") { $("subvCy").innerHTML = `<div class="note error">The network library did not load. Reload with Ctrl+F5.</div>`; return; }
  const compIndex = [...new Set(g.nodes.map(n => n.dominant_compartment))];
  const els = [
    ...g.nodes.map(n => ({ data: { id: n.id, label: n.label, size: 22 + 7 * Math.sqrt(n.n_reactions), color: subvColor(n, mode, compIndex), focus: !!n.focus, n } })),
    ...g.edges.map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target, w: 1 + Math.min(8, Math.log2(1 + e.shared) * 1.6), e } })),
  ];
  if (SUBV.cy) SUBV.cy.destroy();
  SUBV.cy = cytoscape({
    container: $("subvCy"), elements: els, wheelSensitivity: 0.25, maxZoom: 2.5,
    style: [
      { selector: "node", style: { label: "data(label)", "background-color": "data(color)", width: "data(size)", height: "data(size)", "font-size": 10, "text-wrap": "wrap",
        "text-max-width": 110, "text-valign": "bottom", "text-margin-y": 3, "border-width": 1, "border-color": "#475569", color: "#1e293b" } },
      { selector: "edge", style: { width: "data(w)", "line-color": "#94a3b8", opacity: 0.45, "curve-style": "haystack" } },
      { selector: "node.dim", style: { opacity: 0.18 } },
      { selector: "node[?focus]", style: { "border-width": 3, "border-color": "#dc2626" } },
      { selector: "node:selected", style: { "border-width": 3, "border-color": "#2563eb" } },
      { selector: "edge.hl", style: { "line-color": "#2563eb", opacity: 0.9 } },
    ],
    layout: { name: "cose", animate: false, nodeRepulsion: 9000, idealEdgeLength: 110, padding: 20, randomize: true },
  });
  SUBV.cy.on("tap", "node", ev => selectSubsystemGroup(ev.target.id()));
  SUBV.cy.on("mouseover", "node", ev => { ev.target.connectedEdges().addClass("hl"); const n = ev.target.data("n"); $("subvCy").title = `${n.label}: ${n.n_active} of ${n.n_reactions} reactions active`; });
  SUBV.cy.on("mouseout", "node", ev => ev.target.connectedEdges().removeClass("hl"));
  const legend = mode === "comp"
    ? compIndex.map((c, i) => `<span><i class="xmap-sq" style="background:${LANE_COLORS[i % LANE_COLORS.length]}"></i> ${escapeHtml(c || "—")}</span>`).join("")
    : `<span><i class="xmap-sq" style="background:#cbd5e1"></i> no flux</span><span><i class="xmap-sq" style="background:hsl(145,55%,80%)"></i> few active</span><span><i class="xmap-sq" style="background:hsl(145,55%,40%)"></i> mostly active</span>`;
  $("subvLegend").innerHTML = legend + `<span class="stoich">${g.note}</span>`;
}

function drawSubsystemTable() {
  const g = SUBV.graph;
  $("subvTable").innerHTML = `<h3>Groups</h3><div class="table-wrap"><table id="subvTbl"><thead><tr>
    <th data-key="label">${g.group_by === "subsystem" ? "Subsystem" : "Compartment"}</th><th data-key="n_reactions"># Reactions</th><th data-key="n_active"># Active</th>
    <th data-key="active_fraction">% active</th><th data-key="flux_sum">Σ |flux|</th><th>Main compartment</th></tr></thead>
    <tbody>${g.nodes.map(n => `<tr class="clickable" data-g="${escapeHtml(n.id)}"><td><strong>${escapeHtml(n.label)}</strong></td><td class="num">${n.n_reactions}</td><td class="num">${n.n_active}</td>
    <td class="num">${Math.round(100 * n.active_fraction)}%</td><td class="num">${fmt(n.flux_sum, 2)}</td><td>${escapeHtml(n.dominant_compartment || "—")}</td></tr>`).join("")}</tbody></table></div>`;
  $("subvTbl").querySelectorAll("tr[data-g]").forEach(tr => tr.addEventListener("click", () => selectSubsystemGroup(tr.dataset.g)));
}

async function selectSubsystemGroup(id) {
  SUBV.selected = id;
  if (SUBV.cy) { SUBV.cy.nodes().unselect(); const n = SUBV.cy.getElementById(id); if (n.length) n.select(); }
  const side = $("subvSide");
  side.innerHTML = `<div class="note">Loading ${escapeHtml(id)}…</div>`;
  try {
    const d = await subvPost("/api/subsystem-detail", { ...subvParams(), group: id });
    SUBV.detail = d;
    const nbrs = (SUBV.graph.edges || []).filter(e => e.source === id || e.target === id).sort((a, b) => b.shared - a.shared).slice(0, 8);
    side.innerHTML = `
      <h3>${escapeHtml(id)}</h3>
      <p class="stoich">${d.total} reaction(s)${d.truncated ? ` (showing the ${d.reactions.length} with the most flux)` : ""}; ${d.reactions.filter(r => Math.abs(r.flux) > 1e-9).length} active.</p>
      <div class="toolbar"><button type="button" id="subvDrawRxns">Draw its reaction network</button>
        <button type="button" class="secondary" id="subvCsv">CSV</button></div>
      ${nbrs.length ? `<div class="stoich">Linked to: ${nbrs.map(e => `<a data-g="${escapeHtml(e.source === id ? e.target : e.source)}" class="subv-link">${escapeHtml(e.source === id ? e.target : e.source)} (${e.shared})</a>`).join(", ")}</div>` : ""}
      <div class="table-wrap subv-rxns"><table><thead><tr><th>Reaction</th><th>Flux</th><th>Equation</th></tr></thead><tbody>${d.reactions.map(r =>
        `<tr><td>${entityLink("rxn", r.id)}</td><td class="num">${Math.abs(r.flux) > 1e-9 ? fmt(r.flux) : "—"}</td><td class="wrap ent-eq">${equationHtml(r.equation)}</td></tr>`).join("")}</tbody></table></div>`;
    side.querySelectorAll(".subv-link").forEach(a => a.addEventListener("click", () => selectSubsystemGroup(a.dataset.g)));
    $("subvDrawRxns").addEventListener("click", drawGroupReactions);
    $("subvCsv").addEventListener("click", () => diagCsv(`${id.replace(/\W+/g, "_")}_reactions.csv`,
      [{ key: "id", label: "Reaction" }, { key: "name", label: "Name" }, { key: "equation", label: "Equation" }, { key: "flux", label: "Flux" }, { key: "genes", label: "GPR" }], d.reactions));
  } catch (err) { side.innerHTML = `<div class="note error">${escapeHtml(err.message)}</div>`; }
}

// Reaction/metabolite graph of the selected group, in the main canvas, with a Back button.
function drawGroupReactions() {
  const d = SUBV.detail;
  if (!d || typeof cytoscape === "undefined") return;
  const els = [];
  d.metabolites.forEach(m => els.push({ data: { id: "m:" + m.id, label: m.id, kind: "met", tip: `${m.name} [${m.compartment}]` } }));
  d.reactions.forEach(r => {
    const active = Math.abs(r.flux) > 1e-9;
    els.push({ data: { id: "r:" + r.id, label: r.id, kind: "rxn", active, tip: `${r.name}\n${r.equation}\nflux ${fmt(r.flux)}` } });
    r.mets.forEach(([mid, c]) => {
      const sub = (c < 0) === (r.flux >= 0 || !active);
      els.push({ data: { id: `${r.id}|${mid}`, source: sub ? "m:" + mid : "r:" + r.id, target: sub ? "r:" + r.id : "m:" + mid, active } });
    });
  });
  if (SUBV.cy) { SUBV.cy.destroy(); SUBV.cy = null; }
  SUBV.cy = cytoscape({
    container: $("subvCy"), elements: els, wheelSensitivity: 0.25, maxZoom: 2.5,
    style: [
      { selector: 'node[kind="met"]', style: { shape: "ellipse", width: 12, height: 12, "background-color": "#f59e0b", label: "data(label)", "font-size": 8, color: "#475569" } },
      { selector: 'node[kind="rxn"]', style: { shape: "round-rectangle", width: 16, height: 10, "background-color": "#cbd5e1", label: "data(label)", "font-size": 8, color: "#1e293b" } },
      { selector: 'node[kind="rxn"][?active]', style: { "background-color": "#16a34a", color: "#14532d" } },
      { selector: "edge", style: { width: 1, "line-color": "#cbd5e1", "target-arrow-shape": "triangle", "target-arrow-color": "#cbd5e1", "curve-style": "bezier", "arrow-scale": 0.7 } },
      { selector: "edge[?active]", style: { "line-color": "#16a34a", "target-arrow-color": "#16a34a", width: 1.6 } },
    ],
    layout: { name: "cose", animate: false, nodeRepulsion: 6000, idealEdgeLength: 55, padding: 15 },
  });
  SUBV.cy.on("tap", 'node[kind="rxn"]', ev => { $("subvStatus").textContent = ev.target.data("tip").replace(/\n/g, " · "); });
  $("subvLegend").innerHTML = `<button type="button" class="secondary" id="subvBack">← Back to the map</button>
    <span><i class="xmap-sq" style="background:#16a34a"></i> active reaction</span><span><i class="xmap-sq" style="background:#cbd5e1"></i> inactive</span><span><i class="xmap-sq" style="background:#f59e0b"></i> metabolite</span>
    <span class="stoich">Click a reaction to read its equation and flux in the line above.</span>`;
  $("subvBack").addEventListener("click", () => SUBV.graph && paintSubsystemGraph());
}
