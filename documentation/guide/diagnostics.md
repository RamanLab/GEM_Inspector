# Diagnostics and comparative analyses

This module contains the analyses that locate structural and environmental causes of model behaviour. All are computed on request, and none alters the loaded model. The tabs are arranged by the question being asked:

| Group | Tabs | Question |
|---|---|---|
| Growth & medium | Biomass precursors, Minimal medium, Exchange essentiality, Growth conditions (nutrient sources) | What does the model need, and what can it grow on? |
| Network integrity | Network gaps, Reaction balance, Thermodynamics & loops, Energy cycles, Demand & sink audit, Model checks | Is the network itself consistent? |
| Reproducibility | FROG report | Can the result be reproduced by others? |

## Minimal medium

Finds the smallest set of nutrients that allows a chosen fraction of the maximal growth rate, between a sliver of the optimum and 100 %. The default objective minimises the total uptake flux; an alternative minimises the *number* of components, which is a MILP. Each nutrient is listed with its required uptake, and the table can be exported as CSV. This analysis is independent of the medium selected at upload, which it never changes.

## Exchange essentiality

For every exchange reaction, the tool blocks the exchange and records the resulting growth. An exchange is flagged as essential when growth falls below 5 % of the wild-type value. This is the fastest way to see which nutrients a model cannot do without, and its output is the entry point for [exchange debugging](debugging.md#exchange-debugging).

## Network gaps and audits

The tab runs in two steps, each displayed as soon as it finishes.

1. **Dead-end metabolites** are identified with the GapFind formulation and classified as *root no-production*, *downstream no-production*, *root no-consumption* or *upstream no-consumption*.
2. **Blocked reactions** are identified by flux variability analysis and grouped as *dead-end-linked* (the reaction involves a dead-end metabolite) or *not dead-end-linked*.

Class chips above each table filter the rows; each table can be exported as CSV, and each blocked reaction lists the dead-end metabolites it is linked to as clickable identifiers. Warning thresholds for the fraction of blocked reactions and dead-end metabolites can be set and are reused in the model report. The algorithms are described in [Network gaps](../methods/network-gaps.md).

The tab also contains the **demand and sink audit**. Demand and sink reactions are single-metabolite boundary reactions that curators add by hand and that, unlike exchanges, do not appear in the exchange essentiality scan. The audit knocks out each in turn and records whether it carries flux and whether its removal reduces growth below 5 % of wild type. A demand or sink that is inactive and not essential is a candidate for removal; one that supports growth deserves a second look because it may be compensating for an upstream gap.

### Why is it blocked?

![Why is a reaction blocked](../assets/gaps_why.png)
*The Why? panel for a blocked transporter: each metabolite around the reaction, whether anything makes or uses it, and the neighbouring reactions that could help.*


Each row of the blocked-reaction table has a **Why?** button that opens a panel for that reaction, directly below the table. The panel looks at the metabolites around the reaction and states the reason the reaction cannot carry flux: a substrate that nothing else can supply, a product that nothing can remove, or both. A reaction can only run in a direction when every substrate can be supplied by some other, unblocked reaction and every product can be taken away by one; the metabolites that fail this test are listed, with their dead-end class and the reactions that touch them, each linked. Blocked **exchange and transport reactions that are not linked to a dead-end metabolite** are treated differently: they are usually blocked only because the compound is not in the current medium (or its exchange does not allow secretion), which is expected and not a defect. The panel then says "Probably not a problem", names the closed exchange, folds the metabolite table away and suggests adding the compound to the medium to check. The full explanation (missing supply or outlet, GapFind class, neighbouring reactions) is kept for reactions linked to dead ends and for internal reactions. When no metabolite fails, the block comes from a longer chain, a loop or a flux bound, and the panel says so and offers a button that opens the Pathway tracer with the reaction preloaded to follow the chain. No additional solver run is needed; the panel reuses the blocked-reaction and dead-end results. The method is described in [Growth conditions, cycles and checks](../methods/growth-and-cycles.md#why-is-a-reaction-blocked).

## Reaction balance and audit

![Reaction balance tab](../assets/balance.png)
*The Reaction balance tab: counts per class, filters, and the suggested-fixes audit.*

Every reaction is classified as *balanced*, *unbalanced* or *unknown* (a metabolite lacks a usable formula), or *not applicable* for boundary and biomass reactions. For unbalanced reactions the audit explains the cause: it maps each metabolite to MetaNetX and to BiGG, VMH, ModelSEED, KEGG and MetaCyc identifiers, flags identifiers that do not map or that belong to another namespace, and compares each formula and charge with the reference and with the same compound in other compartments. Suggested corrections, such as adopting the consistent formula or adding a common species, are verified by recomputing the balance before they are shown. Results can be copied or exported as CSV or Excel. The suggestions are offered for review; nothing is applied to the model.

## Biomass precursors

Each biomass precursor is tested in isolation: a temporary demand drains the metabolite while the biomass reaction is switched off, and the maximal demand flux is found. Each precursor is tested twice, under the applied medium and with all exchanges open. A precursor that is producible only when exchanges are open indicates a missing nutrient; one that is not producible even then indicates a gap inside the network.

## Growth conditions: nutrient sources {#growth-conditions}

![Growth conditions, single source](../assets/growth_single.png)
*Single-source screen for carbon: every compound that supports growth, with formula, growth and growth as a percentage of the current medium.*

A cell needs a source of carbon, nitrogen, phosphorus and sulfur at the same time, so this tab always supplies all four and varies one or two of them, leaving every other nutrient as in the current medium. It has three modes, in the manner of a Biolog phenotype-array plate.

* **Single source (C, N, P, S).** Every uptake that contains the chosen element is closed, then each candidate is opened alone at the chosen uptake rate (default 10 mmol/gDW/h) and the growth is recorded. The result lists each compound with its formula, its atom count of the element, whether it is in the current medium, the growth and the growth as a percentage of the current-medium growth. Compounds that do not support growth are as informative as those that do: compare them with what is known for the organism. A growth that is missing points to a missing transporter or pathway, a growth that should not exist to an over-permissive reaction. Carbon dioxide is not offered as a carbon source (its uptake stays open in the carbon screen). The growth with every source of the element closed is shown too; if the model still grows then, it has an internal source and the screen is not conclusive.
* **Carbon × nitrogen matrix.** Every carbon source is paired with every nitrogen source, with all other carbon and nitrogen uptake closed, and the growth of each pair is shown as a heat map (rows are carbon sources, columns nitrogen sources, darker is faster). Because both elements are required, an empty row or column is a source the model cannot use at all, and a single bright cell is a compound that works only with one partner. Compounds that contain both elements, such as amino acids, are also tried alone. To keep the run time bounded the matrix uses the up to 25 best carbon and 15 best nitrogen sources found by the single-source screens (medium components first); on a genome-scale model it takes about half a minute. The matrix can be downloaded as CSV. Rows and columns are limited to compounds that are recognisable nutrients (only C, H, N, O and S, at most 12 carbons); larger compounds such as nucleotides and sugar nucleotides are used only to fill any places that remain.

![Carbon by nitrogen matrix](../assets/growth_matrix.png)
*Carbon × nitrogen matrix: growth for each pair of sources, darker is faster.*

* **Compare with experiment.** Paste the compounds that were observed to support growth (by name, exchange identifier or metabolite identifier, one per line) and the single-source screen for the selected element is compared with the list: compounds that grow in both, compounds that grow only in the laboratory (candidates for a missing transporter, a missing pathway or a wrong bound), compounds that grow only in the model (meaningful only if the plate tested them; otherwise suspect an over-permissive reaction), and entries that could not be matched to an exchange. Names that end in a formula (such as *Sucrose C12H22O11*) are matched without it.

![Comparison with experiment](../assets/growth_experiment.png)
*Comparison with a pasted list of compounds observed to grow in the laboratory.*


## Thermodynamics and loops {#thermodynamics}

Reactions that take part in a thermodynamically infeasible cycle, a loop that carries flux with all boundary reactions closed, are found with a linear program on any solver. When Gurobi or CPLEX is available, ThermOptCC additionally classifies reactions that are blocked by thermodynamics and gives the feasible direction of the others. Cycling reactions are flagged *TIC* in the reaction table.

## Energy-generating cycles {#energy-cycles}

![Energy-generating cycles](../assets/energy_cycles.png)
*Energy-generating cycle test: for each energy or redox carrier the maximal flux that appears with every uptake closed.*


A model that balances mass and charge should not be able to make ATP, NADH or any other energy or redox carrier from nothing. When it can, a thermodynamically impossible loop is feeding it, and growth and ATP yield are inflated. The test follows Fritzemeier et al. (2017), who found such cycles in 68 % of 350 published models. All uptake is blocked on every boundary reaction (exchanges and also demand and sink reactions, because those can inject metabolites as well); outflow stays open so that products can still leave, and any lower bound that forces flux, such as the ATP-maintenance requirement, is relaxed to zero. One dissipation reaction at a time is then added for ATP, CTP, GTP, UTP, ITP, NADH, NADPH, FAD(H₂), FMN(H₂), ubiquinol-8, menaquinol-8, 2-demethylmenaquinol-8, acetyl-CoA, L-glutamate and the proton gradient, and its flux is maximised. A positive value means the model produces that compound out of nothing; the reactions that carry flux are listed so that the reversible reaction or transporter that is too permissive can be found. Compounds that the model does not contain are skipped and said to be skipped. See [Growth conditions, cycles and checks](../methods/growth-and-cycles.md#energy-generating-cycles) for the method and its relation to the published protocol.

## Model checks {#model-checks}

![Model checks](../assets/model_checks.png)
*Structural model checks, each in a collapsible section with a count and CSV download.*


Structural checks that need no solver: **duplicate reactions** (the same metabolites with the same coefficients, or the exact reverse), **reactions without a gene rule** (candidate orphan reactions; spontaneous and non-enzymatic reactions may legitimately have none), **genes that catalyse nothing**, **metabolites that take part in no reaction** and **reactions with no metabolites**. Each category is a collapsible section with a count, a table and a CSV download.

## FROG report

The FROG report (Raman et al., 2024) records the four quantities of the community standard for reproducibility of constraint-based models: **F**lux variability, single **R**eaction deletions, the **O**bjective value, and single **G**ene deletions. The flux variability cut-off is configurable. Results can be inspected in the interface and exported as CSV or as a standalone HTML report. The reaction-deletion and flux-variability computations are shared with the other analyses (see [Architecture](../implementation/architecture.md#shared-computations)).
