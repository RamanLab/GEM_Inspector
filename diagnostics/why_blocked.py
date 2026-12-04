"""Explain why one reaction is blocked, from the network around it (no extra solver run).

A reaction can only carry flux in a direction if every substrate can be supplied by some other reaction that is
itself not blocked, and every product can be taken away by one. The metabolites that fail this are the reason.
When none fails, the block comes from a longer chain, a loop or a bound, which the Pathway Tracer can follow.
"""
from diagnostics.gapfind import CLASS_LABELS, compute_dead_ends
from diagnostics.network_gaps import compute_blocked_ids
from core.shared import safe_float

EPS = 1e-9


def _can_produce(rxn, coeff):
    return (coeff > 0 and rxn.upper_bound > EPS) or (coeff < 0 and rxn.lower_bound < -EPS)


def _can_consume(rxn, coeff):
    return (coeff < 0 and rxn.upper_bound > EPS) or (coeff > 0 and rxn.lower_bound < -EPS)


def _kind(rxn):
    if rxn.boundary:
        return "exchange" if rxn.id.upper().startswith("EX_") else "demand"
    comps = {m.compartment for m in rxn.metabolites}
    return "transport" if len(comps) > 1 else "internal"


def _closed_boundary(met, rxn_id, need_supply):
    """Boundary reactions of `met` whose own bounds shut the direction that is needed: the nutrient is simply not in
    the medium (supply) or secretion is not allowed (outlet)."""
    out = []
    for other in met.reactions:
        if other.id == rxn_id or not other.boundary:
            continue
        c = other.metabolites[met]
        if (need_supply and not _can_produce(other, c)) or (not need_supply and not _can_consume(other, c)):
            out.append(other.id)
    return out


def explain_blocked(model, reaction_id):
    if reaction_id not in model.reactions:
        return {"error": f"Reaction {reaction_id} is not in the model."}
    rxn = model.reactions.get_by_id(reaction_id)
    blocked = set(compute_blocked_ids(model))
    dead = compute_dead_ends(model)
    dead_classes = {} if "error" in dead else dead.get("classes", {})
    lb, ub = rxn.lower_bound, rxn.upper_bound
    kind = _kind(rxn)
    base = {"id": rxn.id, "kind": kind, "name": rxn.name, "equation": rxn.reaction, "lower_bound": safe_float(lb),
            "upper_bound": safe_float(ub), "gene_reaction_rule": rxn.gene_reaction_rule,
            "is_blocked": rxn.id in blocked}

    forward, reverse = ub > EPS, lb < -EPS
    mets = []
    for met, coeff in rxn.metabolites.items():
        producers, consumers = [], []
        for other in met.reactions:
            if other.id == rxn.id:
                continue
            c = other.metabolites[met]
            entry = {"id": other.id, "name": other.name, "blocked": other.id in blocked,
                     "bounds": [safe_float(other.lower_bound), safe_float(other.upper_bound)]}
            if _can_produce(other, c):
                producers.append(entry)
            if _can_consume(other, c):
                consumers.append(entry)
        live_p = [e for e in producers if not e["blocked"]]
        live_c = [e for e in consumers if not e["blocked"]]
        # Forward the reaction needs its substrates supplied and its products taken away; reverse is the mirror.
        need_supply_fwd = coeff < 0
        problems = {}
        if forward:
            problems["forward"] = ("no_supply" if need_supply_fwd and not live_p else
                                   "no_outlet" if not need_supply_fwd and not live_c else None)
        if reverse:
            problems["reverse"] = ("no_supply" if not need_supply_fwd and not live_p else
                                   "no_outlet" if need_supply_fwd and not live_c else None)
        mets.append({
            "id": met.id, "name": met.name or met.id, "compartment": met.compartment,
            "coefficient": safe_float(coeff),
            "role": "substrate" if coeff < 0 else "product",
            "producers": len(producers), "consumers": len(consumers),
            "live_producers": len(live_p), "live_consumers": len(live_c),
            "dead_end": " + ".join(CLASS_LABELS[c] for c in dead_classes.get(met.id, [])) or None,
            "problems": problems,
            "closed_boundary": _closed_boundary(met, rxn.id, any(v == "no_supply" for v in problems.values())) if any(problems.values()) else [],
            "neighbours": (producers + consumers)[:12] if not (live_p and live_c) else [],
            "blocked_neighbours": [e["id"] for e in (producers + consumers) if e["blocked"]][:12],
        })

    reasons, culprits, medium_closed = [], set(), set()
    if not forward and not reverse:
        reasons.append("Both bounds are zero, so the reaction is closed by its own bounds, not by the network. "
                       "Reopen it if it should run.")
    else:
        for direction in ("forward", "reverse"):
            if (direction == "forward" and not forward) or (direction == "reverse" and not reverse):
                continue
            bad = [(m, m["problems"][direction]) for m in mets if m["problems"].get(direction)]
            label = "as written" if direction == "forward" else "in reverse"
            if not bad:
                continue
            for m, why in bad:
                culprits.add(m["id"])
                if m["closed_boundary"]:
                    medium_closed.add(m["id"])
                    ids = ", ".join(m["closed_boundary"][:3])
                    reasons.append(
                        (f"Running {label}, {m['name']} ({m['id']}) would have to enter the model, but its exchange ({ids}) "
                         "is closed in the current medium" if why == "no_supply" else
                         f"Running {label}, {m['name']} ({m['id']}) would have to leave the model, but its exchange ({ids}) "
                         "does not allow secretion") + ".")
                elif why == "no_supply":
                    reasons.append(f"Running {label}, nothing can supply {m['name']} ({m['id']}): "
                                   + ("no other reaction makes it" if not m["producers"] else
                                      f"the {m['producers']} reaction(s) that could make it are themselves blocked")
                                   + (f". GapFind class: {m['dead_end']}" if m["dead_end"] else "") + ".")
                else:
                    reasons.append(f"Running {label}, nothing can use up {m['name']} ({m['id']}): "
                                   + ("no other reaction consumes it" if not m["consumers"] else
                                      f"the {m['consumers']} reaction(s) that could consume it are themselves blocked")
                                   + (f". GapFind class: {m['dead_end']}" if m["dead_end"] else "") + ".")
    if not reasons and rxn.id in blocked:
        reasons.append("Every metabolite has a live reaction on each side, so no single missing supply or outlet "
                       "explains the block. It comes from a longer chain, a thermodynamically infeasible loop, or "
                       "a stoichiometric constraint (for example a conserved pool). Trace the reaction to follow it.")
    if not rxn.id in blocked and not reasons:
        reasons.append("This reaction is not blocked under the current bounds.")
    # Is this a defect, or just inactive in the current scenario? An exchange or transporter that is not linked to a
    # dead-end metabolite is usually blocked because its compound is not in the medium, which is expected.
    real = {c for c in culprits if c not in medium_closed}
    dead_linked = any(m["dead_end"] for m in mets)
    scenario = None
    if rxn.id in blocked and kind in ("exchange", "transport") and not dead_linked:
        if not forward and not reverse:
            scenario = (f"This {kind} reaction is switched off by its own bounds (both are zero) and is not linked to any "
                        "dead-end metabolite. That is often deliberate, for example a compound that the medium does not "
                        "provide; reopen the bounds if the model should use it.")
        elif kind == "exchange":
            scenario = ("This is an exchange reaction, and it is not linked to any dead-end metabolite. A blocked exchange "
                        "usually means the compound is not in the current medium (uptake bound is zero) or cannot be taken "
                        "up and used; it is not an error by itself. Add the compound to the medium to see whether it becomes active.")
        else:
            scenario = ("This is a transport reaction, and it is not linked to any dead-end metabolite. It is inactive in "
                        "the current scenario, most likely because the compound it moves is not in the medium (or the "
                        "carrier or co-substrate it needs is not available), but it may carry flux under another medium. "
                        "That is not a defect unless the model should be able to use this compound.")
    fixes = []
    if scenario:
        fixes.append("Nothing needs to be fixed if this compound is not meant to be available. To check, add it to the "
                     "medium (Diet) or run Growth conditions with it as the only source.")
    elif real:
        fixes.append("Add a reaction or transporter that makes or removes the metabolite(s) marked below, or fix "
                     "the direction/bounds of the blocked neighbours listed for them.")
    elif medium_closed:
        fixes.append("The block comes from a closed exchange: open it (add the compound to the medium) if the model "
                     "should use or release it.")
    n_chain = sum(1 for m in mets if m["blocked_neighbours"])
    if n_chain and not scenario:
        fixes.append("Some neighbouring reactions are blocked too: fixing the root gap (see Dead-end metabolites) "
                     "often frees a whole chain.")
    return {**base, "metabolites": mets, "reasons": reasons, "suggestions": fixes,
            "culprits": sorted(culprits), "scenario": scenario, "dead_end_linked": dead_linked}
