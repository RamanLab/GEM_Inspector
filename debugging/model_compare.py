"""Compare two models component by component.

For genes, metabolites, reactions and the biomass reaction's components the report says what the two models share,
what is only in one of them, and -- for items that are paired -- exactly what differs (flux bounds, direction,
stoichiometry, gene rule, subsystem, formula, charge, objective coefficient). On top of the lists it reports the
naming conventions, similarity scores, a per-subsystem and per-compartment size comparison, the medium (which
exchanges are open in each model and at what rate) and the growth of each model. Nothing is changed in either model.

Items are matched in passes, most exact first, and each item is used once:
  1. identical id
  2. same MetaNetX id (and the same compartment, for metabolites)
  3. same id once the compartment tag is stripped and case is ignored (metabolites)
  4. genes: same gene name
  5. reactions: same equation once the metabolites are paired (so "PGI" in one model and "GLUCOSE6PISO" in another
     are still recognised as the same reaction when they convert the same metabolites with the same coefficients;
     a reaction written in the opposite direction is matched too and noted as "reversed")
"""
import math
import re
from collections import Counter, defaultdict

from annotation.naming import (
    clean_metabolite_display_name,
    detect_compartment_convention,
    metabolite_base_id,
)
from annotation.namespace_mapping import (
    NS_LABELS,
    detect_metabolite_namespace_and_map,
    detect_reaction_namespace_and_map,
)
from core.shared import classify_reactions, find_biomass_reaction, safe_float, subsystem_value

_COMPARTMENT_BASE_RE = re.compile(r"^([A-Za-z]+)\d*$")
_UNRECOGNIZED = "Unrecognized (not in bundled BiGG/VMH/SEED/KEGG/MetaCyc reference)"
TOL = 1e-9
NO_SUBSYSTEM = "(no subsystem)"


def _compartment_group(met):
    """Compartment code with any numeric index dropped ("c0" -> "c")."""
    match = _COMPARTMENT_BASE_RE.match(met.compartment or "")
    return match.group(1).lower() if match else (met.compartment or "").lower()


def _item(obj_id, name, mnx, group=None, coefficient=None, **extra):
    return {"id": obj_id, "name": name, "mnx": mnx, "group": group, "coefficient": coefficient, "extra": extra}


def _num(x):
    x = safe_float(x)
    return None if x is None else round(x, 9)


def _same(a, b):
    if a is None or b is None:
        return a == b
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=TOL)


# --- Naming conventions ------------------------------------------------------

def describe_naming(model):
    """Namespace/compartment conventions of one model plus its id -> MetaNetX maps."""
    met_ns, met_cov, met_ex, met_to_mnx = detect_metabolite_namespace_and_map(model)
    rxn_ns, rxn_cov, rxn_ex, rxn_to_mnx = detect_reaction_namespace_and_map(model)
    conv = detect_compartment_convention(model)
    summary = {
        "metabolites": {"key": met_ns, "label": NS_LABELS.get(met_ns, _UNRECOGNIZED), "example": met_ex, "coverage": met_cov},
        "reactions": {"key": rxn_ns, "label": NS_LABELS.get(rxn_ns, _UNRECOGNIZED), "example": rxn_ex, "coverage": rxn_cov},
        "compartments": {"key": conv["style"], "label": conv["label"], "example": conv["example"], "coverage": conv["coverage"]},
    }
    return summary, met_to_mnx, rxn_to_mnx


def _consistency(a, b):
    if a["key"] is None and b["key"] is None:
        return None
    return a["key"] == b["key"]


def compare_naming(summary_a, summary_b):
    rows = []
    for key, title in (("metabolites", "Metabolite id namespace"), ("reactions", "Reaction id namespace"),
                       ("compartments", "Compartment tag convention")):
        a, b = summary_a[key], summary_b[key]
        rows.append({"aspect": title, "model_a": a, "model_b": b, "consistent": _consistency(a, b)})
    verdicts = [r["consistent"] for r in rows]
    return {"rows": rows, "all_consistent": all(v is True for v in verdicts), "any_inconsistent": any(v is False for v in verdicts)}


# --- Matching ----------------------------------------------------------------

def _key_by_id(item):
    return item["id"]


def _key_by_mnx(item):
    return (item["mnx"], item["group"]) if item["mnx"] else None


def _key_by_normalized_id(item):
    base = metabolite_base_id(item["id"])
    return (base, item["group"]) if item["group"] else base


def _key_by_name(item):
    name = (item["name"] or "").strip().lower()
    return name or None


def match_items(items_a, items_b, passes):
    """Pair items from the two models. `passes` is a list of (label, key_fn); an item is matched at the first pass where
    both sides yield the same key. Returns (pairs, only_a, only_b); pairs are (item_a, item_b, matched_by)."""
    unmatched_a, unmatched_b, pairs = list(items_a), list(items_b), []
    for label, key_fn in passes:
        index_b = {}
        for item in unmatched_b:
            key = key_fn(item)
            if key is not None:
                index_b.setdefault(key, []).append(item)
        used_b, still_a = set(), []
        for item in unmatched_a:
            key = key_fn(item)
            candidates = index_b.get(key) if key is not None else None
            partner = next((c for c in candidates if id(c) not in used_b), None) if candidates else None
            if partner is None:
                still_a.append(item)
                continue
            used_b.add(id(partner))
            pairs.append((item, partner, label))
        unmatched_a = still_a
        unmatched_b = [i for i in unmatched_b if id(i) not in used_b]
    return pairs, unmatched_a, unmatched_b


def _single_row(item, side):
    row = {"id_a": item["id"] if side == "a" else "", "id_b": item["id"] if side == "b" else "",
           "name": item["name"], "metanetx_id": item["mnx"] or "", "matched_by": "", "differences": "", "diff_types": []}
    if item["coefficient"] is not None:
        row["coefficient_a" if side == "a" else "coefficient_b"] = item["coefficient"]
    for k, v in item["extra"].items():
        if k.startswith("show_"):
            row[k[5:] + "_" + side] = v
        elif k == "n_reactions":
            row["n_reactions"] = v
    return row


def _paired_row(a, b, matched_by):
    row = {"id_a": a["id"], "id_b": b["id"], "name": a["name"] or b["name"], "metanetx_id": a["mnx"] or b["mnx"] or "",
           "matched_by": matched_by, "differences": "", "diff_types": []}
    if a["coefficient"] is not None or b["coefficient"] is not None:
        row["coefficient_a"], row["coefficient_b"] = a["coefficient"], b["coefficient"]
    for k, v in a["extra"].items():
        if k.startswith("show_"):
            row[k[5:] + "_a"] = v
    for k, v in b["extra"].items():
        if k.startswith("show_"):
            row[k[5:] + "_b"] = v
    return row


def _add_diff(row, kind, detail):
    row["diff_types"].append(kind)
    row["differences"] = (row["differences"] + "; " if row["differences"] else "") + detail


def _section(shared, only_a, only_b, extra_counts=None):
    differ = [r for r in shared if r["diff_types"]]
    counts = {"shared": len(shared), "only_a": len(only_a), "only_b": len(only_b), "differ": len(differ),
              "total_a": len(shared) + len(only_a), "total_b": len(shared) + len(only_b)}
    union = len(shared) + len(only_a) + len(only_b)
    counts["similarity"] = safe_float(len(shared) / union) if union else None
    counts["identical"] = len(shared) - len(differ)
    types = Counter(t for r in differ for t in set(r["diff_types"]))
    return {"shared": shared, "differ": differ, "only_a": only_a, "only_b": only_b, "counts": counts, "diff_types": dict(types)}


# --- Genes -------------------------------------------------------------------

def compare_genes(model_a, model_b):
    def items(model):
        n = Counter(g.id for r in model.reactions for g in r.genes)
        return [_item(g.id, g.name or "", None, n_reactions=n.get(g.id, 0)) for g in model.genes]
    pairs, only_a, only_b = match_items(items(model_a), items(model_b), [("id", _key_by_id), ("gene name", _key_by_name)])
    shared = []
    for a, b, label in pairs:
        row = _paired_row(a, b, label)
        row["n_reactions_a"], row["n_reactions_b"] = a["extra"]["n_reactions"], b["extra"]["n_reactions"]
        if a["extra"]["n_reactions"] != b["extra"]["n_reactions"]:
            _add_diff(row, "reaction count", f"used by {a['extra']['n_reactions']} vs {b['extra']['n_reactions']} reactions")
        shared.append(row)
    return _section(shared, [_single_row(i, "a") for i in only_a], [_single_row(i, "b") for i in only_b])


# --- Metabolites -------------------------------------------------------------

METABOLITE_PASSES = [("id", _key_by_id), ("MetaNetX id", _key_by_mnx), ("id without compartment tag", _key_by_normalized_id)]


def _metabolite_items(mets, met_to_mnx, comp_names):
    return [_item(m.id, clean_metabolite_display_name(m), met_to_mnx.get(m.id), _compartment_group(m),
                  show_formula=m.formula or "", show_charge=m.charge, show_compartment=comp_names.get(m.compartment, m.compartment))
            for m in mets]


def compare_metabolites(model_a, model_b, mnx_a, mnx_b):
    ca, cb = model_a.compartments, model_b.compartments
    pairs, only_a, only_b = match_items(_metabolite_items(model_a.metabolites, mnx_a, ca),
                                        _metabolite_items(model_b.metabolites, mnx_b, cb), METABOLITE_PASSES)
    shared = []
    for a, b, label in pairs:
        row = _paired_row(a, b, label)
        fa, fb = a["extra"]["show_formula"], b["extra"]["show_formula"]
        if fa and fb and fa != fb:
            _add_diff(row, "formula", f"formula {fa} vs {fb}")
        elif bool(fa) != bool(fb):
            _add_diff(row, "formula", f"formula {'missing in B' if fa else 'missing in A'}")
        qa, qb = a["extra"]["show_charge"], b["extra"]["show_charge"]
        if qa is not None and qb is not None and qa != qb:
            _add_diff(row, "charge", f"charge {qa} vs {qb}")
        elif (qa is None) != (qb is None):
            _add_diff(row, "charge", f"charge {'missing in B' if qb is None else 'missing in A'}")
        shared.append(row)
    section = _section(shared, [_single_row(i, "a") for i in only_a], [_single_row(i, "b") for i in only_b])
    pair_map = {a["id"]: b["id"] for a, b, _ in pairs}        # A metabolite id -> B metabolite id
    return section, pair_map


# --- Reactions ---------------------------------------------------------------

def _gene_set(rxn):
    return frozenset(g.id for g in rxn.genes)


def _signature(rxn, mapping):
    """Equation as {token: coefficient} using `mapping` (metabolite id -> shared token); None if a metabolite is unpaired."""
    sig = {}
    for met, coeff in rxn.metabolites.items():
        token = mapping.get(met.id)
        if token is None:
            return None
        sig[token] = sig.get(token, 0.0) + float(coeff)
    return sig


def _sig_key(sig):
    """Direction-insensitive key: the signature and its negative, whichever sorts first."""
    fwd = tuple(sorted((t, round(c, 6)) for t, c in sig.items() if abs(c) > TOL))
    rev = tuple(sorted((t, round(-c, 6)) for t, c in sig.items() if abs(c) > TOL))
    return min(fwd, rev)


def _reaction_items(model, rxn_to_mnx, mapping, types, side):
    items = []
    for r in model.reactions:
        sig = _signature(r, mapping)
        items.append(_item(r.id, r.name or "", rxn_to_mnx.get(r.id), None,
                           show_equation=r.reaction, show_subsystem=subsystem_value(r) or "", show_gpr=r.gene_reaction_rule or "",
                           show_lb=_num(r.lower_bound), show_ub=_num(r.upper_bound), show_type=types.get(r.id, "internal"),
                           _rxn=r, _sig=sig))
    return items


def _key_by_signature(item):
    sig = item["extra"].get("_sig")
    return _sig_key(sig) if sig else None


def compare_reactions(model_a, model_b, rxn_mnx_a, rxn_mnx_b, met_pairs):
    types_a, types_b = classify_reactions(model_a), classify_reactions(model_b)
    map_a = {a: a for a in met_pairs}                     # token = A's metabolite id
    map_b = {b: a for a, b in met_pairs.items()}
    items_a = _reaction_items(model_a, rxn_mnx_a, map_a, types_a, "a")
    items_b = _reaction_items(model_b, rxn_mnx_b, map_b, types_b, "b")
    passes = [("id", _key_by_id), ("MetaNetX id", _key_by_mnx), ("equation (paired metabolites)", _key_by_signature)]
    pairs, only_a, only_b = match_items(items_a, items_b, passes)
    obj_a = {r.id: r.objective_coefficient for r in model_a.reactions if r.objective_coefficient}
    obj_b = {r.id: r.objective_coefficient for r in model_b.reactions if r.objective_coefficient}

    shared = []
    for a, b, label in pairs:
        ra, rb = a["extra"]["_rxn"], b["extra"]["_rxn"]
        row = _paired_row(a, b, label)
        row["lb_a"], row["ub_a"], row["lb_b"], row["ub_b"] = a["extra"]["show_lb"], a["extra"]["show_ub"], b["extra"]["show_lb"], b["extra"]["show_ub"]
        row["equation_a"], row["equation_b"] = a["extra"]["show_equation"], b["extra"]["show_equation"]
        row["type_a"] = a["extra"]["show_type"]
        # bounds / direction
        if not (_same(row["lb_a"], row["lb_b"]) and _same(row["ub_a"], row["ub_b"])):
            _add_diff(row, "bounds", f"bounds [{row['lb_a']}, {row['ub_a']}] vs [{row['lb_b']}, {row['ub_b']}]")
            rev_a, rev_b = (row["lb_a"] or 0) < 0 < (row["ub_a"] or 0), (row["lb_b"] or 0) < 0 < (row["ub_b"] or 0)
            if rev_a != rev_b:
                _add_diff(row, "reversibility", f"{'reversible' if rev_a else 'irreversible'} in A, {'reversible' if rev_b else 'irreversible'} in B")
        # stoichiometry (only when the metabolites are all paired)
        sa, sb = a["extra"]["_sig"], b["extra"]["_sig"]
        if sa is not None and sb is not None:
            if _sig_key(sa) == _sig_key(sb):
                fwd = {t: round(c, 6) for t, c in sa.items()} == {t: round(c, 6) for t, c in sb.items()}
                if not fwd:
                    _add_diff(row, "direction", "written in the opposite direction")
            else:
                parts = []
                for t in sorted(set(sa) | set(sb)):
                    ca, cb = sa.get(t, 0.0), sb.get(t, 0.0)
                    if not math.isclose(ca, cb, abs_tol=1e-6):
                        parts.append(f"{t}: {ca:g} vs {cb:g}")
                _add_diff(row, "stoichiometry", "stoichiometry " + ", ".join(parts[:6]) + (" …" if len(parts) > 6 else ""))
        else:
            ma = {m.id for m in ra.metabolites}
            mb = {m.id for m in rb.metabolites}
            if len(ma) != len(mb):
                _add_diff(row, "stoichiometry", f"{len(ma)} metabolites in A, {len(mb)} in B")
            else:
                row["stoichiometry_unchecked"] = True
        # GPR
        ga, gb = a["extra"]["show_gpr"], b["extra"]["show_gpr"]
        row["gpr_a"], row["gpr_b"] = ga, gb
        if _gene_set(ra) != _gene_set(rb):
            only_in_a, only_in_b = sorted(_gene_set(ra) - _gene_set(rb)), sorted(_gene_set(rb) - _gene_set(ra))
            _add_diff(row, "GPR", "genes " + (f"only in A: {', '.join(only_in_a[:4])}" if only_in_a else "") +
                      ("; " if only_in_a and only_in_b else "") + (f"only in B: {', '.join(only_in_b[:4])}" if only_in_b else ""))
        elif re.sub(r"\s+", "", ga.lower()) != re.sub(r"\s+", "", gb.lower()) and ga and gb:
            _add_diff(row, "GPR", "same genes, different AND/OR logic")
        # subsystem
        sa_, sb_ = a["extra"]["show_subsystem"], b["extra"]["show_subsystem"]
        row["subsystem_a"], row["subsystem_b"] = sa_, sb_
        if sa_ != sb_ and (sa_ or sb_):
            _add_diff(row, "subsystem", f"subsystem '{sa_ or 'none'}' vs '{sb_ or 'none'}'")
        # objective
        oa, ob = obj_a.get(ra.id, 0.0), obj_b.get(rb.id, 0.0)
        if (oa != 0) != (ob != 0) or (oa and ob and not math.isclose(oa, ob)):
            _add_diff(row, "objective", f"objective coefficient {oa:g} vs {ob:g}")
        shared.append(row)

    def single(item, side):
        row = _single_row(item, side)
        e = item["extra"]
        row["equation_" + side] = e["show_equation"]; row["subsystem_" + side] = e["show_subsystem"]; row["gpr_" + side] = e["show_gpr"]
        row["lb_" + side], row["ub_" + side] = e["show_lb"], e["show_ub"]; row["type_" + side] = e["show_type"]
        return row

    return _section(shared, [single(i, "a") for i in only_a], [single(i, "b") for i in only_b])


# --- Biomass -----------------------------------------------------------------

def _biomass_info(model, met_to_mnx):
    rxn_id = find_biomass_reaction(model)
    if rxn_id is None:
        return None
    rxn = model.reactions.get_by_id(rxn_id)
    items = [_item(m.id, clean_metabolite_display_name(m), met_to_mnx.get(m.id), _compartment_group(m), safe_float(coeff))
             for m, coeff in rxn.metabolites.items()]
    return {"id": rxn.id, "name": rxn.name or "", "n_components": len(items), "items": items}


def compare_biomass(model_a, model_b, mnx_a, mnx_b):
    info_a, info_b = _biomass_info(model_a, mnx_a), _biomass_info(model_b, mnx_b)
    result = {"reaction_a": {k: info_a[k] for k in ("id", "name", "n_components")} if info_a else None,
              "reaction_b": {k: info_b[k] for k in ("id", "name", "n_components")} if info_b else None}
    if info_a is None or info_b is None:
        result["error"] = "A biomass/objective reaction could not be identified in " + (
            "both models." if info_a is None and info_b is None else ("model A." if info_a is None else "model B."))
        return result
    pairs, only_a, only_b = match_items(info_a["items"], info_b["items"], METABOLITE_PASSES)
    shared = []
    for a, b, label in pairs:
        row = _paired_row(a, b, label)
        if a["coefficient"] is not None and b["coefficient"] is not None and not _same(a["coefficient"], b["coefficient"]):
            _add_diff(row, "coefficient", f"coefficient {a['coefficient']:g} vs {b['coefficient']:g}")
        shared.append(row)
    result.update(_section(shared, [_single_row(i, "a") for i in only_a], [_single_row(i, "b") for i in only_b]))
    return result


# --- Subsystems and compartments ----------------------------------------------

def compare_subsystems(model_a, model_b, reaction_section):
    """Reactions per subsystem in each model, with how many of them are paired. Subsystems are matched by name
    (case-insensitive); a model with no subsystem annotation is reported as such."""
    def counts(model):
        c = defaultdict(int)
        for r in model.reactions:
            c[subsystem_value(r) or NO_SUBSYSTEM] += 1
        return c
    ca, cb = counts(model_a), counts(model_b)
    paired = defaultdict(int)
    for row in reaction_section["shared"]:
        paired[(row.get("subsystem_a") or NO_SUBSYSTEM).lower()] += 1
    names, seen = {}, set()
    for n in list(ca) + list(cb):
        names.setdefault(n.lower(), n)
    rows = []
    for key, label in names.items():
        a = sum(v for k, v in ca.items() if k.lower() == key)
        b = sum(v for k, v in cb.items() if k.lower() == key)
        rows.append({"subsystem": label, "n_a": a, "n_b": b, "delta": b - a, "paired": paired.get(key, 0),
                     "status": "both" if a and b else ("only_a" if a else "only_b")})
    rows.sort(key=lambda r: (-(abs(r["delta"])), r["subsystem"]))
    annotated_a = sum(v for k, v in ca.items() if k != NO_SUBSYSTEM)
    annotated_b = sum(v for k, v in cb.items() if k != NO_SUBSYSTEM)
    return {"rows": rows, "annotated_a": annotated_a, "annotated_b": annotated_b,
            "total_a": len(model_a.reactions), "total_b": len(model_b.reactions),
            "none_a": annotated_a == 0, "none_b": annotated_b == 0}


def compare_compartments(model_a, model_b):
    def info(model):
        out = {}
        for cid, name in model.compartments.items():
            out[cid] = {"name": name or cid, "mets": 0, "rxns": set()}
        for m in model.metabolites:
            out.setdefault(m.compartment, {"name": m.compartment, "mets": 0, "rxns": set()})["mets"] += 1
        for r in model.reactions:
            for c in {m.compartment for m in r.metabolites}:
                out.setdefault(c, {"name": c, "mets": 0, "rxns": set()})["rxns"].add(r.id)
        return out
    ia, ib = info(model_a), info(model_b)
    group = lambda c: (_COMPARTMENT_BASE_RE.match(c or "").group(1).lower() if _COMPARTMENT_BASE_RE.match(c or "") else (c or "").lower())
    keys = {}
    for c in list(ia) + list(ib):
        keys.setdefault(group(c), c)
    rows = []
    for g in keys:
        ea = [v for c, v in ia.items() if group(c) == g]; eb = [v for c, v in ib.items() if group(c) == g]
        rows.append({"compartment": g, "name_a": ea[0]["name"] if ea else "", "name_b": eb[0]["name"] if eb else "",
                     "mets_a": sum(v["mets"] for v in ea), "mets_b": sum(v["mets"] for v in eb),
                     "rxns_a": sum(len(v["rxns"]) for v in ea), "rxns_b": sum(len(v["rxns"]) for v in eb),
                     "status": "both" if ea and eb else ("only_a" if ea else "only_b")})
    rows.sort(key=lambda r: -(r["mets_a"] + r["mets_b"]))
    return {"rows": rows}


# --- Medium and growth -------------------------------------------------------

def _uptakes(model, types):
    """{metabolite id: (exchange id, uptake rate)} for exchanges that allow uptake (lower bound < 0)."""
    out = {}
    for r in model.reactions:
        if types.get(r.id) != "exchange" or len(r.metabolites) != 1:
            continue
        met = next(iter(r.metabolites))
        coeff = r.metabolites[met]
        # uptake = flux that brings the metabolite in: negative flux when coefficient is -1, positive when +1
        rate = -r.lower_bound if coeff < 0 else r.upper_bound
        out[met.id] = (r.id, met, float(rate) if rate and rate > TOL else 0.0, r.lower_bound, r.upper_bound)
    return out


def compare_medium(model_a, model_b, met_pairs):
    """Which exchanges allow uptake in each model, and at what rate. Exchanges are paired through their metabolite
    (the metabolite pairing made for the metabolite list)."""
    ua, ub = _uptakes(model_a, classify_reactions(model_a)), _uptakes(model_b, classify_reactions(model_b))
    rows, used_b = [], set()
    for mid, (xid, met, rate, _lb, _ub) in ua.items():
        if rate <= 0:
            continue
        partner = met_pairs.get(mid)
        other = ub.get(partner) if partner else None
        if other is not None:
            used_b.add(partner)
        rb = other[2] if other is not None else 0.0
        if rb > 0:
            status = "both" if _same(rate, rb) else "differ"
            note = ""
        else:
            status = "only_a"
            note = "closed in B" if other is not None else "no exchange for it in B"
        rows.append({"metabolite": met.id, "name": clean_metabolite_display_name(met), "exchange_a": xid, "exchange_b": other[0] if other else "",
                     "uptake_a": rate, "uptake_b": rb if other is not None else None, "status": status, "note": note})
    a_by_b = {b: a for a, b in met_pairs.items()}
    for mid, (xid, met, rate, _lb, _ub) in ub.items():
        if rate <= 0 or mid in used_b:
            continue
        partner = a_by_b.get(mid)
        other = ua.get(partner) if partner else None
        rows.append({"metabolite": met.id, "name": clean_metabolite_display_name(met), "exchange_a": other[0] if other else "", "exchange_b": xid,
                     "uptake_a": other[2] if other is not None else None, "uptake_b": rate, "status": "only_b",
                     "note": "closed in A" if other is not None else "no exchange for it in A"})
    order = {"differ": 0, "only_a": 1, "only_b": 2, "both": 3}
    rows.sort(key=lambda r: (order[r["status"]], r["metabolite"]))
    c = Counter(r["status"] for r in rows)
    return {"rows": rows, "counts": {"both": c["both"], "differ": c["differ"], "only_a": c["only_a"], "only_b": c["only_b"],
                                     "open_a": sum(1 for v in ua.values() if v[2] > 0), "open_b": sum(1 for v in ub.values() if v[2] > 0)}}


def _growth(model):
    try:
        sol = model.optimize()
        obj = [r.id for r in model.reactions if r.objective_coefficient]
        return {"objective": safe_float(sol.objective_value), "status": sol.status, "reactions": obj[:3],
                "direction": model.objective.direction}
    except Exception as exc:
        return {"objective": None, "status": f"failed: {exc}", "reactions": [], "direction": ""}


# --- Entry point -------------------------------------------------------------

def compare_models(model_a, model_b):
    """Full comparison report for the Compare Models tab."""
    naming_a, met_mnx_a, rxn_mnx_a = describe_naming(model_a)
    naming_b, met_mnx_b, rxn_mnx_b = describe_naming(model_b)
    metabolites, met_pairs = compare_metabolites(model_a, model_b, met_mnx_a, met_mnx_b)
    reactions = compare_reactions(model_a, model_b, rxn_mnx_a, rxn_mnx_b, met_pairs)
    genes = compare_genes(model_a, model_b)
    biomass = compare_biomass(model_a, model_b, met_mnx_a, met_mnx_b)
    sections = {"genes": genes, "metabolites": metabolites, "reactions": reactions}
    sims = [s["counts"]["similarity"] for s in sections.values() if s["counts"]["similarity"] is not None]
    return {
        "labels": {"a": model_a.id or "Model A", "b": model_b.id or "Model B"},
        "naming": compare_naming(naming_a, naming_b),
        "genes": genes, "metabolites": metabolites, "reactions": reactions, "biomass": biomass,
        "subsystems": compare_subsystems(model_a, model_b, reactions),
        "compartments": compare_compartments(model_a, model_b),
        "medium": compare_medium(model_a, model_b, met_pairs),
        "growth": {"a": _growth(model_a), "b": _growth(model_b)},
        "overall_similarity": safe_float(sum(sims) / len(sims)) if sims else None,
    }
