# Genome-scale Model Inspector — Feature Summary

This tool lets you upload a metabolic model of a cell (a file listing all the genes, chemical reactions, and molecules the cell can use) and explore it in a web browser, without writing any code. It runs entirely on your own computer — nothing is uploaded anywhere else.

## Getting started

You upload a model file (the common formats are supported: SBML/XML, JSON, YAML, MATLAB, or a compressed SBML file). Before the analysis runs, you can also choose what "food" the model is allowed to use — its original settings, unlimited food, a computed minimal diet, or your own custom list of nutrients uploaded as a spreadsheet-style file. Once you click Analyze, the tool loads the model and shows you a set of tabs, each covering a different question you might have about it.

## Overview tab

A quick snapshot: how many genes, molecules, and reactions the model contains, how many compartments it's divided into (like the inside vs. outside of the cell), how fast the model predicts the cell can grow, and a note on which diet was used and whether any of your custom diet entries couldn't be matched.

## Metabolites tab

A searchable, sortable list of every molecule in the model — its name, ID, which compartment it's in, its chemical formula, and its charge. You can filter down to one compartment or search by name.

## Reactions tab

A searchable, sortable list of every reaction in the model — its name, what category it falls into (an internal reaction, a transport step between compartments, or a boundary reaction), which pathway/subsystem it belongs to, how fast it's predicted to run, and which genes are behind it. You can filter by category or pathway, or search by name.

## Objective tab

Shows what the model is actually trying to maximize — normally, growth — broken down into the individual ingredients (molecules) that growth depends on, with how much of each is needed. This is useful for understanding what the model considers "essential building blocks" for the cell to grow.

## Minimal Medium tab

Answers the question: "what is the smallest set of nutrients this cell needs to grow?" You choose how much growth you want to guarantee (anywhere from a sliver of the model's maximum growth rate up to its full potential), and the tool works out the shortest shopping list of nutrients that achieves it — each one listed with how much of it is needed. The result can be exported to a spreadsheet (CSV) file.

## Exchange Essentiality tab

For every nutrient the model can take in or release, this tab tests what happens if that nutrient is cut off entirely. It reports whether the cell can still grow, how much growth is lost, and flags the nutrient as "essential" if removing it drops growth to almost nothing. This is the fastest way to see which foods a cell truly cannot live without.

## Exchange Debugging tab

Once you know which nutrients are essential, this tab lets you dig into *why*. For any essential nutrient you pick, it traces the actual chemical path that nutrient takes, step by step, all the way through to growth — both with the nutrient available and with it removed, so you can see exactly which route disappears (or reroutes) when it's taken away.

## Pathway Tracer tab

A more general, flexible version of the tracing above: pick any starting point (a molecule, or a reaction) and any destination molecule, and the tool finds the chemical paths connecting them, regardless of whether nutrients or growth are involved. You can view the result as a simple step-by-step description, or as an interactive diagram you can zoom, filter, and search. You can also compare "before and after" by removing a reaction or molecule from the network and seeing what changes.

## Network Gaps & Audits tab

Three checks aimed at spotting problems or leftover clutter in the model itself, rather than testing specific nutrients:

- **Blocked reactions** — reactions that are simply incapable of ever being used, given the model's current settings. Each one is given a class saying why (caused by a dead end, the medium, a reaction direction, a cofactor, and so on), with a note on what to check. An optional slower test confirms the class with flux calculations.
- **Dead-end molecules** — molecules that can only ever be produced, or only ever be consumed, but never both. Each is classed as a root gap or as inherited from one, and findings are grouped by root gap, so you can see which few gaps explain most of the blocked reactions. A shared, editable list of common cofactors (ATP, NADH, water…) keeps them from being treated as the cause of a gap.
- **Demand & sink audit** — a review of a special category of "helper" reactions that modelers sometimes add by hand (distinct from normal nutrient exchanges). This flags ones that appear to be doing nothing, and ones that are quietly propping up the model's growth prediction and may deserve a second look.

All three results can be exported to CSV.

## Other conveniences

- **Diet / media options** — before running the analysis, you can simulate the model on its own default nutrient settings, on unlimited nutrients, on a computed minimal diet, or on your own custom nutrient list (uploaded as a simple two-column file).
- **Readable compartment names** — internal compartment codes (like "c" or "e0") are automatically shown with friendly names (like "Cytosol" or "Extracellular space") wherever they appear.
- **Search, filter, and sort** — every table in the tool can be searched, filtered, and sorted by clicking a column header.
- **CSV export** — the Minimal Medium and Network Gaps & Audits tables can each be exported as a spreadsheet file for use elsewhere.
- **Nothing is changed permanently** — every "what if" test (removing a nutrient, blocking a reaction, trying a different diet) is temporary and only affects that one calculation; the model you uploaded is never permanently altered.

## Added: Overview batch
- Module navigation (4 modules + References) with sub-tabs; Overview is the default page.
- On-request MEMOTE run: background process, progress bar, cancel, auto-retry with `glpk_exact`, score and section scores, "needs attention" list linking to the relevant tab, full MEMOTE HTML report (open/download).
- References tab: MEMOTE, COBRApy, Thiele & Palsson 2010, FROG/COMBINE, MetaNetX, libSBML, Cytoscape.js, GLPK.
- ID namespace / annotation cards moved to Annotation & Translation > ID namespaces & annotation.

## Compare Models tab

Upload a second model and compare it with the loaded one.

- **At a glance:** overall similarity, the share of genes, metabolites, reactions and biomass components the two models have in common, how many paired items differ, and the growth of each model.
- **Naming conventions** of both models (metabolite and reaction namespaces, compartment tags), with whether they agree.
- **Four lists per component:** in both but *different*, only in the first model, only in the second, and all paired items. Reactions are paired by id, by MetaNetX id and by equation (so a renamed reaction is still found; one written backwards is noted as such).
- **Exact differences for paired items:** flux bounds, reversibility, stoichiometry, direction, gene rule (which genes are only in one model), subsystem, objective coefficient, metabolite formula and charge, biomass coefficients, and the number of reactions a gene is used in. Each list has a search box and a filter by kind of difference.
- **Subsystems, compartments and medium:** size per subsystem and compartment, and which exchanges allow uptake in each model at what rate (identical, different rate, only in one model).
- Each list can be copied or downloaded as CSV; the full comparison is an Excel workbook or an HTML page.

## SEED to VMH translation tab

Translates a ModelSEED-namespace model to VMH ids using the translation tables in the data folder. Every metabolite and reaction is reported as mapped, as an error (ambiguous in the table, or the new id would clash with another), or as having no available mapping; each list can be copied or downloaded. The translated model (SBML and JSON) can be downloaded together with the report as one zip.

## Reports, translation and audit

- Compare Models: Excel and HTML reports with paired values side by side, the kind of each difference, and subsystem, compartment and medium sheets.
- Translate via MetaNetX: any namespace to MetaNetX, BiGG, VMH, ModelSEED, KEGG or MetaCyc.
- Balance Audit: mapping and formula checks, verified fix suggestions, copy / CSV / Excel.
- Model report (Overview) and Analyze multiple models (landing page): statistics, findings, Excel and HTML.


## Navigation (current layout)

- **Diagnostics** is grouped by the question you are asking: *Growth & medium* (Biomass Precursors, Minimal Medium, Exchange essentiality), *Network integrity* (Network Gaps, Reaction Balance, Thermodynamics & loops, Demand & sink audit) and *Reproducibility* (FROG Report).
- **Annotation & Translation** is grouped into *Identifiers* (ID namespaces & annotation) and *Translation* (MetaNetX, SEED to VMH).

## Added since the first version

- **Network Gaps** finds blocked reactions with COBRApy's SPECTRA consistency check (`spectra_cc`) and dead ends with GapFind; blocked reactions are linked to the dead ends behind them. Without SPECTRA in the installed COBRApy, a slower FVA-based search is used.
- **Thermodynamics & loops** detects cycling (thermodynamically infeasible cycle) reactions with a linear program on any solver, and runs ThermOptCC (thermodynamically blocked reactions and feasible directions) when Gurobi or CPLEX is available.
- **Demand & sink audit** is its own tab.
- **Uptake & secretion** lists every uptake and secretion with bounds and flux, and the main carbon and nitrogen source.
- **MEMOTE** runs on request exactly as in a terminal (no time limit). The result is shown as a to-do list grouped by the tab that can fix each issue, with the full MEMOTE report available.
- **Benchmark / compare models** (home page, up to six models, plus a stand-alone script for more) and the in-depth benchmark inside Debugging > Compare Models: reactions and metabolites matched by formula, charge and stoichiometry, biomass, maintenance, uptake and secretion, essential exchanges and core-carbon flux ranges.
- **Pathway Tracer** has an Explore mode with undo for drawing your own graph.
- **Background analyses** (blocked reactions, FVA, dead ends, FROG, MEMOTE) can run while you explore; each is computed once and reused by every tab and report.
- **Generate report** has 14 sections and an optional Excel workbook.

## Latest additions

**Tables and navigation**

- **Cross-reference chips.** Every metabolite, reaction and gene table has a Cross-references column with the identifiers stored in the model's own annotation (KEGG, ChEBI, BiGG, MetaNetX, SEED, BioCyc, PubChem, HMDB, InChI, EC, SBO …), one small coloured chip per database. A number on a chip means several identifiers; clicking it opens the identifiers with a resolver link. The column has a capped width.
- **More filters.** Metabolites can be filtered by formula (with/without), charge (with/without), cross-references (with/without) and by database; reactions by cross-references and database.
- **Two-level navigation.** Modules have a row of group buttons above the tabs (Diagnostics: *Growth & medium*, *Network integrity*, *Reproducibility*; Annotation: *Identifiers*, *Translation*). The Pathway Tracer is the first tab of the Debugging module.

**Diagnostics**

- **Growth conditions (nutrient sources).** Tests which compounds can be the sole source of carbon, nitrogen, phosphorus or sulfur while everything else in the medium stays as it is; a **carbon × nitrogen matrix** (a heat map of growth for every pair, because both are needed); and a **comparison with an experiment**: paste the compounds that grew in the lab (for example a Biolog plate) and see where model and experiment agree or disagree.
- **Energy-generating cycles.** With all uptake blocked (exchanges, demand and sink reactions alike; outflow stays open), can the model still make ATP, NADH, NADPH, FAD(H₂), quinols, acetyl-CoA, glutamate or a proton gradient out of nothing? Method after Fritzemeier et al. (2017); the reactions of any cycle found are listed.
- **Model checks.** Duplicate reactions, reactions without a gene rule, genes that catalyse nothing, metabolites in no reaction, empty reactions (no solver needed).
- **Why is it blocked?** A button on every blocked reaction opens an explanation: which substrate cannot be supplied or which product cannot be removed (with its dead-end class), or that the block comes from a longer chain, a loop or a bound, with a link to the Pathway Tracer.

**Debugging**

- **Subsystem view** (third mode of the Pathway Tracer). The model drawn as a map of subsystems or compartments, coloured by how much of each carries flux on the current diet. The subsystems are detected automatically and offered as a filter; if the model has no subsystem annotation, it says so and offers the compartment view. Filters for active flux only, compartment, shared metabolites and cofactors; a side panel lists the reactions of a group and can draw their network.
- **Better model comparison** (see the Compare Models tab above).

**Annotation**

- The tab now starts with **Download all ID mappings**, followed by **annotation coverage per database** (how many metabolites, reactions and genes carry a cross-reference to each database, and which carry none).
- Identifiers that **did not map to MetaNetX** are a red collapsed error bar with a short explanation of why it matters and the full list of unmatched identifiers. The namespace and compartment convention cards are in a second collapsed section.
