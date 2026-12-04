# Debugging toolkit

The debugging module supports the step after detection: understanding why the model behaves as it does. It traces the actual flux-carrying routes of the current solution. Its tabs are, in order, *Pathway tracer* (with its Route, Explore and Subsystem-view modes), *Exchange debugging*, *Compare models* and the in-depth benchmark.

## Exchange debugging {#exchange-debugging}

![Exchange debugging map](../assets/exchange_debugging.png)
*Exchange debugging: the route from an essential exchange to biomass and the reactions around it.*

The tab maps how the metabolite of one exchange reaches biomass. Essential exchanges are listed first; the remaining exchanges are available under *Show non-essential exchanges*, with a search box. The map has two parts.

* **Primary route.** The active-flux route from the exchanged metabolite to the biomass reaction in the current FBA solution (blue). The same route is also listed as text.
* **Neighbourhood.** With *Hops* set to 1, 2 or 3, every reaction that touches a metabolite on the route is added, then every reaction that touches the new metabolites, and so on. Reactions are drawn as boxes between the metabolites they consume and produce, with arrows in the direction of flux. Reactions that carry flux are green, those that carry none are grey, and reactions whose bounds are both zero are dashed red. A two-headed arrow marks a reversible reaction with no flux. Currency metabolites (the editable list) are left out and listed in the hover card of each reaction. Hover a node for its equation, bounds, subsystem and gene rule.

*Before knockout* and *After knockout* switch the flux shown. For an essential exchange growth is lost after the knockout, so no flux distribution is defined and every reaction is shown as inactive; for a non-essential exchange the flux of the re-optimised solution is shown. *Show inactive reactions* can be cleared to display only the routes in use, and the reactions in the map are listed in a table that can be downloaded as CSV.

For an essential exchange that should not be essential, the neighbourhood is the place to look for a missing or blocked step: reactions around the route that have no flux, are blocked by their bounds, or have no counterpart in the direction needed. The map is limited to 300 reactions (active reactions are kept first); lower the number of hops or hide more cofactors to see everything.

## Pathway tracer

![Pathway tracer route](../assets/tracer_route.png)
*Pathway tracer: all possible routes from glucose to pyruvate with one hop of neighbouring reactions.*

The tracer finds routes between a start and a target, each of which can be a **metabolite or a reaction** (pick from the list or type to search). A reaction start is resolved to the metabolites it produces, a reaction target to the metabolites it consumes. The result is drawn like the exchange map: route reactions in blue, the neighbourhood around them, and a table of every reaction shown.

| Option | Effect |
|---|---|
| Routes | *Active flux only* follows reactions carrying flux in the current solution. *All possible routes* follows every reaction whose bounds allow the direction, whether or not it carries flux, so alternatives and blocked links become visible. Shortest routes are listed first. |
| Hops | Adds every reaction within this many steps of the routes, active or not. |
| Max levels, max paths | Bound the route length and the number of distinct routes. |
| Hide cofactors | Excludes currency metabolites such as H⁺, water and ATP/ADP as route steps. The list is editable via *Currency list*. |
| Also show | Pick metabolites or reactions to always include in the map (reactions are outlined in purple). A cofactor added here is shown without being used as a route step. |
| Knock out | Pick reactions (or metabolites, which block every reaction they take part in). The map gains a before/after toggle; reactions that lose or gain flux are highlighted, and the growth impact is shown. If growth is lost, no flux is shown after the knockout. |

The map offers clustered, tree and **compartment lanes** layouts, a *Find a node* box, hover cards, and a reactions table with CSV download. The table leaves out the biomass reaction unless *Include biomass reaction* is ticked. The method is described in [Pathway tracing](../methods/tracing.md).

### Explore: draw your own graph

The *Explore* sub-tab of the tracer is for the case where you do not yet know the route. Start from any metabolite or reaction and grow the graph one step at a time: click a node and choose **Upstream** (reactions that can make a metabolite, or what makes a reaction's substrates), **Downstream** (reactions that can use it) or **Both**; a double-click expands both ways. Direction is judged from the reaction bounds, so a reversible reaction counts both ways. Cofactors stay hidden unless you add them yourself.

| Feature | What it shows |
|---|---|
| Node colours and shapes | Reactions are active, inactive or blocked (bounds, or FVA when it has been run); a lock marks an essential reaction; dead-end metabolites (when that analysis has run) get a dashed red outline. Arrows follow the flux, or the direction the bounds allow. |
| Test metabolites | For every metabolite drawn, a temporary demand reaction (can the network make it?) and a temporary supply (can it use it?) are tested under the current bounds, without changing the model. Green means yes, red means no. |
| Trace the break | Expands every unmakeable metabolite upstream (or every unusable one downstream), retests the new metabolites and repeats for the chosen number of rounds. It stops where metabolites can be made again, so the red metabolites left are the first ones on each branch that cannot be made. *Show only the problem area* hides everything else. |
| Details panel | Click a node for its equation, bounds, flux, FVA range and a one-line diagnosis, for example that nothing in the model produces a metabolite. |
| Output | Find a node, zoom, PNG, and a CSV of every node drawn with its diagnostics. |

The test asks whether the network *can* make or use a metabolite at all; it does not say which reactions to add. Each expansion adds at most 40 reactions (active ones first).

### Subsystem view

The third sub-tab of the tracer draws the **whole model as a map of subsystems** (or of compartments) rather than a single route, which answers "which parts of the network are in use on this diet?".

![Subsystem view](../assets/subsystem_view.png)
*Subsystem view with the subsystem filter: each node is a subsystem, coloured by how much of it carries flux.*

![Reaction network of one subsystem](../assets/subsystem_group.png)
*A clicked group: its reactions with fluxes in the side panel and its reaction network drawn.*

* **Nodes and links.** Each node is a subsystem; its size is the number of reactions and its colour shows how much of it carries flux under the current medium (share of reactions that are active, total absolute flux, or main compartment; groups with no flux at all are grey). Two subsystems are joined when they share a metabolite, with the line thickness showing how many; cofactors are hidden by default and the list is the same editable currency list used elsewhere. In compartment mode the nodes are compartments and the links are the transport reactions between them.
* **Subsystem filter.** The tab detects the model's subsystems automatically (from the subsystem field of each reaction, then from notes and annotation entries such as SUBSYSTEM or pathway, then from SBML groups) and offers them in a drop-down with the number of reactions in each. Choosing one shows that subsystem together with the subsystems it exchanges metabolites with, outlined in red so it can be found. If the model has **no subsystem annotation at all**, the filter is disabled, a notice says so ("This model has no subsystem annotation") and a button switches to the compartment grouping; if only some reactions are unassigned, a note gives their number and they are grouped under "(no subsystem)".
* **Other filters.** *Active flux only* keeps just the reactions that carry flux; a compartment drop-down keeps reactions that touch that compartment; *minimum shared metabolites* removes weak links; *Find a group* dims everything else.
* **Detail.** Clicking a node (or a row of the table of groups below the map) opens a side panel with the number of active reactions, the strongest neighbours, and a table of the reactions with their flux, which can be downloaded. *Draw its reaction network* replaces the map by the reactions and metabolites of that group, with active reactions in green and the direction of the arrows following the flux; a button returns to the map.

## Compare models

![Compare models](../assets/compare_models.png)
*Compare models: overall similarity, naming conventions, summary table and the lists of differences between iJO1366 and a modified copy.*


Two models are compared in layers; every list can be searched, filtered by the kind of difference, copied or exported as CSV, and the whole comparison can be downloaded as an Excel workbook or an HTML page. Model A is the loaded model and Model B is uploaded in the tab; neither model is changed.

* **At a glance.** Overall similarity, the share of genes, metabolites, reactions and biomass components that the two models have in common, the number of paired items that differ, and the growth of each model with its own bounds.
* **Naming conventions.** Metabolite and reaction namespaces and the compartment tag convention of both models, with whether they agree. When they differ, matching by identifier alone misses items, so the matching below falls back to MetaNetX identifiers, compartment-stripped identifiers and equations.
* **Summary.** For genes, metabolites, reactions and biomass components: how many are in each model, shared, shared but identical, shared but different, only in A, only in B and the fraction in common. A line under the table counts the paired items by *kind* of difference (bounds, reversibility, stoichiometry, direction, GPR, subsystem, objective, formula, charge, coefficient).
* **Lists.** For each component there are four lists: *in both models but different* (open by default), *only in model A*, *only in model B* and *in both models* (all paired items). Paired items show the values of both models side by side and a plain-language description of the differences, for example "bounds [-1000, 1000] vs [0, 500]; reversible in A, irreversible in B" or "stoichiometry atp_c: -1 vs -2" or "genes only in A: b0008". Reactions are paired by identifier, by MetaNetX identifier and finally by **equation once the metabolites are paired**, so a reaction that was renamed between the models is still found, and one written in the opposite direction is matched and noted as such. Each list has a search box and a *kind of difference* filter.
* **Subsystems.** Reactions per subsystem in each model with the size difference and the number of paired reactions, filterable by presence in each model. If a model has no subsystem annotation the table says so.
* **Compartments.** Metabolites and reactions per compartment, with the compartment names of both models.
* **Medium.** Every exchange that allows uptake in either model with its uptake rate, paired through its metabolite, and classified as identical, different rate, open only in A or open only in B (with a note when the exchange is closed or absent in the other model). Differences in growth between two models very often start here.

The matching rules and what counts as a difference are described in [Model comparison](../methods/model-comparison.md). The **in-depth benchmark** below the lists goes further: reactions and metabolites matched by formula, charge and stoichiometry with Jaccard scores, biomass, GAM/NGAM, uptake and secretion, main carbon and nitrogen source, essential exchanges and core-carbon flux ranges.
