# Model comparison

This page describes how the Compare models tab pairs items from two models and decides what differs. The comparison never changes either model.

## Matching in passes

![Compare models](../assets/compare_models.png)
*The Compare models tab, which implements the rules on this page.*



Items are paired in passes, most exact first, and each item is used at most once. An item is paired at the first pass where both models give the same key.

| Items | Passes |
|---|---|
| Genes | identical identifier; same gene name (case-insensitive, non-empty) |
| Metabolites | identical identifier; same MetaNetX identifier and compartment; same identifier once the compartment tag is removed and case is ignored (so `glc_D_c` and `glc__D[c]` match when the compartment agrees) |
| Reactions | identical identifier; same MetaNetX identifier; same **equation** once the metabolites are paired |
| Biomass components | the metabolite passes above, within the biomass reaction of each model |

Compartment codes are compared without their numeric index (`c0` is `c`). MetaNetX identifiers come from the same namespace detection that the Annotation tab uses.

**Equation matching.** After the metabolites have been paired, each reaction is written as a set of (paired metabolite, coefficient) entries. A reaction whose metabolites are not all paired cannot be matched this way. Two reactions have the same equation when their sets are equal or when one is the negative of the other, so a reaction written in the opposite direction is still found (and reported as "written in the opposite direction"). This makes it possible to recognise `PGI` in one model and `GLUCOSE6PISO` in another as the same reaction even though the identifiers and the namespaces differ.

## What counts as a difference

Differences are only computed for paired items. Each is recorded with a kind, used by the filter, and a sentence.

| Item | Kind | Rule |
|---|---|---|
| Reaction | bounds | lower or upper bound differs by more than 10⁻⁹ (relative and absolute) |
| Reaction | reversibility | one model allows both directions (lower bound below zero and upper above), the other does not |
| Reaction | stoichiometry | the paired metabolite coefficients differ; the sentence lists up to six of them. When metabolites cannot all be paired, only the number of metabolites is compared |
| Reaction | direction | the equation matches only when one side is reversed |
| Reaction | GPR | the sets of genes differ (genes only in A or only in B are named), or the genes are the same but the AND/OR logic differs |
| Reaction | subsystem | subsystem names differ (a missing subsystem counts) |
| Reaction | objective | the objective coefficient differs, including one model not having the reaction in its objective |
| Metabolite | formula | formulas differ, or only one model has a formula |
| Metabolite | charge | charges differ, or only one model has a charge |
| Gene | reaction count | the number of reactions the gene is used in differs |
| Biomass component | coefficient | the coefficient in the biomass reaction differs |

A pair with no difference is *identical*. The fraction **in common** of a component is shared / (shared + only in A + only in B), and the **overall similarity** is the mean of this fraction over genes, metabolites and reactions.

## Subsystem, compartment and medium tables

*Subsystems* are matched by name (case-insensitive); for each the number of reactions in each model, the difference and the number of paired reactions are shown. A model without any subsystem annotation is reported as such, because counts would then be meaningless. *Compartments* are matched by code without the numeric index. The *medium* table considers the exchange reactions of a single extracellular metabolite; its uptake rate is the largest flux that brings the metabolite in (the negative of the lower bound for a conventional exchange). Exchanges are paired through their metabolite, using the metabolite pairing above, and are *identical* when the rates agree, *different rate* when both models allow uptake at different rates, and *only in A* or *only in B* otherwise; the note says whether the exchange is closed or absent in the other model.

## Growth

Each model is optimised with its own bounds and objective. The objective value, solver status and objective reaction are shown; the relative change from A to B is given when both are feasible. A large change that is not explained by the lists above often comes from the medium table.

## Exports

The Excel workbook has a summary sheet (naming conventions, counts, similarity, growth, biomass reactions), one filterable sheet per component with a *Group* column (in both, in both but different, only in A, only in B) and the paired values side by side, and one sheet each for subsystems, compartments and medium. The HTML report contains the same content as collapsible sections.
