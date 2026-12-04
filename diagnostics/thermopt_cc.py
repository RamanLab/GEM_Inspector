"""Thermodynamic consistency and infeasible-cycle (TIC) audit (ThermOptCC).

Stoichiometric consistency (spectra_cc / FVA) asks whether a reaction can carry
steady-state flux (S v = 0, lb <= v <= ub). A reaction can pass that check
solely because it participates in, or is fed by, a thermodynamically infeasible
cycle (TIC) -- a closed internal loop carrying flux with zero net input or
output, violating the second law of thermodynamics.

This self-contained module implements ThermOptCC (Kumar & Bhatt, iScience 2025)
directly on COBRApy/optlang + SciPy sparse matrices with no external package
requirement:

  1. Cycling (TIC) reaction detection (pure LP via spectra_cc): closes all
     boundary reactions, relaxes forced flux bounds to include zero, and finds
     every reaction that can still carry steady-state flux. Works on all LP
     solvers (including GLPK and HiGHS).
  2. ThermOptCC full consistency check (MILP, requires Gurobi or CPLEX):
     combines Gordan free-energy LP witness certification (G - S_tic^T mu = 0)
     with sparse-cycle Big-M indicator MILP solves to identify reactions that
     are stoichiometrically consistent yet thermodynamically blocked, and
     (optionally, when get_direction=True) reactions whose reversible bounds
     collapse to a single thermodynamically feasible direction.
"""
from copy import deepcopy
import math
import time

import numpy as np
from optlang.interface import FEASIBLE, OPTIMAL
from optlang.symbolics import Zero

from annotation.namespace_mapping import detect_reaction_namespace_and_map
from core.memo import not_error, remember
from core.shared import classify_reactions, safe_float, subsystem_value
from core.solver_config import commercial_milp_solver, threads as configured_threads

DEFAULT_TOL = 1e-4
BOUND_NORM = 1000.0
BIG_M = BOUND_NORM + 1.0
MIN_FEASIBILITY = 1e-6
INTEGRALITY_TOL = 1e-9
GORDAN_BOUND = 1000.0
INITIAL_TIME_LIMIT = 120.0
TIME_LIMIT_STEP = 60.0
MAX_TIME_LIMIT = 600.0

BLOCKED = "Blocked"
UNBLOCKED = "Unblocked"
FORWARD = "Forward"
REVERSE = "Reverse"
REVERSIBLE = "Reversible"

THERMOPT_CLASS_LABELS = {
    "in_tic": "In internal cycle (TIC)",
    "tic_dependent": "Dependent on TIC",
}


def thermopt_availability():
    """(available: bool, solver: str|None, message: str|None) for the UI."""
    solver = commercial_milp_solver()
    if solver:
        return True, solver, None
    return (
        False,
        None,
        "Full ThermOptCC solves mixed-integer indicator programs that require Gurobi or CPLEX "
        "(free academic licences are available; see Solvers in the documentation). You can still "
        "detect cycling (TIC) reactions below using the pure-LP SPECTRA check.",
    )


def _subset_model(model, keep_ids):
    """Build a new cobra.Model containing only `keep_ids` in linear time."""
    from cobra.core import Model
    from cobra.core.dictlist import DictList

    keep = set(keep_ids)
    reactions = [rxn for rxn in model.reactions if rxn.id in keep]
    metabolites = {met for rxn in reactions for met in rxn._metabolites}
    genes = {gene for rxn in reactions for gene in rxn._genes}

    detached = [(obj, obj._model) for obj in (*reactions, *metabolites, *genes)]
    for obj, _ in detached:
        obj._model = None
    try:
        copies = deepcopy(reactions)
    finally:
        for obj, owner in detached:
            obj._model = owner

    subset = Model(model.id)
    subset.compartments = dict(model.compartments)
    subset.add_reactions(copies)
    for attr in ("metabolites", "genes"):
        pos = {obj.id: i for i, obj in enumerate(getattr(model, attr))}
        cur = list(getattr(subset, attr))
        setattr(subset, attr, DictList(sorted(cur, key=lambda o: pos[o.id])))
    subset.solver = model.solver.interface
    subset.tolerance = model.tolerance
    return subset


def _relax_forced_bounds(model):
    """Relax positive lower bounds (e.g. ATPM > 0) and negative upper bounds to
    0.0 in place so physiological maintenance demands do not render S v = 0
    infeasible or mask structural thermodynamics. Returns relaxed reaction IDs."""
    relaxed = []
    for rxn in model.reactions:
        lb, ub = rxn.bounds
        new_lb = min(lb, 0.0)
        new_ub = max(ub, 0.0)
        if (new_lb, new_ub) != (lb, ub):
            rxn.bounds = (new_lb, new_ub)
            relaxed.append(rxn.id)
    return relaxed


def _flip_reverse_only(model):
    """Convert reverse-only reactions (lb < 0, ub <= 0) to forward in place."""
    flipped = set()
    for rxn in model.reactions:
        lb, ub = rxn.bounds
        if math.isnan(lb) or math.isnan(ub) or lb > ub:
            raise ValueError(f"Reaction {rxn.id!r} has invalid bounds ({lb}, {ub}).")
        if ub > 0.0 or lb >= 0.0:
            continue
        rxn.add_metabolites({met: -2.0 * coef for met, coef in rxn.metabolites.items()}, combine=True)
        rxn.bounds = (-ub, -lb)
        flipped.add(rxn.id)
    return flipped


def _normalise_bounds(model):
    """Clamp extreme default bounds exceeding BOUND_NORM (e.g. +-999999, +-inf)
    down to BOUND_NORM so Big-M indicator constraints stay well-conditioned."""
    if not model.reactions:
        return
    neg_lowers = [abs(r.lower_bound) for r in model.reactions if r.lower_bound < 0.0 and math.isfinite(r.lower_bound)]
    pos_uppers = [r.upper_bound for r in model.reactions if r.upper_bound > 0.0 and math.isfinite(r.upper_bound)]
    max_lo = max(neg_lowers, default=0.0)
    max_hi = max(pos_uppers, default=0.0)
    for rxn in model.reactions:
        lb, ub = rxn.bounds
        nlb, nub = lb, ub
        if lb < 0.0 and (math.isinf(lb) or (max_lo > BOUND_NORM and abs(lb) == max_lo)):
            nlb = -BOUND_NORM
        if ub > 0.0 and (math.isinf(ub) or (max_hi > BOUND_NORM and ub == max_hi)):
            nub = max(nlb, BOUND_NORM)
        if (nlb, nub) != (lb, ub):
            rxn.bounds = (nlb, nub)


def _consistent_ids(model, tol=DEFAULT_TOL, seed=0):
    """Stoichiometrically consistent reaction IDs at threshold `tol` using
    SPECTRA (with fallback to FVA if spectra_cc is absent)."""
    if not model.reactions:
        return set()
    saved = {}
    saved_model_tol = getattr(model, "tolerance", None)
    tols = getattr(getattr(model, "solver", None), "configuration", None)
    tols = getattr(tols, "tolerances", None)
    if tols is not None:
        for attr in ("feasibility", "optimality", "integrality"):
            try:
                saved[attr] = getattr(tols, attr)
            except (AttributeError, ValueError):
                pass
        for attr in ("feasibility", "optimality"):
            try:
                setattr(tols, attr, 1e-9)
            except (AttributeError, ValueError):
                pass
    if saved_model_tol is not None and saved_model_tol > min(1e-9, 0.5 * tol):
        try:
            model.tolerance = min(1e-9, 0.5 * tol)
        except (AttributeError, ValueError):
            pass
    try:
        try:
            from cobra.flux_analysis.spectra_cc import _find_consistent_reaction_ids
            ids, _ = _find_consistent_reaction_ids(model, tol=tol, zero_cutoff=0.99 * tol, seed=seed)
            return set(ids)
        except ImportError:
            pass
        try:
            from cobra.flux_analysis.spectra_cc import spectra_cc
            pruned = spectra_cc(model, tol=tol, zero_cutoff=0.99 * tol, seed=seed)
            return {r.id for r in pruned.reactions}
        except ImportError:
            from cobra.flux_analysis import find_blocked_reactions
            blocked = set(find_blocked_reactions(model, zero_cutoff=0.99 * tol, open_exchanges=False))
            return {r.id for r in model.reactions if r.id not in blocked}
    finally:
        if saved_model_tol is not None:
            try:
                model.tolerance = saved_model_tol
            except (AttributeError, ValueError):
                pass
        if tols is not None:
            for attr, val in saved.items():
                if val is not None:
                    try:
                        setattr(tols, attr, val)
                    except (AttributeError, ValueError):
                        pass


def _cycle_stoichiometry(oriented_model, tol=DEFAULT_TOL, seed=0):
    """Return (tic_ids, s_tic_csc) for reactions able to cycle when all boundary
    reactions are shut."""
    from cobra.util.array import create_stoichiometric_matrix

    restricted = oriented_model.copy()
    for rxn in restricted.reactions:
        lb, ub = rxn.bounds
        if rxn.boundary:
            nlb, nub = 0.0, 0.0
        else:
            nlb, nub = min(lb, 0.0), max(ub, 0.0)
        if (nlb, nub) != (lb, ub):
            rxn.bounds = (nlb, nub)

    consistent = _consistent_ids(restricted, tol=tol, seed=seed)
    tic_ids = [r.id for r in oriented_model.reactions if r.id in consistent]
    if not tic_ids:
        return [], None
    reduced = _subset_model(restricted, consistent)
    s_tic_csc = create_stoichiometric_matrix(reduced, array_type="dok").tocsc()
    return tic_ids, s_tic_csc


def _configure_lp_solver(opt_model, solver_name):
    for attr in ("feasibility", "optimality"):
        try:
            setattr(opt_model.configuration.tolerances, attr, 1e-9)
        except (AttributeError, ValueError):
            pass
    try:
        if solver_name == "gurobi":
            opt_model.problem.Params.OutputFlag = 0
            opt_model.problem.Params.Threads = 1
        elif solver_name == "cplex":
            opt_model.problem.set_results_stream(None)
            opt_model.problem.set_log_stream(None)
            opt_model.problem.parameters.threads.set(1)
    except Exception:
        pass


def _configure_milp_solver(opt_model, solver_name, n_threads):
    try:
        opt_model.configuration.tolerances.feasibility = MIN_FEASIBILITY
    except (AttributeError, ValueError):
        pass
    try:
        opt_model.configuration.tolerances.integrality = INTEGRALITY_TOL
    except (AttributeError, ValueError):
        pass
    try:
        if solver_name == "gurobi":
            opt_model.problem.Params.OutputFlag = 0
            opt_model.problem.Params.IntFeasTol = INTEGRALITY_TOL
            opt_model.problem.Params.FeasibilityTol = MIN_FEASIBILITY
            opt_model.problem.Params.OptimalityTol = 1e-9
            opt_model.problem.Params.SolutionLimit = 1
            opt_model.problem.Params.Threads = max(1, int(n_threads))
        elif solver_name == "cplex":
            opt_model.problem.set_results_stream(None)
            opt_model.problem.set_log_stream(None)
            opt_model.problem.parameters.mip.tolerances.integrality.set(INTEGRALITY_TOL)
            opt_model.problem.parameters.simplex.tolerances.feasibility.set(MIN_FEASIBILITY)
            opt_model.problem.parameters.mip.limits.solutions.set(1)
            opt_model.problem.parameters.threads.set(max(1, int(n_threads)))
    except Exception:
        pass


def _set_milp_timeout(opt_model, solver_name, seconds):
    sec = float(max(1, round(seconds)))
    try:
        opt_model.configuration.timeout = int(sec)
    except Exception:
        pass
    try:
        if solver_name == "gurobi":
            opt_model.problem.Params.TimeLimit = sec
        elif solver_name == "cplex":
            opt_model.problem.parameters.timelimit.set(sec)
    except Exception:
        pass


def _build_steady_state_lp(iface, s_csr, lb, ub, solver_name):
    """Reusable steady-state LP (S v = 0, lb <= v <= ub) in optlang."""
    n_rxns = len(lb)
    lp = iface.Model(name="tocc_lp")
    _configure_lp_solver(lp, solver_name)
    v_vars = [iface.Variable(f"v_{i}", lb=float(lb[i]), ub=float(ub[i])) for i in range(n_rxns)]
    lp.add(v_vars)
    lp.update()

    constrs = []
    for row in range(s_csr.shape[0]):
        st, en = s_csr.indptr[row], s_csr.indptr[row + 1]
        if st < en:
            c = iface.Constraint(Zero, name=f"mb_{row}", lb=0.0, ub=0.0)
            terms = {v_vars[int(col)]: float(val) for col, val in zip(s_csr.indices[st:en], s_csr.data[st:en])}
            constrs.append((c, terms))
    lp.add([c for c, _ in constrs])
    lp.update()
    for c, terms in constrs:
        c.set_linear_coefficients(terms)
    return lp, v_vars


def _build_gordan_lp(iface, s_tic_csc, solver_name):
    """Reusable Gordan loop-freeness LP (G - S_tic^T mu = 0) in optlang."""
    m_mets, m_tic = s_tic_csc.shape
    g_lp = iface.Model(name="tocc_gordan")
    _configure_lp_solver(g_lp, solver_name)
    g_vars = [iface.Variable(f"g_{j}", lb=-GORDAN_BOUND, ub=GORDAN_BOUND) for j in range(m_tic)]
    mu_vars = [iface.Variable(f"mu_{r}") for r in range(m_mets)]
    g_lp.add(g_vars + mu_vars)
    g_lp.update()

    constrs = []
    for j in range(m_tic):
        st, en = s_tic_csc.indptr[j], s_tic_csc.indptr[j + 1]
        c = iface.Constraint(Zero, name=f"pot_{j}", lb=0.0, ub=0.0)
        terms = {g_vars[j]: 1.0}
        for row, val in zip(s_tic_csc.indices[st:en], s_tic_csc.data[st:en]):
            if val != 0.0:
                terms[mu_vars[int(row)]] = -float(val)
        constrs.append((c, terms))
    g_lp.add([c for c, _ in constrs])
    g_lp.update()
    for c, terms in constrs:
        c.set_linear_coefficients(terms)
    g_lp.objective = iface.Objective(Zero, direction="max")
    return g_lp, g_vars


def _build_sparse_cycle_milp(iface, s_csr, lb, ub, tic_indices, s_tic_csc, solver_name, n_threads):
    """Exact sparse-cycle Big-M MILP: binaries and potentials are needed only on
    `tic_indices` because non-cycling reactions cannot take part in any TIC."""
    n_rxns = len(lb)
    m_mets_tic, m_tic = s_tic_csc.shape
    milp = iface.Model(name="tocc_milp")
    _configure_milp_solver(milp, solver_name, n_threads)

    v_vars = [iface.Variable(f"v_{i}", lb=float(lb[i]), ub=float(ub[i])) for i in range(n_rxns)]
    zp_vars = [
        iface.Variable(f"zp_{j}", type="binary", lb=0.0, ub=(0.0 if ub[r] <= 0.0 else 1.0))
        for j, r in enumerate(tic_indices)
    ]
    zm_vars = {
        j: iface.Variable(f"zm_{j}", type="binary", lb=0.0, ub=1.0)
        for j, r in enumerate(tic_indices) if lb[r] < 0.0
    }
    g_vars = [iface.Variable(f"g_{j}", lb=-BOUND_NORM, ub=BOUND_NORM) for j in range(m_tic)]
    mu_vars = [iface.Variable(f"mu_{r}") for r in range(m_mets_tic)]

    milp.add(v_vars + zp_vars + list(zm_vars.values()) + g_vars + mu_vars)
    milp.update()

    constrs = []
    # 1. Steady state: S v = 0
    for row in range(s_csr.shape[0]):
        st, en = s_csr.indptr[row], s_csr.indptr[row + 1]
        if st < en:
            c = iface.Constraint(Zero, name=f"mb_{row}", lb=0.0, ub=0.0)
            terms = {v_vars[int(col)]: float(val) for col, val in zip(s_csr.indices[st:en], s_csr.data[st:en])}
            constrs.append((c, terms))

    # 2. Thermodynamic loop law on cycling subnetwork: G - S_tic^T mu = 0
    for j in range(m_tic):
        st, en = s_tic_csc.indptr[j], s_tic_csc.indptr[j + 1]
        c = iface.Constraint(Zero, name=f"pot_{j}", lb=0.0, ub=0.0)
        terms = {g_vars[j]: 1.0}
        for row, val in zip(s_tic_csc.indices[st:en], s_tic_csc.data[st:en]):
            if val != 0.0:
                terms[mu_vars[int(row)]] = -float(val)
        constrs.append((c, terms))

    # 3. Indicator Big-M coupling on cycling reactions
    for j, r_idx in enumerate(tic_indices):
        v_var, zp_var, g_var = v_vars[r_idx], zp_vars[j], g_vars[j]
        zm_var = zm_vars.get(j)

        c_up = iface.Constraint(Zero, name=f"tup_{j}", ub=0.0)
        constrs.append((c_up, {v_var: 1.0, zp_var: -float(ub[r_idx])}))

        c_gf = iface.Constraint(Zero, name=f"tgf_{j}", ub=BOUND_NORM)
        constrs.append((c_gf, {g_var: 1.0, zp_var: BIG_M}))

        if zm_var is not None:
            c_lo = iface.Constraint(Zero, name=f"tlo_{j}", lb=0.0)
            constrs.append((c_lo, {v_var: 1.0, zm_var: -float(lb[r_idx])}))

            c_one = iface.Constraint(Zero, name=f"tone_{j}", ub=1.0)
            constrs.append((c_one, {zp_var: 1.0, zm_var: 1.0}))

            c_gr = iface.Constraint(Zero, name=f"tgr_{j}", lb=-BOUND_NORM)
            constrs.append((c_gr, {g_var: 1.0, zm_var: -BIG_M}))
        else:
            c_lo = iface.Constraint(Zero, name=f"tlo_{j}", lb=max(0.0, float(lb[r_idx])))
            constrs.append((c_lo, {v_var: 1.0}))

    milp.add([c for c, _ in constrs])
    milp.update()
    for c, terms in constrs:
        c.set_linear_coefficients(terms)
    milp.objective = iface.Objective(Zero, direction="max")
    return milp, v_vars, zp_vars, zm_vars, g_vars


def _audit_milp_solution(vec, zp_vals, zm_vals, g_vals, tic_indices):
    """Verify binary integrality and thermodynamic sign consistency on cycling
    reactions, rejecting defective MIP solutions."""
    atol = 10.0 * MIN_FEASIBILITY
    for j, r_idx in enumerate(tic_indices):
        flux = float(vec[r_idx])
        zp = float(zp_vals[j])
        zm = float(zm_vals.get(j, 0.0))
        g = float(g_vals[j])
        if min(abs(zp), abs(1.0 - zp)) > 1e-4 or min(abs(zm), abs(1.0 - zm)) > 1e-4:
            return f"non-integral indicator on reaction index {r_idx}"
        on_f, on_r = zp >= 0.5, zm >= 0.5
        if on_f and on_r:
            return f"both forward and reverse indicators active on reaction index {r_idx}"
        if not on_f and not on_r and abs(flux) > atol:
            return f"inactive indicator carries flux {flux:.3g} on reaction index {r_idx}"
        if on_f and g > -1.0 + 1e-3:
            return f"forward indicator violates G <= -1 (G={g:.3g}) on reaction index {r_idx}"
        if on_r and g < 1.0 - 1e-3:
            return f"reverse indicator violates G >= 1 (G={g:.3g}) on reaction index {r_idx}"
    return None


def _solve_thermopt_subnetwork(sub_working, tic_ids, s_tic_csc, tol, get_direction,
                               solver_name, time_limit, max_time_limit):
    """Certify thermodynamically feasible directions on the stoichiometrically
    consistent subnetwork `sub_working`."""
    from cobra.util.array import create_stoichiometric_matrix
    from cobra.util.solver import solvers

    sub_ids = [r.id for r in sub_working.reactions]
    n_sub = len(sub_ids)
    if n_sub == 0:
        return set(), set()

    lb = np.array([float(r.lower_bound) for r in sub_working.reactions], dtype=float)
    ub = np.array([float(r.upper_bound) for r in sub_working.reactions], dtype=float)

    # Fast path when no reaction can cycle: stoichiometric consistency already
    # implies thermodynamic consistency.
    if not tic_ids or s_tic_csc is None:
        if not get_direction:
            return set(sub_ids), set()

    iface = solvers[solver_name]
    s_csr = create_stoichiometric_matrix(sub_working, array_type="dok").tocsr()
    rxn_pos = {rid: i for i, rid in enumerate(sub_ids)}
    tic_indices = [rxn_pos[rid] for rid in tic_ids]
    m_tic = len(tic_indices)
    has_loops = m_tic > 0 and s_tic_csc is not None

    lp, v_vars = _build_steady_state_lp(iface, s_csr, lb, ub, solver_name)
    g_lp, g_vars = (_build_gordan_lp(iface, s_tic_csc, solver_name) if has_loops else (None, []))

    def certify_loopless(vec):
        if not has_loops or g_lp is None:
            return True
        v_tic = vec[tic_indices]
        if np.all(np.abs(v_tic) <= 1e-9):
            return True
        for j in range(m_tic):
            gv = g_vars[j]
            val = float(v_tic[j])
            if val > 1e-9:
                gv.lb, gv.ub = -GORDAN_BOUND, -1.0
            elif val < -1e-9:
                gv.ub, gv.lb = GORDAN_BOUND, 1.0
            else:
                gv.lb, gv.ub = -GORDAN_BOUND, GORDAN_BOUND
        return g_lp.optimize() == OPTIMAL

    fwd_ok = np.zeros(n_sub, dtype=bool)
    rev_ok = np.zeros(n_sub, dtype=bool)
    fwd_inf = set()
    rev_inf = set()
    lp_cut = tol * (1.0 - 1e-6)
    inf_cut = max(0.0, tol - 2.0 * MIN_FEASIBILITY)

    def harvest(vec):
        fwd_ok[vec >= lp_cut] = True
        rev_ok[vec <= -lp_cut] = True

    # Phase 1a: Plain directional LP witnesses (harvesting loop-free vectors).
    # Keep a single "max" objective and flip only the active coefficient (+1 for
    # forward, -1 for reverse) so optlang updates O(1) entries per solve.
    lp.objective = iface.Objective(Zero, direction="max")
    prev_var = None

    def solve_extreme(idx, sign):
        nonlocal prev_var
        cur_var = v_vars[idx]
        coeffs = {cur_var: float(sign)}
        if prev_var is not None and prev_var is not cur_var:
            coeffs[prev_var] = 0.0
        lp.objective.set_linear_coefficients(coeffs)
        prev_var = cur_var
        return lp.optimize()

    unsettled = []
    for idx in range(n_sub):
        if ub[idx] >= tol and not fwd_ok[idx]:
            st = solve_extreme(idx, 1.0)
            if st == OPTIMAL:
                val_f = float(v_vars[idx].primal)
                if val_f >= lp_cut:
                    vec = np.array([float(v.primal) for v in v_vars], dtype=float)
                    if not has_loops or np.all(np.abs(vec[tic_indices]) <= 1e-9):
                        harvest(vec)
                    else:
                        unsettled.append((idx, 1, float(vec[idx])))
                elif val_f < inf_cut:
                    fwd_inf.add(idx)
            else:
                fwd_inf.add(idx)

        need_r = (lb[idx] <= -tol and not rev_ok[idx]) if get_direction else (
            lb[idx] <= -tol and not fwd_ok[idx] and not rev_ok[idx]
        )
        if need_r:
            st = solve_extreme(idx, -1.0)
            if st == OPTIMAL:
                val_r = float(v_vars[idx].primal)
                if val_r <= -lp_cut:
                    vec = np.array([float(v.primal) for v in v_vars], dtype=float)
                    if not has_loops or np.all(np.abs(vec[tic_indices]) <= 1e-9):
                        harvest(vec)
                    else:
                        unsettled.append((idx, -1, float(vec[idx])))
                elif val_r > -inf_cut:
                    rev_inf.add(idx)
            else:
                rev_inf.add(idx)

    if prev_var is not None:
        lp.objective.set_linear_coefficients({prev_var: 0.0})

    # Phase 1b: Minimize L1 cycle flux on unsettled LP witnesses + Gordan check.
    if has_loops and unsettled:
        t_vars = [
            iface.Variable(f"t_tic_{j}", lb=0.0, ub=max(abs(float(lb[r])), abs(float(ub[r])), 1.0))
            for j, r in enumerate(tic_indices)
        ]
        lp.add(t_vars)
        lp.update()
        t_constrs = []
        for j, r_idx in enumerate(tic_indices):
            c_pos = iface.Constraint(Zero, name=f"tp_{j}", lb=0.0)
            c_neg = iface.Constraint(Zero, name=f"tn_{j}", lb=0.0)
            t_constrs.append((c_pos, {t_vars[j]: 1.0, v_vars[r_idx]: -1.0}))
            t_constrs.append((c_neg, {t_vars[j]: 1.0, v_vars[r_idx]: 1.0}))
        lp.add([c for c, _ in t_constrs])
        lp.update()
        for c, terms in t_constrs:
            c.set_linear_coefficients(terms)
        lp.objective = iface.Objective(Zero, direction="min")
        lp.objective.set_linear_coefficients({tv: 1.0 for tv in t_vars})

        for idx, dir_sign, lp_ext in unsettled:
            if get_direction:
                if (dir_sign > 0 and fwd_ok[idx]) or (dir_sign < 0 and rev_ok[idx]):
                    continue
            elif fwd_ok[idx] or rev_ok[idx]:
                continue
            ext_abs = abs(lp_ext)
            mags = [max(tol * 1.05, ext_abs * (1.0 - 1e-5))]
            if ext_abs > 2.0 * tol:
                mags.append(tol * 1.05)
            for mag in mags:
                mag = min(mag, ext_abs * (1.0 - 1e-7))
                if dir_sign > 0:
                    v_vars[idx].lb = float(mag)
                else:
                    v_vars[idx].ub = float(-mag)
                try:
                    if lp.optimize() == OPTIMAL:
                        vec = np.array([float(v.primal) for v in v_vars], dtype=float)
                        if certify_loopless(vec):
                            harvest(vec)
                            break
                finally:
                    v_vars[idx].lb = float(lb[idx])
                    v_vars[idx].ub = float(ub[idx])

    # Collect remaining directions requiring exact sparse-cycle MILP proof.
    pending = []
    if get_direction:
        for i in range(n_sub):
            if ub[i] >= tol and not fwd_ok[i] and i not in fwd_inf:
                pending.append((i, 1))
            if lb[i] <= -tol and not rev_ok[i] and i not in rev_inf:
                pending.append((i, -1))
    else:
        for i in range(n_sub):
            if fwd_ok[i] or rev_ok[i]:
                continue
            if ub[i] >= tol and i not in fwd_inf:
                pending.append((i, 1))
            if lb[i] <= -tol and i not in rev_inf:
                pending.append((i, -1))

    # Phase 2: Exact sparse-cycle MILP endgame on remaining targets.
    if has_loops and pending:
        milp, mv_vars, zp_vars, zm_vars, mg_vars = _build_sparse_cycle_milp(
            iface, s_csr, lb, ub, tic_indices, s_tic_csc, solver_name, configured_threads()
        )
        tic_pos = {r_idx: j for j, r_idx in enumerate(tic_indices)}
        target_cut = max(0.0, tol - MIN_FEASIBILITY)
        opp_cut = max(target_cut, tol * (1.0 - 1e-6))
        current_limit = float(time_limit)

        while pending:
            _set_milp_timeout(milp, solver_name, current_limit)
            timed_out = []
            for idx, dir_sign in pending:
                if get_direction:
                    if (dir_sign > 0 and fwd_ok[idx]) or (dir_sign < 0 and rev_ok[idx]):
                        continue
                elif fwd_ok[idx] or rev_ok[idx]:
                    continue

                j_tic = tic_pos.get(idx)
                if dir_sign > 0:
                    mv_vars[idx].lb = max(float(lb[idx]), tol)
                    if j_tic is not None:
                        zp_vars[j_tic].lb = 1.0
                else:
                    mv_vars[idx].ub = min(float(ub[idx]), -tol)
                    if j_tic is not None and j_tic in zm_vars:
                        zm_vars[j_tic].lb = 1.0

                try:
                    st = milp.optimize()
                    has_incumbent = st in (OPTIMAL, FEASIBLE)
                    if not has_incumbent and solver_name == "gurobi":
                        has_incumbent = getattr(milp.problem, "SolCount", 0) > 0
                    if has_incumbent:
                        vec = np.array([float(v.primal) for v in mv_vars], dtype=float)
                        zp_vals = [float(z.primal) for z in zp_vars]
                        zm_vals = {j: float(z.primal) for j, z in zm_vars.items()}
                        g_vals = [float(g.primal) for g in mg_vars]
                        complaint = _audit_milp_solution(vec, zp_vals, zm_vals, g_vals, tic_indices)
                        if complaint is not None:
                            raise RuntimeError(
                                f"MILP solver ({solver_name}) returned a solution violating indicator "
                                f"constraints ({complaint}). Use Gurobi or CPLEX."
                            )
                        fwd_ok[vec >= opp_cut] = True
                        rev_ok[vec <= -opp_cut] = True
                        if dir_sign > 0 and vec[idx] >= target_cut:
                            fwd_ok[idx] = True
                        elif dir_sign < 0 and vec[idx] <= -target_cut:
                            rev_ok[idx] = True
                    elif st == "time_limit":
                        timed_out.append((idx, dir_sign))
                finally:
                    mv_vars[idx].lb = float(lb[idx])
                    mv_vars[idx].ub = float(ub[idx])
                    if j_tic is not None:
                        zp_vars[j_tic].lb = 0.0
                        if j_tic in zm_vars:
                            zm_vars[j_tic].lb = 0.0

            still_unsettled = [
                (idx, ds) for idx, ds in timed_out
                if (get_direction and ((ds > 0 and not fwd_ok[idx]) or (ds < 0 and not rev_ok[idx])))
                or (not get_direction and not fwd_ok[idx] and not rev_ok[idx])
            ]
            if not still_unsettled:
                break
            if current_limit < max_time_limit:
                current_limit = min(current_limit + TIME_LIMIT_STEP, max_time_limit)
                pending = still_unsettled
                continue
            raise RuntimeError(
                f"ThermOptCC hit the {max_time_limit:g}s time limit with {len(still_unsettled)} "
                "reaction direction(s) still unsettled."
            )

    consistent_fwd = {sub_ids[i] for i in np.flatnonzero(fwd_ok)}
    consistent_rev = {sub_ids[i] for i in np.flatnonzero(rev_ok)}
    return consistent_fwd, consistent_rev


def _reaction_row(rxn, rxn_to_mnx, reaction_types, **extra):
    return {
        "id": rxn.id,
        "metanetx_id": rxn_to_mnx.get(rxn.id),
        "name": rxn.name,
        "subsystem": subsystem_value(rxn),
        "type": reaction_types.get(rxn.id, ""),
        "compartments": sorted({m.compartment for m in rxn.metabolites if m.compartment}),
        "reaction_string": rxn.reaction,
        "lower_bound": safe_float(rxn.lower_bound),
        "upper_bound": safe_float(rxn.upper_bound),
        "gene_reaction_rule": getattr(rxn, "gene_reaction_rule", ""),
        **extra,
    }


def _original_verdict(rxn_id, flipped, consistent_fwd, consistent_rev, get_direction):
    """Map verdict from oriented working coordinates back to the user's SBML
    reaction orientation."""
    if not get_direction:
        return UNBLOCKED if (rxn_id in consistent_fwd or rxn_id in consistent_rev) else BLOCKED
    fo = rxn_id in consistent_fwd
    ro = rxn_id in consistent_rev
    if fo and ro:
        return REVERSIBLE
    if not fo and not ro:
        return BLOCKED
    if rxn_id in flipped:
        # In `working`, a reverse-only original reaction (lb < 0, ub <= 0) was
        # negated to run forward, so `fo=True` means Reverse in the user's model.
        return REVERSE if fo else FORWARD
    return FORWARD if fo else REVERSE


def compute_thermopt_report(model, tol=DEFAULT_TOL, get_direction=False, cycles_only=False):
    """Memoized per (model, tol, get_direction, cycles_only). Never mutates `model`."""
    tol = float(tol)
    get_direction = bool(get_direction)
    cycles_only = bool(cycles_only)
    return remember(
        model,
        ("thermopt_cc", tol, get_direction, cycles_only),
        lambda: _compute_thermopt_report(model, tol, get_direction, cycles_only),
        cache_if=not_error,
    )


def _compute_thermopt_report(model, tol, get_direction, cycles_only):
    if tol <= 0 or not math.isfinite(tol):
        return {"error": "Flux threshold (tol) must be a positive finite number."}

    t0 = time.perf_counter()
    available, milp_solver, msg = thermopt_availability()
    if not cycles_only and not available:
        return {"error": msg}

    working = model.copy()
    relaxed_forced = _relax_forced_bounds(working)
    flipped = _flip_reverse_only(working)
    _normalise_bounds(working)

    tic_ids, s_tic_csc = _cycle_stoichiometry(working, tol=tol, seed=0)
    tic_set = set(tic_ids)

    reaction_types = classify_reactions(model)
    _, _, _, rxn_to_mnx = detect_reaction_namespace_and_map(model)

    if cycles_only:
        elapsed = round(time.perf_counter() - t0, 2)
        cycle_rows = [
            _reaction_row(model.reactions.get_by_id(rid), rxn_to_mnx, reaction_types, verdict="In TIC")
            for rid in tic_ids
        ]
        existing = model.__dict__.setdefault("_gi_memo", {}).get("thermopt_latest")
        if not existing or existing.get("mode") != "full":
            model.__dict__["_gi_memo"]["thermopt_latest"] = {
                "mode": "cycles_only",
                "get_direction": False,
                "verdicts": {},
                "therm_blocked_ids": [],
                "tic_ids": tic_ids,
                "direction_restricted": {},
            }
        return {
            "mode": "cycles_only",
            "solver": model.solver.interface.__name__.split(".")[-1].replace("_interface", ""),
            "tol": safe_float(tol),
            "get_direction": False,
            "elapsed_seconds": elapsed,
            "relaxed_forced_bounds": relaxed_forced,
            "cycle_reactions": cycle_rows,
            "therm_blocked_reactions": [],
            "direction_restricted_reactions": [],
            "class_labels": THERMOPT_CLASS_LABELS,
            "note": (
                f"{len(cycle_rows)} reaction(s) can carry steady-state flux with all boundary exchanges closed "
                f"(SPECTRA cycle check, {elapsed}s) and therefore participate in internal thermodynamically "
                "infeasible cycles (TICs). Install Gurobi or CPLEX to run full ThermOptCC and test which "
                "reactions become thermodynamically blocked once TICs are forbidden."
            ),
        }

    # Full ThermOptCC (Gurobi or CPLEX)
    working.solver = milp_solver
    stoi_consistent = _consistent_ids(working, tol=tol, seed=0)

    if not stoi_consistent:
        consistent_fwd, consistent_rev = set(), set()
    else:
        sub_working = (
            _subset_model(working, stoi_consistent)
            if len(stoi_consistent) < len(working.reactions)
            else working
        )
        sub_tic_ids, sub_s_tic = _cycle_stoichiometry(sub_working, tol=tol, seed=0)
        consistent_fwd, consistent_rev = _solve_thermopt_subnetwork(
            sub_working,
            sub_tic_ids,
            sub_s_tic,
            tol=tol,
            get_direction=get_direction,
            solver_name=milp_solver,
            time_limit=INITIAL_TIME_LIMIT,
            max_time_limit=MAX_TIME_LIMIT,
        )

    elapsed = round(time.perf_counter() - t0, 2)
    verdicts = {
        rxn.id: _original_verdict(rxn.id, flipped, consistent_fwd, consistent_rev, get_direction)
        for rxn in model.reactions
    }

    # Thermodynamically blocked = stoichiometrically consistent, but Blocked once TICs are excluded.
    therm_blocked_rows = []
    for rxn in model.reactions:
        if rxn.id in stoi_consistent and verdicts[rxn.id] == BLOCKED:
            cls = "in_tic" if rxn.id in tic_set else "tic_dependent"
            therm_blocked_rows.append(
                _reaction_row(
                    rxn,
                    rxn_to_mnx,
                    reaction_types,
                    class_key=cls,
                    class_label=THERMOPT_CLASS_LABELS[cls],
                    verdict=BLOCKED,
                )
            )

    cycle_rows = [
        _reaction_row(
            model.reactions.get_by_id(rid),
            rxn_to_mnx,
            reaction_types,
            verdict=verdicts[rid],
        )
        for rid in tic_ids
    ]

    direction_restricted_rows = []
    if get_direction:
        for rxn in model.reactions:
            # Originally reversible under applied bounds, yet restricted to one direction thermodynamically.
            if rxn.lower_bound < -tol and rxn.upper_bound > tol and verdicts[rxn.id] in (FORWARD, REVERSE):
                direction_restricted_rows.append(
                    _reaction_row(
                        rxn,
                        rxn_to_mnx,
                        reaction_types,
                        feasible_direction=f"{verdicts[rxn.id]} only",
                        in_tic=rxn.id in tic_set,
                    )
                )

    # Also store a compact summary key so Reactions table & Pathway Tracer can read the latest run.
    summary = {
        "mode": "full",
        "get_direction": get_direction,
        "verdicts": verdicts,
        "therm_blocked_ids": [r["id"] for r in therm_blocked_rows],
        "tic_ids": tic_ids,
        "direction_restricted": {r["id"]: r["feasible_direction"] for r in direction_restricted_rows},
    }
    model.__dict__.setdefault("_gi_memo", {})["thermopt_latest"] = summary

    dir_clause = (
        f"; {len(direction_restricted_rows)} nominally reversible reaction(s) are restricted to a single "
        "thermodynamic direction"
        if get_direction else ""
    )
    relax_clause = (
        f" Forced flux bound(s) ({', '.join(relaxed_forced[:5])}{'…' if len(relaxed_forced) > 5 else ''}) "
        "were relaxed to include zero during consistency testing."
        if relaxed_forced else ""
    )
    return {
        "mode": "full",
        "solver": milp_solver,
        "tol": safe_float(tol),
        "get_direction": get_direction,
        "elapsed_seconds": elapsed,
        "relaxed_forced_bounds": relaxed_forced,
        "stoich_blocked_count": len(model.reactions) - len(stoi_consistent),
        "therm_blocked_count": len(therm_blocked_rows),
        "tic_reaction_count": len(cycle_rows),
        "verdicts": verdicts,
        "therm_blocked_reactions": therm_blocked_rows,
        "cycle_reactions": cycle_rows,
        "direction_restricted_reactions": direction_restricted_rows,
        "class_labels": THERMOPT_CLASS_LABELS,
        "note": (
            f"ThermOptCC ({milp_solver}, {elapsed}s): {len(therm_blocked_rows)} reaction(s) are stoichiometrically "
            f"consistent yet thermodynamically blocked once infeasible cycles are excluded, and {len(cycle_rows)} "
            f"reaction(s) participate in internal TICs{dir_clause}.{relax_clause}"
        ),
    }
