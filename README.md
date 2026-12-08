# GEM Inspector

[![Project page](https://img.shields.io/badge/Project_page-ramanlab.github.io-ee2128)](https://ramanlab.github.io/software/gem-inspector/) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**GEM Inspector** is a browser-based toolkit for inspecting, diagnosing and debugging genome-scale metabolic models (GEMs). It is built on [COBRApy](https://github.com/opencobra/cobrapy) and runs locally. It is designed around *inspection rather than repair*: it locates problems, classifies them, shows the evidence and leaves the correction to the curator.

[**Read the Docs:**](https://gem-inspector.readthedocs.io/en/latest/)  installation and solver set-up, user guide, methods, and comparison with existing tools.

> GEM Inspector is under active development. Feedback, bug reports and suggestions are welcome: [open an issue](https://github.com/RamanLab/GEM_Inspector/issues) or write to ic43006@imail.iitm.ac.in.

## What it does

| Module | Contents |
|---|---|
| [**Overview**](https://gem-inspector.readthedocs.io/en/latest/guide/overview/) | Model statistics, linked metabolite, reaction and gene tables, objective, uptake and secretion, applied medium, and a [MEMOTE](https://memote.readthedocs.io) quality report turned into a to-do list that points to the tab that can fix each issue. [More...](https://gem-inspector.readthedocs.io/en/latest/guide/overview/) |
| [**Diagnostics**](https://gem-inspector.readthedocs.io/en/latest/guide/diagnostics/) | Biomass precursors, minimal medium, exchange essentiality, network gaps (dead ends and SPECTRA blocked reactions), reaction balance with an audit, thermodynamically infeasible cycles (ThermOptCC), demand/sink audits, and a FROG-style reproducibility report. [More...](https://gem-inspector.readthedocs.io/en/latest/guide/diagnostics/) |
| [**Debugging**](https://gem-inspector.readthedocs.io/en/latest/guide/debugging/) | Exchange debugging, an active-flux pathway tracer with an explore mode (compartment view, before/after knockout comparison), and pairwise model comparison with an in-depth benchmark. [More...](https://gem-inspector.readthedocs.io/en/latest/guide/debugging/) |
| [**Annotation and translation**](https://gem-inspector.readthedocs.io/en/latest/guide/annotation/) | Identifier namespace detection, annotation coverage, ID-mapping download, translation through MetaNetX and SEED to VMH translation. [More...](https://gem-inspector.readthedocs.io/en/latest/guide/annotation/) |
| [**Reports**](https://gem-inspector.readthedocs.io/en/latest/guide/reports/) | Self-contained HTML reports from any selection of analyses, CSV exports, and a side-by-side comparison of two to five models as HTML and Excel; a separate benchmark page compares two to six models in depth. [More...](https://gem-inspector.readthedocs.io/en/latest/guide/reports/) |

Supported model formats: SBML (also compressed), JSON, YAML and MATLAB. See the [user guide](https://gem-inspector.readthedocs.io/en/latest/) for details of each analysis.

## Quick start

Requires Python 3.10 or later.

```bash
# macOS / Linux
chmod +x run.sh && ./run.sh

# Windows
run.bat
```

The launcher creates a virtual environment, installs [`requirements.txt`](requirements.txt) (which pulls the development COBRApy that provides the SPECTRA consistency check; it needs git, and the launcher falls back to [`requirements-base.txt`](requirements-base.txt) with a slower FVA-based blocked-reaction search if that fails) and starts the application at <http://127.0.0.1:5000>.

The launcher reinstalls the requirements only when `requirements.txt` has changed, picks Python 3.10 or newer, and passes any arguments on (for example `./run.sh --solver glpk`). The Werkzeug debugger and auto-reloader are off by default; set `GEM_DEBUG=1` to turn them on while developing. Requests on the same model run in parallel: each one leases a private working copy of the model from a small per-model pool (up to `GEM_REPLICAS`, default 4, copies; each copy costs roughly one extra model's worth of memory), and different models never wait for each other. Python-heavy analyses share the interpreter lock, so the gain is largest for solver-bound work; set `GEM_REPLICAS=1` to run requests on a model one at a time.

### Solvers and cores

GLPK is installed by default. Gurobi or CPLEX (licence required) and HiGHS are detected at start-up:

```bash
python app.py --solver gurobi --threads 8 --processes 4
```

The same settings are available as the environment variables `GEM_SOLVER`, `GEM_THREADS` and `GEM_PROCESSES`. See [Solvers and computing resources](https://gem-inspector.readthedocs.io/en/latest/getting-started/solvers/) for the options and for CPU and memory guidance.

### Docker

```bash
docker build -t gem-inspector .
docker run -p 8080:8080 gem-inspector
```

The image runs gunicorn with a single worker (loaded models are cached in memory) and sets `GEM_HOSTED=1`, which disables saving reports to a server path. The application has no authentication; put it behind an authenticating proxy before exposing it. See [Running and deploying](https://gem-inspector.readthedocs.io/en/latest/getting-started/running/).


## Citation

GEM Inspector does not have a paper yet. If you use it, please cite this repository (GitHub's **Cite this repository** button, top right).

## Learn more

- **Project page:** [ramanlab.github.io/software/gem-inspector](https://ramanlab.github.io/software/gem-inspector/): an overview, how others have used it, and related publications
- **Documentation:** https://gem-inspector.readthedocs.io/en/latest/
- **Lab:** [Computational Systems Biology Lab, IIT Madras](https://ramanlab.github.io/)

## Licence and acknowledgements

Released under the [MIT licence](LICENSE). GEM Inspector builds on COBRApy, MEMOTE, SciPy (HiGHS) and Cytoscape.js, and was developed with the assistance of Claude (Anthropic).

Developed by Sabdhayini K B, Computational Systems Biology Lab, Indian Institute of Technology Madras.
