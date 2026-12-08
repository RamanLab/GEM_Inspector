"""Routes for the on-request Diagnostics & Comparative Analyses tabs:
Minimal Medium, Network Gaps, Demand & Sink Audit, and FROG Report. None of
these ever permanently change the cached model.
"""
from flask import Blueprint, Response, jsonify, request

from core.shared import EXPIRY_HOOKS, MODEL_CACHE, touch_model_cache
from diagnostics.balance import compute_balance_report
from diagnostics.balance_audit import audit_unbalanced_reactions
from diagnostics.balance_audit_export import build_audit_xlsx
from diagnostics.biomass_precursors import compute_biomass_precursor_report
from diagnostics.demand_sink import compute_demand_sink_audit
from diagnostics.frog import stream_frog_report
from diagnostics.minimal_medium import compute_minimal_medium_report
from diagnostics.model_checks import compute_energy_cycles, compute_model_checks, compute_source_matrix, compute_source_screen
from diagnostics.why_blocked import explain_blocked
from diagnostics.network_gaps import compute_blocked_report, compute_dead_end_report, compute_network_gaps_report
from diagnostics.thermopt_cc import compute_thermopt_report

diagnostics_bp = Blueprint("diagnostics", __name__)

# model_id -> the last balance audit, kept so its Excel file can be downloaded.
BALANCE_AUDITS = {}
EXPIRY_HOOKS.append(lambda model_id: BALANCE_AUDITS.pop(model_id, None))


@diagnostics_bp.post("/api/minimal-medium")
def api_minimal_medium():
    """On-request report for the Minimal Medium tab: the smallest nutrient
    set sustaining a user-chosen fraction of the model's own maximum growth
    rate. Independent of the diet chosen at upload time, and never changes
    the cached model (see compute_minimal_medium_report)."""
    data = request.json
    if not data:
        return jsonify({"error": "No data provided"}), 400

    model_id = data.get("model_id")
    if not model_id or model_id not in MODEL_CACHE:
        return jsonify({"error": "Model not found or expired. Please re-run the initial analysis."}), 404

    try:
        growth_cutoff_fraction = float(data.get("growth_cutoff_fraction", 1.0))
    except (TypeError, ValueError):
        growth_cutoff_fraction = 1.0

    touch_model_cache(model_id)
    model, _ = MODEL_CACHE[model_id]

    try:
        report = compute_minimal_medium_report(model, growth_cutoff_fraction, bool(data.get("minimize_components")))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    if "error" in report:
        return jsonify({"status": "error", **report}), 400
    return jsonify({"status": "success", **report})


def _cached_model(data):
    """(model, None) for the request's model id, or (None, error response)."""
    model_id = (data or {}).get("model_id")
    if not model_id or model_id not in MODEL_CACHE:
        return None, (jsonify({"error": "Model not found or expired. Please re-run the initial analysis."}), 404)
    touch_model_cache(model_id)
    return MODEL_CACHE[model_id][0], None


def _report_response(compute):
    """Run a report function and turn its result (or error) into a JSON response."""
    try:
        report = compute()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    if "error" in report:
        return jsonify({"status": "error", **report}), 400
    return jsonify({"status": "success", **report})


@diagnostics_bp.post("/api/dead-end-metabolites")
def api_dead_end_metabolites():
    """Network Gaps step 1: dead-end metabolites by GapFind. Needs no other analysis."""
    model, error = _cached_model(request.json)
    return error or _report_response(lambda: compute_dead_end_report(model))


@diagnostics_bp.post("/api/blocked-reactions")
def api_blocked_reactions():
    """Network Gaps step 2: blocked reactions (spectra_cc), split into
    dead-end-linked and not. Needs no other analysis (it computes the dead ends
    it links to when they are not there yet)."""
    model, error = _cached_model(request.json)
    return error or _report_response(lambda: compute_blocked_report(model))


@diagnostics_bp.post("/api/network-gaps")
def api_network_gaps():
    """Both Network Gaps steps in one response (used by the report)."""
    model, error = _cached_model(request.json)
    return error or _report_response(lambda: compute_network_gaps_report(model))


@diagnostics_bp.post("/api/thermopt-cc")
def api_thermopt_cc():
    """On-request thermodynamic consistency and TIC audit (ThermOptCC) in the
    Network Gaps tab. `get_direction` defaults to False; `cycles_only` runs the
    pure-LP SPECTRA cycle check on any solver."""
    body = request.json or {}
    model, error = _cached_model(body)
    if error:
        return error
    try:
        tol = float(body.get("tol", 1e-4))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid flux threshold (tol)."}), 400
    get_direction = str(body.get("get_direction", "false")).strip().lower() in ("1", "true", "yes")
    cycles_only = str(body.get("cycles_only", "false")).strip().lower() in ("1", "true", "yes")
    return _report_response(
        lambda: compute_thermopt_report(model, tol=tol, get_direction=get_direction, cycles_only=cycles_only)
    )


@diagnostics_bp.post("/api/demand-sink-audit")
def api_demand_sink_audit():
    """On-request report for the Demand & Sink Audit section: every demand
    and sink reaction's metabolite, bounds, WT usage, and knockout
    essentiality. Independent of every other tab; never permanently changes
    the cached model (see compute_demand_sink_audit)."""
    data = request.json
    if not data:
        return jsonify({"error": "No data provided"}), 400

    model_id = data.get("model_id")
    if not model_id or model_id not in MODEL_CACHE:
        return jsonify({"error": "Model not found or expired. Please re-run the initial analysis."}), 404

    touch_model_cache(model_id)
    model, _ = MODEL_CACHE[model_id]

    try:
        report = compute_demand_sink_audit(model)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    if "error" in report:
        return jsonify({"status": "error", **report}), 400
    return jsonify({"status": "success", **report})


@diagnostics_bp.get("/api/frog-report/<model_id>")
def api_frog_report(model_id):
    """Stream the FROG report (see stream_frog_report) for an already-cached
    model. GET + EventSource, same pattern as /api/analyze-ko. Query args:
    fva_fraction (default 1.0), include_fva/include_reaction_deletions/
    include_gene_deletions (each "0"/"false"/"no" to skip, default on)."""
    if model_id not in MODEL_CACHE:
        return jsonify({"error": "Model not found or expired"}), 404

    model, _ = MODEL_CACHE[model_id]

    def parse_bool(name, default=True):
        raw = request.args.get(name)
        if raw is None:
            return default
        return raw.strip().lower() not in ("0", "false", "no", "")

    try:
        fva_fraction = float(request.args.get("fva_fraction", 1.0))
    except (TypeError, ValueError):
        fva_fraction = 1.0
    include_fva = parse_bool("include_fva", True)
    include_reaction_deletions = parse_bool("include_reaction_deletions", True)
    include_gene_deletions = parse_bool("include_gene_deletions", True)

    def generate():
        try:
            for line in stream_frog_report(
                model, fva_fraction, include_fva, include_reaction_deletions, include_gene_deletions
            ):
                yield line
        finally:
            touch_model_cache(model_id)

    return Response(generate(), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
    })


def _cached_model_from_request():
    data = request.json or {}
    model_id = data.get("model_id")
    if not model_id or model_id not in MODEL_CACHE:
        return None, (jsonify({"error": "Model not found or expired. Please re-run the initial analysis."}), 404)
    touch_model_cache(model_id)
    return MODEL_CACHE[model_id][0], None


@diagnostics_bp.post("/api/balance-diagnostics")
def api_balance_diagnostics():
    """Which reactions are mass/charge-unbalanced (or can't be checked), and why."""
    model, err = _cached_model_from_request()
    if err:
        return err
    try:
        return jsonify({"status": "success", **compute_balance_report(model)})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@diagnostics_bp.post("/api/biomass-precursors")
def api_biomass_precursors():
    """Can each biomass precursor be produced on its own? (see diagnostics/biomass_precursors.py)"""
    model, err = _cached_model_from_request()
    if err:
        return err
    try:
        report = compute_biomass_precursor_report(model)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    if "error" in report:
        return jsonify({"status": "error", **report}), 400
    return jsonify({"status": "success", **report})


@diagnostics_bp.post("/api/balance-audit")
def api_balance_audit():
    """Why each unbalanced reaction doesn't balance, with verified fix
    suggestions and the metabolites' MetaNetX / database mapping."""
    data = request.json or {}
    model_id = data.get("model_id")
    if not model_id or model_id not in MODEL_CACHE:
        return jsonify({"error": "Model not found or expired. Please re-run the initial analysis."}), 404
    touch_model_cache(model_id)
    model, _ = MODEL_CACHE[model_id]
    try:
        report = audit_unbalanced_reactions(model, include_unknown=bool(data.get("include_unknown", True)))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    BALANCE_AUDITS[model_id] = report
    return jsonify({"status": "success", **report})


@diagnostics_bp.get("/api/balance-audit/<model_id>/report")
def api_balance_audit_report(model_id):
    """Excel workbook of the last balance audit of this model."""
    report = BALANCE_AUDITS.get(model_id)
    if report is None:
        return jsonify({"error": "No balance audit found for this model. Run the audit first."}), 404
    touch_model_cache(model_id)
    return Response(build_audit_xlsx(report),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="unbalanced_reaction_audit.xlsx"'})


@diagnostics_bp.post("/api/energy-cycles")
def api_energy_cycles():
    """Energy-generating cycle test (all exchanges closed; works on a copy of the model)."""
    model, error = _cached_model(request.json)
    return error or _report_response(lambda: compute_energy_cycles(model))


@diagnostics_bp.post("/api/source-screen")
def api_source_screen():
    """Growth on each carbon (element "C") or nitrogen ("N") source taken alone, rest of the medium unchanged."""
    data = request.json or {}
    model, error = _cached_model(data)
    if error:
        return error
    try:
        uptake = float(data.get("uptake", 10.0))
    except (TypeError, ValueError):
        uptake = 10.0
    return _report_response(lambda: compute_source_screen(model, str(data.get("element", "C")).upper(), uptake))


@diagnostics_bp.post("/api/source-matrix")
def api_source_matrix():
    """Growth for every carbon source x nitrogen source pair (a Biolog-style grid), other nutrients as in the medium."""
    data = request.json or {}
    model, error = _cached_model(data)
    if error:
        return error
    try:
        uptake = float(data.get("uptake", 10.0))
    except (TypeError, ValueError):
        uptake = 10.0
    return _report_response(lambda: compute_source_matrix(model, uptake))


@diagnostics_bp.post("/api/model-checks")
def api_model_checks():
    """Duplicate reactions, reactions without a gene rule, orphan metabolites, unused genes (no solver)."""
    model, error = _cached_model(request.json)
    return error or _report_response(lambda: compute_model_checks(model))


@diagnostics_bp.post("/api/why-blocked")
def api_why_blocked():
    """Why one reaction is blocked: the metabolites around it that cannot be supplied or removed."""
    data = request.json or {}
    model, error = _cached_model(data)
    return error or _report_response(lambda: explain_blocked(model, data.get("reaction_id", "")))

