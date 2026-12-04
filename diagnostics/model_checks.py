"""Three extra diagnostics, none of which change the cached model (each works on a private copy):

  1. Energy-generating cycles: with all uptake blocked, can the model still make ATP, NADH, NADPH, ... out of
     nothing? A "yes" is a thermodynamically impossible loop (Fritzemeier et al. 2017, PLoS Comput Biol,
     doi:10.1371/journal.pcbi.1005494). Each test adds a dissipation reaction (for example ATP + H2O -> ADP + Pi + H+)
     and maximises its flux.
  2. Carbon and nitrogen source screen: which exchanges can serve as the only carbon (or the only nitrogen) source
     while everything else in the current medium stays as it is.
  3. Model checks that need no solver: duplicate reactions, reactions without a gene rule, genes with no
     reaction, metabolites in no reaction, empty reactions.
"""
import re
from collections import defaultdict

from annotation.naming import metabolite_base_id, parse_compartment_suffix
from core.shared import classify_reactions, safe_float, subsystem_value

EPS = 1e-6

# name, substrates (base id -> coefficient), products. All in the cytosol except where a compartment is given.
# Several id spellings per role: BiGG, ModelSEED and VMH-style ids are all tried.
_DISSIPATION = [
    ("ATP", {"atp": -1, "h2o": -1}, {"adp": 1, "pi": 1, "h": 1}),
    ("CTP", {"ctp": -1, "h2o": -1}, {"cdp": 1, "pi": 1, "h": 1}),
    ("GTP", {"gtp": -1, "h2o": -1}, {"gdp": 1, "pi": 1, "h": 1}),
    ("UTP", {"utp": -1, "h2o": -1}, {"udp": 1, "pi": 1, "h": 1}),
    ("ITP", {"itp": -1, "h2o": -1}, {"idp": 1, "pi": 1, "h": 1}),
    ("NADH", {"nadh": -1}, {"nad": 1, "h": 1}),
    ("NADPH", {"nadph": -1}, {"nadp": 1, "h": 1}),
    ("FADH2", {"fadh2": -1}, {"fad": 1, "h": 2}),
    ("FMNH2", {"fmnh2": -1}, {"fmn": 1, "h": 2}),
    ("Ubiquinol-8", {"q8h2": -1}, {"q8": 1, "h": 2}),
    ("Menaquinol-8", {"mql8": -1}, {"mqn8": 1, "h": 2}),
    ("2-Demethylmenaquinol-8", {"2dmmql8": -1}, {"2dmmq8": 1, "h": 2}),
    ("Acetyl-CoA", {"accoa": -1, "h2o": -1}, {"ac": 1, "coa": 1, "h": 1}),
    ("L-Glutamate", {"glu__L": -1, "h2o": -1, "nad": -1}, {"akg": 1, "nh4": 1, "nadh": 1, "h": 1}),
]
_ALIASES = {"h": ["h", "h+", "proton"], "pi": ["pi", "phosphate"], "h2o": ["h2o", "water"]}


def _cytosol_code(model):
    codes = {c.lower(): c for c in model.compartments}
    for guess in ("c", "c0", "cyt", "cytosol", "cytoplasm"):
        if guess in codes:
            return codes[guess]
    for code, name in model.compartments.items():
        if str(name).lower() in ("cytosol", "cytoplasm"):
            return code
    # Fall back on the compartment holding most metabolites.
    counts = defaultdict(int)
    for met in model.metabolites:
        counts[met.compartment] += 1
    return max(counts, key=counts.get) if counts else None


def _met_index(model, compartment):
    """base id (lower case) -> metabolite, for one compartment."""
    index = {}
    for met in model.metabolites:
        if met.compartment == compartment:
            index.setdefault(metabolite_base_id(met.id), met)
    return index


def _find(index, base):
    for name in _ALIASES.get(base, [base]):
        if name in index:
            return index[name]
    return None


def _block_influx(model):
    """Prohibit all influx into the model, as Fritzemeier et al. do ("all uptake reactions are constrained to zero"):
    exchange, demand and sink reactions can still let metabolites OUT, but nothing can come in. Also drop forced
    minimum fluxes (for example the ATP maintenance lower bound), which they set to zero as well."""
    for rxn in model.boundary:
        (met, coeff), = rxn.metabolites.items()
        if coeff < 0:     # flux > 0 removes the metabolite from the model: only the import direction is closed
            rxn.lower_bound = 0.0
            rxn.upper_bound = max(rxn.upper_bound, 0.0)
        else:             # defined the other way round: flux > 0 would bring it in
            rxn.upper_bound = 0.0
            rxn.lower_bound = min(rxn.lower_bound, 0.0)
    for rxn in model.reactions:
        if rxn.lower_bound > 0:
            rxn.lower_bound = 0.0


def compute_energy_cycles(model):
    """Test each energy / redox currency for a dissipation flux with all boundaries closed."""
    from cobra import Metabolite, Reaction

    cyt = _cytosol_code(model)
    if cyt is None:
        return {"error": "The model has no compartments, so the cytosol could not be identified."}
    index = _met_index(model, cyt)
    work = model.copy()
    _block_influx(work)
    work_index = _met_index(work, cyt)
    rows, skipped = [], []
    for name, subs, prods in _DISSIPATION:
        mets = {}
        ok = True
        for base, coeff in list(subs.items()) + list(prods.items()):
            met = _find(work_index, base)
            if met is None:
                ok = False
                break
            mets[met] = mets.get(met, 0) + coeff
        if not ok:
            skipped.append(name)
            continue
        with work:
            rxn = Reaction("DISSIPATION_TEST", lower_bound=0.0, upper_bound=1000.0)
            work.add_reactions([rxn])
            rxn.add_metabolites(mets)
            work.objective = rxn
            work.objective_direction = "max"
            solution = work.optimize()
            flux = solution.objective_value if solution.status == "optimal" else 0.0
            loop = []
            if flux and flux > EPS:
                try:
                    from cobra.flux_analysis import pfba
                    fluxes = pfba(work).fluxes
                except Exception:
                    fluxes = solution.fluxes
                loop = sorted(
                    ({"id": r.id, "name": r.name, "flux": safe_float(fluxes[r.id]), "equation": r.reaction}
                     for r in work.reactions if r.id != "DISSIPATION_TEST" and abs(fluxes[r.id]) > EPS),
                    key=lambda d: -abs(d["flux"] or 0))[:60]
        rows.append({
            "compound": name,
            "flux": safe_float(flux),
            "cycle": bool(flux and flux > EPS),
            "reactions": loop,
        })
    # Proton motive force: dissipated by letting H+ flow from the periplasm (or extracellular space) into the cytosol.
    h_c = _find(work_index, "h")
    outer = next((c for c in ("p", "e", "c_p", "p0", "e0") if c in {k.lower() for k in work.compartments}), None)
    h_out = None
    if outer is not None:
        out_code = {k.lower(): k for k in work.compartments}[outer]
        h_out = _find(_met_index(work, out_code), "h")
    if h_c is not None and h_out is not None:
        with work:
            rxn = Reaction("DISSIPATION_TEST", lower_bound=0.0, upper_bound=1000.0)
            work.add_reactions([rxn])
            rxn.add_metabolites({h_out: -1, h_c: 1})   # protons flow back down the gradient (dissipation)
            work.objective = rxn
            solution = work.optimize()
            flux = solution.objective_value if solution.status == "optimal" else 0.0
            loop = []
            if flux and flux > EPS:
                fluxes = solution.fluxes
                loop = sorted(({"id": r.id, "name": r.name, "flux": safe_float(fluxes[r.id]), "equation": r.reaction}
                               for r in work.reactions if r.id != "DISSIPATION_TEST" and abs(fluxes[r.id]) > EPS),
                              key=lambda d: -abs(d["flux"] or 0))[:60]
        rows.append({"compound": "Proton motive force (H+ in)", "flux": safe_float(flux), "cycle": bool(flux and flux > EPS), "reactions": loop})
    else:
        skipped.append("Proton gradient")
    n_bad = sum(r["cycle"] for r in rows)
    note = (
        f"{n_bad} of {len(rows)} energy or redox currencies can be produced although all uptake is blocked. "
        if rows else "No currency metabolite could be identified in this model. "
    ) + (
        "A positive flux means the model can make that compound from nothing, through a loop that violates "
        "thermodynamics (Fritzemeier et al. 2017); the reactions carrying flux in the smallest such solution are "
        "listed, and usually include a reversible reaction or transporter that is too permissive. "
        if n_bad else "No energy-generating cycle found. "
    )
    if skipped:
        note += "Not tested (metabolite not found in the cytosol): " + ", ".join(skipped) + "."
    return {"rows": rows, "note": note, "tested": len(rows), "found": n_bad, "skipped": skipped}


# ---------------------------------------------------------------------------
# Carbon and nitrogen source screen
# ---------------------------------------------------------------------------
_ELEMENT_RE = re.compile(r"([A-Z][a-z]?)(\d*)")


def _elements(formula):
    out = {}
    for el, n in _ELEMENT_RE.findall(formula or ""):
        out[el] = out.get(el, 0) + (int(n) if n else 1)
    return out


def _uptake_exchanges(model):
    """(exchange reaction, extracellular metabolite) for every exchange of one metabolite that can take it up."""
    out = []
    for rxn in model.exchanges:
        if len(rxn.metabolites) != 1:
            continue
        met = next(iter(rxn.metabolites))
        out.append((rxn, met))
    return out


def compute_source_screen(model, element, uptake=10.0):
    """For each exchange whose metabolite contains `element` ("C" or "N"): the growth when it is the only source of
    that element. The rest of the current medium is unchanged."""
    if element not in ("C", "N", "P", "S"):
        return {"error": "element must be C, N, P or S"}
    work = model.copy()
    exchanges = _uptake_exchanges(work)
    baseline = work.slim_optimize(error_value=0.0) or 0.0
    carriers = []
    for rxn, met in exchanges:
        if _elements(getattr(met, "formula", "")).get(element):
            carriers.append((rxn, met))
    if not carriers:
        return {"error": f"No exchange metabolite with a formula containing {element} was found, so the screen "
                         "cannot run (the metabolites need chemical formulas)."}
    original = {rxn.id: rxn.bounds for rxn, _ in carriers}
    # CO2 stays open in the carbon screen (it is not an organic carbon source and many models need it).
    keep_open = {rxn.id for rxn, met in carriers if element == "C" and _elements(met.formula) == {"C": 1, "O": 2}}
    rows = []
    with work:
        for rxn, _ in carriers:
            if rxn.id not in keep_open:
                rxn.lower_bound = 0.0
        closed_growth = work.slim_optimize(error_value=0.0) or 0.0
        for rxn, met in carriers:
            if rxn.id in keep_open:
                continue
            lb, ub = rxn.bounds
            rxn.lower_bound = -float(uptake)
            growth = work.slim_optimize(error_value=0.0) or 0.0
            rxn.lower_bound = lb
            atoms = _elements(met.formula).get(element, 0)
            rows.append({
                "exchange_id": rxn.id,
                "metabolite_id": met.id,
                "name": met.name or met.id,
                "formula": met.formula,
                f"{element.lower()}_atoms": atoms,
                "in_medium": bool(original[rxn.id][0] < 0),
                "growth": safe_float(growth),
                "growth_fraction": safe_float(growth / baseline) if baseline > EPS else None,
                "supports_growth": growth > EPS,
            })
    rows.sort(key=lambda r: (-(r["growth"] or 0), r["exchange_id"]))
    label = {"C": "carbon", "N": "nitrogen", "P": "phosphorus", "S": "sulfur"}[element]
    n_ok = sum(r["supports_growth"] for r in rows)
    note = (
        f"Every {label}-containing uptake was closed, then each was opened alone at {uptake:g} mmol/gDW/h with the rest "
        f"of the current medium unchanged. {n_ok} of {len(rows)} support growth as the only {label} source. "
        f"Growth with the unmodified medium: {baseline:.4g} per hour; with all {label} sources closed: {closed_growth:.4g}."
    )
    if closed_growth > EPS:
        note += (f" The model still grows with every {label} uptake closed, so it has an internal source of {label} "
                 "(or an unbounded demand) and the screen is not conclusive.")
    return {"rows": rows, "element": element, "baseline_growth": safe_float(baseline),
            "growth_all_closed": safe_float(closed_growth), "uptake": uptake, "note": note}


# ---------------------------------------------------------------------------
# Checks that need no solver
# ---------------------------------------------------------------------------
def _signature(rxn):
    items = tuple(sorted((m.id, c) for m, c in rxn.metabolites.items()))
    flipped = tuple(sorted((m.id, -c) for m, c in rxn.metabolites.items()))
    return items, flipped


def compute_model_checks(model):
    types = classify_reactions(model)
    boundary = {r.id for r in model.boundary}

    # Duplicate reactions: the same metabolites with the same coefficients, or the exact reverse.
    seen, groups = {}, defaultdict(list)
    for rxn in model.reactions:
        if not rxn.metabolites or rxn.id in boundary:
            continue
        items, flipped = _signature(rxn)
        key = min(items, flipped)
        groups[key].append(rxn)
    duplicates = []
    for rxns in groups.values():
        if len(rxns) < 2:
            continue
        for rxn in rxns:
            others = [r.id for r in rxns if r is not rxn]
            same_dir = [r.id for r in rxns if r is not rxn and _signature(r)[0] == _signature(rxn)[0]]
            duplicates.append({
                "id": rxn.id, "name": rxn.name, "equation": rxn.reaction,
                "duplicates": others,
                "relation": "identical" if len(same_dir) == len(others) else "identical or written in reverse",
                "gene_reaction_rule": rxn.gene_reaction_rule,
                "bounds": [safe_float(rxn.lower_bound), safe_float(rxn.upper_bound)],
            })

    no_gpr = []
    for rxn in model.reactions:
        if rxn.id in boundary or types.get(rxn.id) in ("exchange", "demand", "sink"):
            continue
        if "biomass" in rxn.id.lower() or "biomass" in (rxn.name or "").lower():
            continue
        if not (rxn.gene_reaction_rule or "").strip():
            no_gpr.append({"id": rxn.id, "name": rxn.name, "type": types.get(rxn.id, "internal"),
                           "subsystem": subsystem_value(rxn), "equation": rxn.reaction})

    empty = [{"id": r.id, "name": r.name} for r in model.reactions if not r.metabolites]
    orphan_mets = [{"id": m.id, "name": m.name, "compartment": m.compartment} for m in model.metabolites
                   if not m.reactions]
    unused_genes = [{"id": g.id, "name": g.name} for g in model.genes if not g.reactions]
    n_internal = sum(1 for r in model.reactions if types.get(r.id) in ("internal", "transport"))
    return {
        "duplicates": duplicates,
        "no_gpr": no_gpr,
        "empty_reactions": empty,
        "orphan_metabolites": orphan_mets,
        "unused_genes": unused_genes,
        "summary": {
            "duplicate_reactions": len(duplicates),
            "no_gpr": len(no_gpr),
            "no_gpr_pct": round(100 * len(no_gpr) / n_internal, 1) if n_internal else None,
            "empty_reactions": len(empty),
            "orphan_metabolites": len(orphan_mets),
            "unused_genes": len(unused_genes),
        },
        "note": ("Duplicate reactions have the same metabolites and coefficients as another reaction (or its exact "
                 "reverse). Reactions without a gene rule are listed as candidates for orphan reactions: spontaneous "
                 "and non-enzymatic reactions can legitimately have none. Boundary and biomass reactions are skipped."),
    }


def compute_source_matrix(model, uptake=10.0, max_c=25, max_n=15):
    """Growth for every pair (carbon source, nitrogen source) of the most promising candidates, with all other
    carbon and nitrogen uptake closed and the rest of the medium unchanged. A source that contains both elements
    (an amino acid, for example) is also tried alone, on the diagonal."""
    c_screen = compute_source_screen(model, "C", uptake)
    n_screen = compute_source_screen(model, "N", uptake)
    for scr in (c_screen, n_screen):
        if "error" in scr:
            return scr
    def pick(scr, k, atoms_key, cap):
        """The k most useful sources: those in the current medium first, then compounds that are small enough to be
        recognisable nutrients (at most `cap` atoms of the element: not nucleotides or oligosaccharides), fastest first;
        larger compounds only fill what is left."""
        ok = [r for r in scr["rows"] if r["supports_growth"] or r["in_medium"]]
        def plain(r):   # a recognisable nutrient: only C H N O S, a modest size, no phosphate or metal
            el = _elements(r.get("formula") or "")
            return bool(el) and set(el) <= {"C", "H", "N", "O", "S"} and el.get("C", 0) <= cap and el.get("N", 0) <= 4
        key = lambda r: (not plain(r), not r["in_medium"], -(r["growth"] or 0))
        return [r["exchange_id"] for r in sorted(ok, key=key)][:k]
    carbons, nitrogens = pick(c_screen, max_c, "c_atoms", 12), pick(n_screen, max_n, "n_atoms", 12)
    work = model.copy()
    info = {r.id: (r, next(iter(r.metabolites))) for r, _ in _uptake_exchanges(work)}
    close = [r for r, m in info.values()
             if (_elements(m.formula).get("C") and _elements(m.formula) != {"C": 1, "O": 2}) or _elements(m.formula).get("N")]
    grid = []
    with work:
        for r in close:
            r.lower_bound = 0.0
        for c in carbons:
            row = []
            for n in nitrogens:
                with work:
                    info[c][0].lower_bound = -float(uptake)
                    info[n][0].lower_bound = -float(uptake)
                    row.append(safe_float(work.slim_optimize(error_value=0.0) or 0.0))
            grid.append(row)
    name = lambda i: info[i][1].name or info[i][1].id
    best = max((v for row in grid for v in row if v is not None), default=0.0)
    return {
        "carbon": [{"id": c, "name": name(c)} for c in carbons],
        "nitrogen": [{"id": n, "name": name(n)} for n in nitrogens],
        "growth": grid, "max_growth": safe_float(best), "baseline_growth": c_screen["baseline_growth"], "uptake": uptake,
        "note": (f"Growth for {len(carbons)} carbon sources × {len(nitrogens)} nitrogen sources, each pair as the only "
                 f"carbon and nitrogen supply at {uptake:g} mmol/gDW/h (everything else in the medium unchanged). Dark cells "
                 "grow well, empty cells do not grow. Rows or columns that are empty point to a missing transporter or "
                 "pathway; a single bright cell shows a compound that works only with one partner."),
    }
