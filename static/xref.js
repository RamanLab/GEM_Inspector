// ---------------------------------------------------------------------------
// Cross-reference chips: one small coloured chip per database, instead of a text list. A chip shows the
// database (KEGG, ChEBI, ...), with a count when the entity has several ids for it; clicking it opens a small
// card with the ids and a resolver link. Entries come from the model's own annotation as "db:id" strings.
// ---------------------------------------------------------------------------
const XREF_LABELS = {
  "bigg.metabolite": "BiGG", "bigg.reaction": "BiGG", "bigg.compartment": "BiGG", "kegg.compound": "KEGG", "kegg.reaction": "KEGG", "kegg.genes": "KEGG",
  "kegg.glycan": "KEGG", "kegg.drug": "KEGG", "kegg.orthology": "KEGG KO", "chebi": "ChEBI", "metanetx.chemical": "MetaNetX", "metanetx.reaction": "MetaNetX",
  "seed.compound": "SEED", "seed.reaction": "SEED", "biocyc": "BioCyc", "metacyc.compound": "MetaCyc", "metacyc.reaction": "MetaCyc", "pubchem.compound": "PubChem",
  "pubchem.substance": "PubChem", "hmdb": "HMDB", "inchi": "InChI", "inchi_key": "InChIKey", "ec-code": "EC", "sbo": "SBO", "uniprot": "UniProt",
  "ncbigene": "NCBI Gene", "ncbiprotein": "NCBI Protein", "refseq": "RefSeq", "reactome": "Reactome", "rhea": "Rhea", "brenda": "BRENDA", "lipidmaps": "LIPID MAPS",
  "unipathway.compound": "UniPathway", "unipathway.reaction": "UniPathway", "vmh.metabolite": "VMH", "vmh.reaction": "VMH", "cas": "CAS", "slm": "SwissLipids",
  "go": "GO", "ecocyc": "EcoCyc", "mnx": "MetaNetX", "bioregistry": "Bioregistry",
};
// Hue per database family so the same database always has the same colour; unknown ones get a stable hash.
const XREF_HUES = { "BiGG": 212, "KEGG": 142, "KEGG KO": 142, "ChEBI": 28, "MetaNetX": 272, "SEED": 176, "BioCyc": 350, "MetaCyc": 350, "EcoCyc": 350, "PubChem": 196, "HMDB": 318,
  "InChI": 250, "InChIKey": 250, "EC": 38, "SBO": 220, "UniProt": 100, "NCBI Gene": 160, "NCBI Protein": 160, "RefSeq": 160, "Reactome": 8, "Rhea": 60, "BRENDA": 30, "VMH": 300 };

function xrefLabel(db) { return XREF_LABELS[db] || db.replace(/\.(compound|reaction|metabolite|genes?)$/, ""); }
function xrefHue(label) {
  if (label in XREF_HUES) return XREF_HUES[label];
  let h = 0; for (const ch of label) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return h;
}
function xrefParse(items) {
  const groups = new Map();
  (items || []).forEach(s => {
    const i = String(s).indexOf(":");
    const db = i < 0 ? "other" : s.slice(0, i), id = i < 0 ? s : s.slice(i + 1);
    if (!groups.has(db)) groups.set(db, []);
    groups.get(db).push(id);
  });
  return [...groups.entries()].map(([db, ids]) => ({ db, ids, label: xrefLabel(db) }));
}
function xrefUrl(db, id) {
  const clean = db === "chebi" ? id.replace(/^CHEBI:/i, "") : id;
  return `https://identifiers.org/${encodeURIComponent(db)}:${encodeURIComponent(clean)}`;
}

// The chips of one entity. `max` chips are shown, the rest behind "+N".
function xrefChips(items, max = 6) {
  const groups = xrefParse(items);
  if (!groups.length) return `<span class="muted">—</span>`;
  const chip = g => {
    const h = xrefHue(g.label);
    return `<button type="button" class="xchip" style="--xh:${h}" data-xdb="${escapeHtml(g.db)}" data-xids="${escapeHtml(JSON.stringify(g.ids))}"
      title="${escapeHtml(g.db)}: ${escapeHtml(g.ids.slice(0, 6).join(", "))}${g.ids.length > 6 ? " …" : ""}">${escapeHtml(g.label)}${g.ids.length > 1 ? `<b>${g.ids.length}</b>` : ""}</button>`;
  };
  const shown = groups.slice(0, max).map(chip).join("");
  const rest = groups.slice(max);
  const more = rest.length ? `<button type="button" class="xchip xmore" data-xrest="${escapeHtml(JSON.stringify(rest))}" title="${escapeHtml(rest.map(g => g.label).join(", "))}">+${rest.length}</button>` : "";
  return `<div class="xchips">${shown}${more}</div>`;
}

// One shared popover for every chip.
(function () {
  let pop = null;
  const close = () => { if (pop) { pop.remove(); pop = null; } };
  document.addEventListener("click", ev => {
    const chip = ev.target.closest && ev.target.closest(".xchip");
    if (!chip) { if (!(ev.target.closest && ev.target.closest(".xpop"))) close(); return; }
    ev.stopPropagation();
    close();
    let html;
    if (chip.dataset.xrest) {
      html = JSON.parse(chip.dataset.xrest).map(g => `<div class="xpop-group"><span class="xchip" style="--xh:${xrefHue(g.label)}">${escapeHtml(g.label)}</span> ${g.ids.map(id => escapeHtml(id)).join(", ")}</div>`).join("");
    } else {
      const db = chip.dataset.xdb, ids = JSON.parse(chip.dataset.xids);
      html = `<div class="xpop-title">${escapeHtml(db)}</div>` + ids.map(id =>
        `<div class="xpop-id"><code>${escapeHtml(id)}</code> <a href="${xrefUrl(db, id)}" target="_blank" rel="noopener" title="Open in identifiers.org (best effort)">open ↗</a></div>`).join("");
    }
    pop = document.createElement("div");
    pop.className = "xpop"; pop.innerHTML = html;
    document.body.appendChild(pop);
    const r = chip.getBoundingClientRect();
    pop.style.top = `${window.scrollY + r.bottom + 4}px`;
    pop.style.left = `${Math.max(8, Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - pop.offsetWidth - 12))}px`;
  });
  document.addEventListener("keydown", ev => { if (ev.key === "Escape") close(); });
})();

// Databases present in a list of entities, with counts, for the filters.
function xrefDatabases(rows) {
  const counts = new Map();
  rows.forEach(r => xrefParse(r.annotation).forEach(g => counts.set(g.db, (counts.get(g.db) || 0) + 1)));
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}
