"""Pathway Tracer > Subsystem view: the model drawn as a map of groups (subsystems, or compartments) instead of a
single route. Nodes are groups; two subsystems are joined when they share a non-cofactor metabolite. Each node
carries how many of its reactions carry flux under the current diet, so the user can see which parts of the
network are in use and filter down to one area. Nothing here changes the model.
"""
from collections import defaultdict
from itertools import combinations

from annotation.naming import compartment_display_name, is_trivial_metabolite
from core.shared import classify_reactions, safe_float, subsystem_value

FLUX_EPS = 1e-9
MAX_GROUPS_PER_METABOLITE = 12   # a metabolite in more groups than this behaves like a cofactor: skip it
UNASSIGNED = "(no subsystem)"


def _flux(wt, rxn):
    try:
        return float(wt.fluxes[rxn.id])
    except Exception:
        return 0.0


def _comps(rxn):
    return sorted({m.compartment for m in rxn.metabolites if m.compartment})


def _passes(rxn, flux, active_only, compartment):
    if active_only and abs(flux) <= FLUX_EPS:
        return False
    if compartment and compartment not in _comps(rxn):
        return False
    return True


def subsystem_options(model):
    """Every subsystem of the model with its reaction count, plus whether the model has any subsystem annotation at
    all (many models do not: every reaction then falls under "(no subsystem)")."""
    counts = defaultdict(int)
    for rxn in model.reactions:
        counts[subsystem_value(rxn) or UNASSIGNED] += 1
    annotated = sum(n for k, n in counts.items() if k != UNASSIGNED)
    return {
        "has_subsystems": annotated > 0, "annotated_reactions": annotated, "total_reactions": len(model.reactions),
        "unassigned": counts.get(UNASSIGNED, 0),
        "options": sorted(({"name": k, "n": n} for k, n in counts.items() if k != UNASSIGNED), key=lambda o: o["name"].lower()),
    }


def build_group_graph(model, wt, group_by="subsystem", active_only=False, compartment=None, hide_trivial=True,
                      trivial_ids=frozenset(), min_shared=1, focus=None):
    comp_names = {cid: compartment_display_name(cid, name) for cid, name in model.compartments.items()}
    members = defaultdict(list)           # group -> [(reaction, flux)]
    group_of = {}                         # reaction id -> groups it belongs to
    for rxn in model.reactions:
        flux = _flux(wt, rxn)
        if not _passes(rxn, flux, active_only, compartment):
            continue
        groups = ([subsystem_value(rxn) or UNASSIGNED] if group_by == "subsystem"
                  else [comp_names.get(c, c) for c in _comps(rxn)] or ["(no compartment)"])
        group_of[rxn.id] = groups
        for g in groups:
            members[g].append((rxn, flux))

    nodes = []
    for g, items in members.items():
        active = [f for _, f in items if abs(f) > FLUX_EPS]
        comp_count = defaultdict(int)
        for r, _ in items:
            for c in _comps(r):
                comp_count[comp_names.get(c, c)] += 1
        nodes.append({
            "id": g, "label": g, "n_reactions": len(items), "n_active": len(active),
            "active_fraction": safe_float(len(active) / len(items)) if items else 0.0,
            "flux_sum": safe_float(sum(abs(f) for f in active)),
            "compartments": sorted(comp_count, key=lambda c: -comp_count[c]),
            "dominant_compartment": max(comp_count, key=comp_count.get) if comp_count else "",
        })

    edges = {}
    if group_by == "subsystem":
        for met in model.metabolites:
            if hide_trivial and is_trivial_metabolite(met, trivial_ids):
                continue
            groups = set()
            for rxn in met.reactions:
                groups.update(group_of.get(rxn.id, ()))
            if len(groups) < 2 or len(groups) > MAX_GROUPS_PER_METABOLITE:
                continue
            for a, b in combinations(sorted(groups), 2):
                e = edges.setdefault((a, b), {"source": a, "target": b, "shared": 0, "examples": []})
                e["shared"] += 1
                if len(e["examples"]) < 6:
                    e["examples"].append(met.id)
    else:
        for rxn in model.reactions:
            gs = group_of.get(rxn.id, [])
            if len(gs) < 2:
                continue
            flux = _flux(wt, rxn)
            for a, b in combinations(sorted(gs), 2):
                e = edges.setdefault((a, b), {"source": a, "target": b, "shared": 0, "examples": [], "flux_sum": 0.0})
                e["shared"] += 1
                e["flux_sum"] = e.get("flux_sum", 0.0) + abs(flux)
                if len(e["examples"]) < 6:
                    e["examples"].append(rxn.id)
    edge_list = [e for e in edges.values() if e["shared"] >= min_shared]
    if focus and any(n["id"] == focus for n in nodes):
        keep = {focus} | {e["target"] if e["source"] == focus else e["source"] for e in edge_list if focus in (e["source"], e["target"])}
        nodes = [dict(n, focus=(n["id"] == focus)) for n in nodes if n["id"] in keep]
        edge_list = [e for e in edge_list if e["source"] in keep and e["target"] in keep]
    in_edges = {e["source"] for e in edge_list} | {e["target"] for e in edge_list}
    return {
        "group_by": group_by, "focus": focus if focus and any(n["id"] == focus for n in nodes) else None,
        "subsystem_info": subsystem_options(model), "nodes": sorted(nodes, key=lambda n: -n["n_reactions"]), "edges": edge_list,
        "isolated": sorted(n["id"] for n in nodes if n["id"] not in in_edges),
        "totals": {"reactions": len(model.reactions), "shown": len(group_of),
                   "active": sum(1 for r in model.reactions if abs(_flux(wt, r)) > FLUX_EPS)},
        "compartments": [{"id": c, "name": comp_names.get(c, c)} for c in model.compartments],
        "note": ("Each node is a " + ("subsystem" if group_by == "subsystem" else "compartment") +
                 "; node size is its number of reactions and its colour shows how much of it carries flux under the current diet. " +
                 ("Two subsystems are joined when they share a metabolite (cofactors hidden unless you untick the option); "
                  "the thickness is the number of shared metabolites." if group_by == "subsystem" else
                  "Two compartments are joined by the transport reactions between them; the thickness is their number.")),
    }


def group_detail(model, wt, group_by, group, active_only, compartment, hide_trivial, trivial_ids, limit=400):
    """The reactions of one group with their flux, and a reaction-metabolite graph of them for drawing."""
    comp_names = {cid: compartment_display_name(cid, name) for cid, name in model.compartments.items()}
    types = classify_reactions(model)
    rows = []
    for rxn in model.reactions:
        flux = _flux(wt, rxn)
        if not _passes(rxn, flux, active_only, compartment):
            continue
        if group_by == "subsystem":
            if (subsystem_value(rxn) or UNASSIGNED) != group:
                continue
        elif group not in [comp_names.get(c, c) for c in _comps(rxn)]:
            continue
        rows.append((rxn, flux))
    rows.sort(key=lambda t: (-abs(t[1]), t[0].id))
    shown = rows[:limit]
    reactions, mets = [], {}
    for rxn, flux in shown:
        mlist = []
        for met, coeff in rxn.metabolites.items():
            if hide_trivial and is_trivial_metabolite(met, trivial_ids):
                continue
            mlist.append([met.id, safe_float(coeff)])
            mets.setdefault(met.id, {"id": met.id, "name": met.name or met.id, "compartment": comp_names.get(met.compartment, met.compartment)})
        reactions.append({
            "id": rxn.id, "name": rxn.name, "equation": rxn.reaction, "flux": safe_float(flux),
            "lower_bound": safe_float(rxn.lower_bound), "upper_bound": safe_float(rxn.upper_bound),
            "type": types.get(rxn.id, "internal"), "genes": rxn.gene_reaction_rule,
            "compartments": [comp_names.get(c, c) for c in _comps(rxn)], "mets": mlist,
        })
    return {"group": group, "group_by": group_by, "reactions": reactions, "metabolites": list(mets.values()),
            "total": len(rows), "truncated": len(rows) > len(shown)}
