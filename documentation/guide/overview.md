# Overview module

The Overview module characterises a model before any diagnostic work begins. Its tabs are read-only views of the loaded model with an optional quality assessment.

## Summary

![Summary tab](../assets/summary.png)
*The Summary tab for iJO1366: model size, growth rate, medium and the status of the background analyses.*

The summary presents the number of genes, metabolites, reactions and compartments, the predicted wild-type growth rate in h⁻¹ (the optimum of the model's objective by flux balance analysis), the solver in use, and the medium that was applied at upload. The growth rate is the only quantity expressed per hour; the objective value of any other objective is shown without a unit.

### MEMOTE quality assessment

The *MEMOTE* tab of the Overview module runs [MEMOTE](https://memote.readthedocs.io) (Lieven et al., 2020) on the model and reports the total score, the section scores and a list of the areas that need attention, each linked to the tab of this tool that can investigate it. The full MEMOTE HTML report can be opened or downloaded. MEMOTE runs in a separate process, shows progress, can be cancelled, and is repeated once with an exact-arithmetic GLPK solver if the first attempt fails.

### Background analyses

The upload page offers optional analyses that run in the background once the model is loaded: dead-end metabolites, flux variability analysis (FVA, which gives the blocked reactions and the flux range of every reaction), the FROG report and MEMOTE. A panel below the summary shows their status with rough time estimates (scaled from the time of one linear program on the model) and lets you start the ones you skipped. FVA fills **FVA min / FVA max** columns and a *blocked* flag in the Reactions table, dead-end analysis fills a **Dead end** column in the Metabolites table, and both appear in the pathway tracer and exchange maps (hover cards, blocked reactions and dead-end metabolites outlined in red). Each analysis is computed once and reused by the Network Gaps, FROG and report features, so nothing is run twice. The work runs on a copy of the model, so it does not interfere with what you do meanwhile. MEMOTE runs in its own process and starts immediately when at least four cores are available, otherwise after the others.

## Navigation

The tool is organised as modules (Overview, Diagnostics, Debugging toolkit, Annotation and translation, References). Modules with several families of analyses show a **second row of group buttons** below the module row, and the tabs of the chosen group below that: *Diagnostics* is grouped into *Growth & medium*, *Network integrity* and *Reproducibility*; *Annotation and translation* into *Identifiers* and *Translation*. The group and tab last used in each module are remembered while you move between modules. The home page lists only the workflows that start there (analysing one model, analysing several, benchmarking), with the module descriptions kept in this documentation.

## Metabolites, reactions and genes

Searchable and sortable tables list every component. Metabolites carry compartment, formula and charge; reactions carry type (internal, transport, boundary), subsystem, flux in the current solution, genes and balance status; genes list the reactions they are associated with, those that would be lost on deletion and how many are active in the wild-type solution. Identifiers throughout the tool are hyperlinks: a click moves to the corresponding reaction, metabolite or gene, and a hover shows a summary card. Compartment codes are displayed with readable names (for example *c* as cytosol). The reaction table shows the gene-protein-reaction rule with each gene linked to its entry, so no separate GPR explorer is needed.

### Cross-references

![Metabolites table](../assets/metabolites.png)
*The Metabolites table with its filters (compartment, MetaNetX, formula, charge, cross-references, database, dead ends) and coloured cross-reference chips.*


Every table has a **Cross-references** column with the identifiers the model itself stores in the `annotation` field of each metabolite, reaction and gene (KEGG, ChEBI, BiGG, MetaNetX, SEED, BioCyc, PubChem, HMDB, InChI, EC number, SBO term and so on). Each database is drawn as a small coloured chip; the colour is fixed per database so that, for example, KEGG is the same green throughout. A number on a chip means the entity has several identifiers for that database. A click on a chip opens a card with the identifiers and a link to the resolver at identifiers.org; the first few databases are shown and the rest are folded behind a "+N" chip. The column is capped in width so that it never pushes the other columns off the screen.

### Filters

The metabolite table can be filtered by compartment, MetaNetX status, dead-end class (once the dead-end analysis has run), **formula** (with or without), **charge** (with or without), **cross-references** (with or without) and by **database** (only metabolites that carry an identifier from the chosen database; the list of databases is built from the model and shows how many entities carry each). The reaction table has the same cross-reference and database filters in addition to type, subsystem, MetaNetX status, GPR, compartment, balance and FVA or consistency status. Filters combine, the search box applies on top of them, and every table can be sorted and downloaded as filtered.

## Objective

The objective tab lists the objective reaction or reactions and decomposes the biomass reaction into its precursors with their stoichiometric coefficients, identifying what the model regards as the essential building blocks of growth.

## Related

[Diagnostics and comparative analyses](diagnostics.md) · [Reports and exports](reports.md)
