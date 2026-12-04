"""Annotation coverage per database: for metabolites, reactions and genes, how many carry at least one cross-reference
to each database the model uses (the model's own `.annotation` entries), and which carry none."""
from collections import defaultdict

from core.shared import safe_float


def _entity_report(entities, label):
    total = len(entities)
    per_db = defaultdict(lambda: {"count": 0, "refs": 0, "example": None})
    none = []
    for ent in entities:
        ann = getattr(ent, "annotation", None) or {}
        has_any = False
        for db, value in ann.items():
            vals = [v for v in (value if isinstance(value, (list, tuple, set)) else [value]) if v not in (None, "")]
            if not vals:
                continue
            has_any = True
            rec = per_db[db]
            rec["count"] += 1
            rec["refs"] += len(vals)
            if rec["example"] is None:
                rec["example"] = f"{ent.id}: {vals[0]}"
        if not has_any:
            none.append({"id": ent.id, "name": getattr(ent, "name", "") or ""})
    dbs = sorted(({"database": db, "count": r["count"], "refs": r["refs"], "example": r["example"],
                   "pct": safe_float(100.0 * r["count"] / total) if total else 0.0} for db, r in per_db.items()),
                 key=lambda d: (-d["count"], d["database"]))
    return {"label": label, "total": total, "annotated": total - len(none), "unannotated": len(none),
            "pct_annotated": safe_float(100.0 * (total - len(none)) / total) if total else None,
            "databases": dbs, "unannotated_entities": none}


def compute_annotation_coverage(model):
    return {
        "metabolites": _entity_report(list(model.metabolites), "Metabolites"),
        "reactions": _entity_report(list(model.reactions), "Reactions"),
        "genes": _entity_report(list(model.genes), "Genes"),
        "note": ("Counts are of entities with at least one cross-reference to the database, read from the model's own "
                 "annotation field (not from identifier matching). Compare against what you expect: for example "
                 "metabolites should carry ChEBI or KEGG, reactions KEGG, MetaCyc or EC."),
    }
