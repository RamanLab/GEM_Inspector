// ---------------------------------------------------------------------------
// Page flow: home -> (single model upload | multiple model upload) -> results.
// Only one view is visible at a time. The analysis code itself lives elsewhere;
// app.js calls showView("results") once a model has been analysed.
// ---------------------------------------------------------------------------
const MODULE_OVERVIEW = [
  {
    title: "Overview",
    blurb: "Characterise the model's composition and structure prior to detailed analysis.",
    features: [
      ["Summary", "Model dimensions, compartments, predicted growth rate and the applied medium.", "available"],
      ["Metabolites, reactions & genes", "Searchable, sortable tables of all model components, cross-linked by reaction, metabolite and gene, with CSV export.", "available"],
      ["Objective", "The objective function and the biomass reaction(s) it comprises.", "available"],
      ["MEMOTE report", "The community quality test suite, run on request in the background: total and section scores, issues linked to the tab that can investigate them, and the full MEMOTE report.", "available"],
      ["Generate report", "Choose among 13 sections (quality findings, tables, balance, network gaps, minimal medium, tracer, FROG and more) and export one self-contained HTML file. Analyses already run in the tabs are reused.", "available"],
      ["GPR explorer", "Gene–protein–reaction associations and the reactions each gene controls.", "planned"],
    ],
  },
  {
    title: "Diagnostics & Comparative Analyses",
    blurb: "Identify the structural and environmental determinants of model behaviour.",
    features: [
      ["Minimal medium", "The minimal set of nutrients required to sustain a specified fraction of maximal growth.", "available"],
      ["Exchange essentiality", "Exchange reactions whose removal abolishes growth.", "available"],
      ["Network gaps & audits", "Dead-end metabolites (GapFind definition, root and inherited classes), blocked reactions linked to the dead ends behind them, and demand/sink reaction tests.", "available"],
      ["Reaction balance & audit", "Elemental and charge imbalances per reaction, with suggested corrections and export.", "available"],
      ["Biomass precursors", "Producibility of each biomass precursor under the applied medium.", "available"],
      ["FROG report", "Standardised reproducibility analysis: FBA, FVA, and single gene and reaction deletions, exported as CSV or HTML.", "available"],
      ["Double knockouts", "Synthetic-lethality screens over pairs of genes or reactions.", "planned"],
    ],
  },
  {
    title: "Debugging Toolkit",
    blurb: "Diagnose models that fail to grow or yield implausible predictions.",
    features: [
      ["Exchange debugging", "Map how an exchange's metabolite reaches biomass: the active-flux route plus all reactions within 1–3 hops, active or not, before and after knockout.", "available"],
      ["Pathway tracer", "Trace routes between any metabolites or reactions (active flux or all possible), with a hop neighbourhood, pickers for extra nodes, a compartment view and before/after knockout comparison; plus an Explore mode to draw your own graph, test which metabolites can be made, and trace a break upstream.", "available"],
      ["Compare models", "Pairwise matching of reactions, metabolites and genes, including bounds and stoichiometric coefficients.", "available"],
      ["Gap-filling suggestions", "Candidate reactions from a reference database to resolve network gaps.", "planned"],
    ],
  },
  {
    title: "Annotation & Translation",
    blurb: "Harmonise identifiers and annotations across biochemical databases.",
    features: [
      ["ID namespaces & annotation", "Detection of identifier namespaces and assessment of annotation coverage.", "available"],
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

<<<<<<< HEAD
const VIEWS = { home: "viewHome", single: "viewSingle", multi: "viewMulti", bench: "viewBench", results: "app" };
=======
const VIEWS = { home: "viewHome", single: "viewSingle", multi: "viewMulti", results: "app" };
>>>>>>> 01bb7d8238d31639843adca37afbf394a2a8d144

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
<<<<<<< HEAD
  $("chooseBench").addEventListener("click", () => showView("bench"));
=======
>>>>>>> 01bb7d8238d31639843adca37afbf394a2a8d144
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
