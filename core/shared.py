"""Model upload/caching and small generic helpers shared across sections."""
import math
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

from cobra.io import load_json_model, load_matlab_model, load_yaml_model, read_sbml_model
from cobra.util import linear_reaction_coefficients

ALLOWED = {".xml", ".sbml", ".json", ".yml", ".yaml", ".mat", ".gz", ".zip", ".bz2"}

# In-memory cache for uploaded models: model_id -> (model, last_touched_ts).
# Keeps a model available across requests (KO analysis, exchange debugging,
# pathway tracing, ...) without re-uploading, and evicts it after
# MODEL_TTL_SECONDS of inactivity so the cache doesn't grow unbounded.
MODEL_CACHE = None  # a ModelCache, defined below once the class exists
MODEL_TTL_SECONDS = 600  # 10 minutes

# The file exactly as uploaded, kept on disk next to the cached model:
# model_id -> path. MEMOTE is run on this (the cached model has the chosen
# diet applied, which would change MEMOTE's results). Removed when the model
# expires from MODEL_CACHE.
ORIGINAL_FILES = {}

# Callables(model_id) run when a cached model expires (e.g. cancel a running
# MEMOTE job). Modules register themselves here to avoid circular imports.
EXPIRY_HOOKS = []


def store_original_file(model_id, src_path):
    """Copy an uploaded model file into a private temp dir that outlives the
    request, and remember it under model_id. Returns the new path."""
    folder = Path(tempfile.mkdtemp(prefix="gem_inspector_orig_"))
    dest = folder / Path(src_path).name
    shutil.copy2(src_path, dest)
    ORIGINAL_FILES[model_id] = dest
    return dest


def drop_original_file(model_id):
    path = ORIGINAL_FILES.pop(model_id, None)
    if path is not None:
        shutil.rmtree(Path(path).parent, ignore_errors=True)


def _is_busy(model_id):
    """True while a registered module (MEMOTE) is still using this model."""
    for hook in BUSY_CHECKS:
        try:
            if hook(model_id):
                return True
        except Exception:
            pass
    return False


# Callables(model_id) -> bool; True keeps the model alive past its TTL.
BUSY_CHECKS = []


# --- Thread safety: one private copy of the model per running request ---------------------------------------------
# A cobra model owns a solver object (a C pointer in the case of GLPK) that every analysis changes temporarily
# (bounds, objective, added reactions), so two requests must never run on the same model object at the same moment.
# Instead of making requests wait for each other, each model keeps a small pool of working copies: a request that
# touches the model takes an idle copy (or makes a new one, up to MAX_REPLICAS) and hands it back when its response,
# including a streamed one, is finished. Requests on one model therefore run in parallel; only when every copy is busy
# does a further request wait. Copies share the per-model memo (core/memo.py), so an analysis computed on one copy is
# reused by all. The model that was uploaded is kept untouched as the template: copies are made from it, and
# background threads, which make their own copies, read it.
MAX_REPLICAS = max(1, int(os.environ.get("GEM_REPLICAS", "4") or 4))


class _Pool:
    def __init__(self, template):
        self.template = template
        self.idle = []
        self.made = 0                      # copies in existence (idle + leased)
        self.cond = threading.Condition()

    def lease(self):
        with self.cond:
            while True:
                if self.idle:
                    return self.idle.pop()
                if self.made < MAX_REPLICAS:
                    self.made += 1
                    break
                self.cond.wait()
        try:
            return self.template.copy()    # outside the lock: copying a large model takes seconds
        except BaseException:
            with self.cond:
                self.made -= 1
                self.cond.notify()
            raise

    def give_back(self, replica):
        with self.cond:
            self.idle.append(replica)
            self.cond.notify()


class ModelCache(dict):
    """model_id -> (model, last_touched). Inside a web request, reading an entry hands out that request's private
    working copy of the model (leased on first use, returned when the response has been sent). Anywhere else, for
    example in a background thread, it returns the template."""

    def __init__(self):
        super().__init__()
        self._pools = {}
        self._guard = threading.Lock()

    def __setitem__(self, model_id, entry):
        model, ts = entry
        with self._guard:
            pool = self._pools.get(model_id)
            if pool is None or pool.template is not model:
                model.__dict__.setdefault("_gi_memo", {})   # created before copying so that every copy shares it
                self._pools[model_id] = _Pool(model)
        super().__setitem__(model_id, entry)

    def touch(self, model_id):
        entry = dict.get(self, model_id)
        if entry is not None:
            dict.__setitem__(self, model_id, (entry[0], time.time()))

    def _lease_for_request(self, model_id, entry):
        try:
            from flask import g, has_request_context
            if not has_request_context():
                return entry
            leases = g.__dict__.setdefault("model_leases", {})
        except Exception:
            return entry
        pool = self._pools.get(model_id)
        if pool is None:
            return entry
        if model_id not in leases:
            leases[model_id] = (pool, pool.lease())
        return leases[model_id][1], entry[1]

    def __getitem__(self, model_id):
        return self._lease_for_request(model_id, dict.__getitem__(self, model_id))

    def get(self, model_id, default=None):
        entry = dict.get(self, model_id)
        return default if entry is None else self._lease_for_request(model_id, entry)

    def pop(self, model_id, *default):
        self._pools.pop(model_id, None)
        return dict.pop(self, model_id, *default)

    def __delitem__(self, model_id):
        self._pools.pop(model_id, None)
        dict.__delitem__(self, model_id)


MODEL_CACHE = ModelCache()


def _return_leases(leases):
    for pool, replica in list(leases.values()):
        pool.give_back(replica)
    leases.clear()


def install_model_serialisation(app):
    """Name kept for the call in app.py: returns each request's working copies to the pool when it is done."""
    from flask import g

    class _Release:
        """Wraps a streamed response so the copies stay leased until the last chunk has been sent."""
        def __init__(self, iterable, leases):
            self._it, self._leases = iterable, leases

        def __iter__(self):
            try:
                yield from self._it
            finally:
                _return_leases(self._leases)

        def close(self):
            try:
                if hasattr(self._it, "close"):
                    self._it.close()
            finally:
                _return_leases(self._leases)

    @app.after_request
    def _hand_over(response):
        leases = g.__dict__.get("model_leases")
        if leases and response.is_streamed:
            response.response = _Release(response.response, dict(leases))
            leases.clear()            # now owned by the stream
        return response

    @app.teardown_request
    def _release(exc):
        leases = g.__dict__.get("model_leases")
        if leases:
            _return_leases(leases)


def start_model_cache_cleanup():
    """Start the background thread that periodically evicts expired cached
    models. Call once, at app startup."""
    def cleanup_old_models():
        while True:
            time.sleep(300)  # check every 5 minutes
            try:
                _evict_expired()
            except Exception:  # one bad hook must not stop eviction for good
                pass

    def _evict_expired():
        now = time.time()
        expired = [mid for mid, (_, ts) in list(MODEL_CACHE.items()) if now - ts > MODEL_TTL_SECONDS]
        for mid in expired:
            if _is_busy(mid):
                continue  # a long MEMOTE run is still going
            MODEL_CACHE.pop(mid, None)
            for hook in EXPIRY_HOOKS:
                try:
                    hook(mid)
                except Exception:
                    pass
            drop_original_file(mid)

    thread = threading.Thread(target=cleanup_old_models, daemon=True)
    thread.start()
    return thread


def touch_model_cache(model_id):
    """Refresh a cached model's TTL so it survives while the user is still
    working with it (e.g. moving from KO analysis to exchange debugging)."""
    MODEL_CACHE.touch(model_id)


def safe_float(value):
    try:
        x = float(value)
        if math.isfinite(x):
            return x
    except (TypeError, ValueError):
        pass
    return None


def clean(value):
    """Recursively coerce a value into something JSON-serializable."""
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple, set)):
        return [clean(x) for x in value]
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    return str(value)


_SUBSYSTEM_KEYS = {"subsystem", "subsystems", "subsystem_name", "pathway", "pathways"}
_EMPTY_SUBSYSTEMS = {"", "[]", "{}", "none", "nan", "null", "na", "n/a", "unknown", "[none]", "['']", '[""]'}


def _subsystem_parts(value):
    """Flatten whatever a model stored (string, list, nested list, stringified list) into clean names."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        parts = []
        for item in value:
            parts.extend(_subsystem_parts(item))
        return parts
    if hasattr(value, "tolist") and not isinstance(value, str):    # numpy arrays from .mat files
        return _subsystem_parts(value.tolist())
    text = str(value).strip()
    if text.lower() in _EMPTY_SUBSYSTEMS:
        return []
    if text[:1] in "[(" and text[-1:] in "])":                      # a list that was stored as text
        inner = [t.strip(" '\"") for t in text[1:-1].split(",")]
        return [t for t in inner if t and t.lower() not in _EMPTY_SUBSYSTEMS]
    return [text]


def _group_subsystems(model):
    """reaction id -> names of the groups (SBML groups / pathways) it belongs to. Built once per model."""
    cached = getattr(model, "_gi_group_subsystems", None)
    if cached is not None and cached[0] == len(model.groups):
        return cached[1]
    mapping = {}
    for group in model.groups:
        name = (group.name or group.id or "").strip()
        if not name:
            continue
        for member in group.members:
            if hasattr(member, "metabolites"):                       # reactions only
                mapping.setdefault(member.id, []).append(name)
    try:
        model._gi_group_subsystems = (len(model.groups), mapping)
    except Exception:
        pass
    return mapping


def subsystem_value(reaction):
    """The reaction's subsystem(s) as one string. Looks in the subsystem field first, then notes and
    annotation entries (SUBSYSTEM, pathway ...), then the SBML groups the reaction belongs to."""
    parts = _subsystem_parts(getattr(reaction, "subsystem", None))
    if not parts:
        for source in (getattr(reaction, "notes", None), getattr(reaction, "annotation", None)):
            if isinstance(source, dict):
                for key, value in source.items():
                    if str(key).strip().lower().replace(" ", "_") in _SUBSYSTEM_KEYS:
                        parts.extend(_subsystem_parts(value))
            if parts:
                break
    if not parts and getattr(reaction, "model", None) is not None and getattr(reaction.model, "groups", None):
        parts = _group_subsystems(reaction.model).get(reaction.id, [])
    seen = []
    for p in parts:
        if p not in seen:
            seen.append(p)
    return "; ".join(seen)


def load_uploaded_model(path: Path):
    """Load an uploaded model file, picking the reader by extension.

    Uses explicit readers for local files rather than cobra.io.load_model,
    which is intended for remote repository identifiers.
    """
    suffixes = "".join(path.suffixes).lower()
    if suffixes.endswith(".json"):
        return load_json_model(str(path))
    if suffixes.endswith(".yml") or suffixes.endswith(".yaml"):
        return load_yaml_model(str(path))
    if suffixes.endswith(".mat"):
        return load_matlab_model(str(path))
    # SBML reader supports .gz/.zip/.bz2 when libSBML was built accordingly.
    return read_sbml_model(str(path))


def wt_solution(model):
    """FBA optimum under the model's own bounds, solved once per cached model."""
    from core.memo import remember
    return remember(model, "wt_solution", model.optimize)


def parsimonious_solution(model):
    """The growth optimum with the flux distribution of parsimonious FBA (smallest total flux among the optima).
    Plain FBA picks an arbitrary vertex among alternative optima, so a loop or an isoenzyme can carry any flux and a
    knockout that changes nothing can look as if it had rerouted the flux. The objective value is the growth rate,
    as with plain FBA. Falls back to the plain solution when pFBA cannot be solved."""
    fba = model.optimize()
    if fba.status != "optimal":
        return fba
    try:
        from cobra.flux_analysis import pfba
        from cobra.core.solution import Solution
        pf = pfba(model)
        return Solution(objective_value=fba.objective_value, status=fba.status, fluxes=pf.fluxes)
    except Exception:
        return fba


def wt_solution_parsimonious(model):
    """parsimonious_solution under the model's own bounds, solved once per cached model."""
    from core.memo import remember
    return remember(model, "wt_solution_pfba", lambda: parsimonious_solution(model))


def classify_reactions(model):
    """Classify every reaction once and return {reaction_id: type}.

    Building the exchange/demand/sink id sets a single time and classifying
    every reaction in one pass keeps this O(n); rebuilding those sets per
    reaction would make it O(n^2) for a model with n reactions.
    """
    exchange_ids = {r.id for r in model.exchanges}
    demand_ids = {r.id for r in model.demands}
    sink_ids = {r.id for r in model.sinks}

    types = {}
    for reaction in model.reactions:
        if reaction.id in exchange_ids:
            types[reaction.id] = "exchange"
        elif reaction.id in demand_ids:
            types[reaction.id] = "demand"
        elif reaction.id in sink_ids:
            types[reaction.id] = "sink"
        else:
            # Transport is inherently model-dependent; this heuristic flags
            # reactions whose metabolites span multiple compartments.
            compartments = {m.compartment for m in reaction.metabolites if m.compartment}
            types[reaction.id] = "transport" if len(compartments) > 1 else "internal"
    return types


def find_biomass_reaction(model):
    """Best-effort identification of the biomass reaction.

    The model's linear objective is almost always exactly the biomass
    reaction, so that's checked first (O(1) rather than scanning every
    reaction's id/name). Falls back to a name search over model.reactions
    (never model.exchanges -- a biomass reaction is essentially never an
    exchange) for models where the objective isn't set.
    """
    try:
        coefficients = linear_reaction_coefficients(model)
        if coefficients:
            return next(iter(coefficients)).id
    except Exception:
        pass

    for rxn in model.reactions:
        if "biomass" in rxn.id.lower() or "biomass" in (rxn.name or "").lower():
            return rxn.id
    return None


def annotation_items(entity):
    """The database cross-references stored in the model for a metabolite, reaction or gene, as "db:id" strings
    (for example "kegg.compound:C00031"). Includes the SBO term when the model has one."""
    items = []
    for key, value in sorted((getattr(entity, "annotation", None) or {}).items()):
        for v in (value if isinstance(value, (list, tuple, set)) else [value]):
            if v not in (None, ""):
                items.append(f"{key}:{v}")
    return items

