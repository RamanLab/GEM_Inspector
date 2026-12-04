// ---------------------------------------------------------------------------
// Page flow: home -> (single model upload | multiple model upload) -> results.
// Only one view is visible at a time. The analysis code itself lives elsewhere;
// app.js calls showView("results") once a model has been analysed.
// ---------------------------------------------------------------------------
const MODULE_OVERVIEW = [
  {
    title: "Overview",
    blurb: "Characterise the model's composition and structure before any detailed analysis.",
    features: [
      ["Summary", "Model dimensions, compartments, predicted growth rate, ATP maintenance (GAM/NGAM), the applied medium and quality-threshold warnings.", "available"],
      ["Metabolites, reactions & genes", "Searchable, sortable tables of all model components, cross-linked by reaction, metabolite and gene, with FVA, blocked and dead-end columns filled in as background analyses finish, and CSV export.", "available"],
      ["Objective", "The objective function and the biomass reaction(s) it comprises, with each biomass component's role.", "available"],
      ["GPR & genes", "Gene–protein–reaction rules in the Reactions table, and a Genes tab with each gene's reactions, the reactions lost if it is deleted, and its cross-references.", "available"],
      ["Uptake & secretion", "Main carbon and nitrogen source and every uptake and secretion with its bounds and flux.", "available"],
      ["MEMOTE report", "The community quality test suite, run on request exactly as in a terminal. The results are turned into a to-do list grouped by the tab that can fix each issue, plus the full MEMOTE report.", "available"],
      ["Generate report", "Choose among 14 sections (quality findings, tables, uptake and secretion, balance, network gaps, minimal medium, tracer, FROG and more) and export one self-contained HTML file, optionally with an Excel workbook. Analyses already run in the tabs are reused.", "available"],
      ["Background analyses", "Blocked reactions (SPECTRA), FVA, dead ends, FROG and MEMOTE can run while you explore; each is computed once and shared by every tab and report.", "available"],
    ],
  },
  {
    title: "Diagnostics & Comparative Analyses",
    blurb: "Find what stops a model growing or makes it unrealistic: growth and medium first, then network integrity, then reproducibility.",
    features: [
      ["Biomass precursors", "Producibility of each biomass precursor under the applied medium.", "available"],
      ["Minimal medium", "The minimal set of nutrients required to sustain a specified fraction of maximal growth.", "available"],
      ["Exchange essentiality", "Exchange reactions whose removal abolishes growth.", "available"],
      ["Growth conditions", "Which carbon, nitrogen, phosphorus and sulfur sources support growth: single sources, a carbon × nitrogen matrix, and a comparison with an experiment.", "available"],
      ["Network gaps", "Dead-end metabolites (GapFind definition, root and inherited classes) and blocked reactions (SPECTRA consistency check), each blocked reaction linked to the dead ends behind it, with a \"Why?\" explanation of what cannot be supplied or removed.", "available"],
      ["Energy-generating cycles", "Can the model make ATP, NADH and other carriers from nothing with every exchange closed? Lists the loop reactions when it can.", "available"],
      ["Reaction balance & audit", "Elemental and charge imbalances per reaction, with verified correction suggestions and export.", "available"],
      ["Thermodynamic consistency", "Cycling (TIC) reactions found with a linear-programming check on any solver; thermodynamically blocked reactions and feasible directions with ThermOptCC (needs Gurobi or CPLEX).", "available"],
      ["Demand & sink audit", "Tests every demand and sink reaction: is it used, is it essential, is it propping up growth?", "available"],
      ["Model checks", "Duplicate reactions, reactions without a gene rule, genes with no reaction, and metabolites in no reaction.", "available"],
      ["FROG report", "Standardised reproducibility analysis: FBA, FVA, and single gene and reaction deletions, exported as CSV or HTML.", "available"],
      ["Double knockouts", "Synthetic-lethality screens over pairs of genes or reactions.", "planned"],
    ],
  },
  {
    title: "Debugging Toolkit",
    blurb: "Diagnose models that fail to grow or yield implausible predictions.",
    features: [
      ["Pathway tracer", "Trace routes between any metabolites or reactions (active flux or all possible), with a compartment view and before/after knockout comparison.", "available"],
      ["Explore mode", "Draw your own network graph step by step with undo, test which metabolites can be made, and trace a break upstream.", "available"],
      ["Subsystem view", "The whole model as a map of subsystems or compartments coloured by flux on the current diet, with an automatic subsystem filter, active-flux-only and compartment filters, and a per-group reaction network.", "available"],
      ["Exchange debugging", "Map how an exchange's metabolite reaches biomass: the active-flux route plus all reactions within 1–3 hops, before and after knockout.", "available"],
      ["Compare models", "Two models side by side: pairing by id, MetaNetX id and equation, the exact differences in bounds, stoichiometry, GPR, subsystem, formula and charge, plus medium, subsystem and growth comparison and an in-depth benchmark.", "available"],
      ["Gap-filling suggestions", "Candidate reactions from a reference database to resolve network gaps.", "planned"],
    ],
  },
  {
    title: "Annotation & Translation",
    blurb: "Harmonise identifiers and annotations across biochemical databases.",
    features: [
      ["ID namespaces & annotation", "Detection of identifier namespaces, annotation coverage per database (from the model's own cross-references), lists of entities with none, and a download of all ID mappings.", "available"],
      ["SEED → VMH translation", "Conversion of ModelSEED identifiers to VMH, with a mapping report and the translated model.", "available"],
      ["Translate via MetaNetX", "Cross-namespace conversion (BiGG, VMH, ModelSEED, KEGG, MetaCyc, ChEBI) via MetaNetX.", "available"],
      ["Annotation enrichment", "Supplementation of missing database cross-references for metabolites and reactions.", "planned"],
    ],
  },
];

const SLUG = { available: "Available", planned: "Coming soon" };

function renderModuleGrid() {
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  $("moduleGrid").innerHTML = MODULE_OVERVIEW.map((m, i) => `
    <article class="module-card m${i + 1}">
      <h3>${esc(m.title)}</h3>
      <p class="module-blurb">${esc(m.blurb)}</p>
      <ul>${m.features.map(([name, what, state]) => `
        <li class="feat ${state}">
          <span class="feat-head"><strong>${esc(name)}</strong><span class="status-chip ${state}">${SLUG[state]}</span></span>
          <span class="feat-what">${esc(what)}</span>
        </li>`).join("")}
      </ul>
    </article>`).join("");
}

const VIEWS = { home: "viewHome", single: "viewSingle", multi: "viewMulti", bench: "viewBench", results: "app" };

function showView(name) {
  Object.entries(VIEWS).forEach(([key, id]) => $(id).classList.toggle("hidden", key !== name));
  // While results are showing, the progress line of a still-running analysis
  // moves into the slim bar at the top of the results page.
  const inResults = name === "results";
  const holder = inResults ? $("resultsStatus") : $("viewSingle").querySelector(".upload-single");
  if (inResults) {
    $("resultsFile").textContent = ($("modelFile").files[0] || {}).name || "";
    holder.append($("status"), $("mainProgress"));
  } else if ($("status").parentNode !== holder) {
    holder.append($("status"), $("mainProgress"));
  }
  window.scrollTo(0, 0);
}

function resetSingleUpload() {
  $("modelFile").value = "";
  $("filename").textContent = "";
  $("analyzeBtn").disabled = true;
  $("status").textContent = "";
  $("dietMode").value = "none";
  $("dietMode").dispatchEvent(new Event("change"));
}

(function () {
  renderModuleGrid();
  $("chooseSingle").addEventListener("click", () => showView("single"));
  $("chooseMulti").addEventListener("click", () => showView("multi"));
  $("chooseBench").addEventListener("click", () => showView("bench"));
  document.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => showView(b.dataset.go)));
  $("homeLink").addEventListener("click", (ev) => { ev.preventDefault(); showView("home"); });
  $("newModelBtn").addEventListener("click", () => { showView("single"); resetSingleUpload(); });

  const download = (name, csv) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  $("dietExampleBtn").addEventListener("click", () => download("example_diet.csv",
    "exchange,flux\nEX_glc__D_e,10\nEX_o2_e,20\nEX_nh4_e,1000\nEX_pi_e,1000\nEX_h2o_e,1000\nEX_h_e,1000\n"));
  $("dietExampleBtn3").addEventListener("click", () => download("example_diet_with_bounds.csv",
    "exchange,lower_bound,upper_bound\nEX_glc__D_e,-10,-10\nEX_o2_e,-20,1000\nEX_nh4_e,-1000,1000\nEX_pi_e,-1000,1000\nEX_h2o_e,-1000,1000\nEX_h_e,-1000,1000\n"));
  $("dietMode").addEventListener("change", () => { if ($("dietMode").value === "custom") $("dietHelp").open = true; });
})();
