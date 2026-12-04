# GEM Inspector

GEM Inspector is a browser-based toolkit for the quality assessment, diagnosis, debugging and annotation of genome-scale metabolic models (GEMs). It is built on COBRApy and runs locally: a model is loaded into the memory of the machine running the application and is not sent to any external service.

Curating a GEM rarely fails at a single point. Dead-end metabolites, blocked reactions, unbalanced stoichiometry, inconsistent identifiers and unexpected nutrient requirements interact, and a flagged reaction is usually a symptom rather than a cause. The tool is therefore designed around *inspection*: it locates and classifies problems, shows the evidence, and leaves the decision on correction to the curator.

![Landing page of GEM Inspector](assets/home.png)

The screenshots in this documentation were taken from the running application on the *E. coli* model iJO1366 (Orth et al., 2011).

## At a glance

Every entry below links to the section that describes it in detail.

### Get started

| | |
|---|---|
| [Installation](getting-started/installation.md) | Python environment, dependencies and a first launch on Windows, macOS and Linux. |
| [Solvers and computing resources](getting-started/solvers.md) | Choosing GLPK, Gurobi, CPLEX or HiGHS; setting threads and worker processes; what to expect from CPU and memory. |
| [Running and deploying](getting-started/running.md) | Command-line options, a first analysis, Docker and gunicorn deployment. |

### What the tool does

| Module | Capabilities |
|---|---|
| [Overview](guide/overview.md) | Model statistics, metabolite, reaction and gene tables with coloured cross-reference chips and filters, objective, optional MEMOTE quality score, applied medium. |
| [Diagnostics and comparative analyses](guide/diagnostics.md) | Grouped by question. Growth and medium: biomass precursors, minimal medium, exchange essentiality, [growth conditions](methods/growth-and-cycles.md#nutrient-source-screens) (C, N, P, S sources, carbon × nitrogen matrix, comparison with experiment). Network integrity: [network gaps](methods/network-gaps.md) with a *Why is it blocked?* explanation, reaction balance and audit, thermodynamic loops, [energy-generating cycles](methods/growth-and-cycles.md#energy-generating-cycles), demand and sink audit, model checks. Reproducibility: FROG report. |
| [Debugging toolkit](guide/debugging.md) | [Pathway tracer](methods/tracing.md) (routes, explore, and a subsystem and compartment map with a subsystem filter), exchange debugging, [two-model comparison](methods/model-comparison.md) with paired differences, medium and growth. |
| [Annotation and translation](guide/annotation.md) | ID-mapping download, annotation coverage per database, unmapped-identifier report, namespace detection, MetaNetX-based translation, SEED to VMH conversion. |
| [Reports and exports](guide/reports.md) | Self-contained HTML reports, Excel workbooks, CSV exports, multi-model comparison. |

### How it works and where it stands

| | |
|---|---|
| [Methods](methods/network-gaps.md) | The algorithms behind the dead-end classification, blocked-reaction grouping, pathway tracing and the remaining analyses. |
| [Architecture](implementation/architecture.md) | Application structure, caching, process isolation and the front end. |
| [Comparison with existing tools](positioning.md) | Relation to MEMOTE, MACAW, FROG, COBRA Toolbox, RAVEN and ModelExplorer, and the scope of the tool. |
| [Benchmarks](benchmarks.md) | Agreement with COBRApy and runtime on genome-scale models. |
| [FAQ and troubleshooting](faq.md) | Common installation and runtime problems. |

## Scope

GEM Inspector identifies and classifies problems; it does not repair them. Where a correction can be proposed and verified, as for formula and charge imbalance, it is offered as a suggestion. It supports SBML, JSON, YAML and MATLAB models and uses the standard COBRApy data model, so any model that loads in COBRApy can be inspected.

## Status and licence

The software is under active development and is released under the MIT licence. Feedback is welcome; see the [FAQ](faq.md) for how to report an issue.
