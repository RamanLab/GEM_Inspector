"""Plain-language reading of a MEMOTE result: what each failed check means and what to do about it here.

MEMOTE does the testing and scoring; this module only adds explanations and pointers, looked up by test
name. It is applied when a finished result is served (overview/memote_jobs.py), so editing the text needs
no new MEMOTE run. Checks without an entry get the generic text built from MEMOTE's own summary.
Each entry: (what it means, what to do, tab key, tab label).
"""

_ANN = ("annotation", "ID namespaces & annotation")
_GAPS = ("gaps", "Network Gaps & Audits")
_RXN = ("reactions", "Reactions")
_MET = ("metabolites", "Metabolites")
_OBJ = ("objective", "Objective")
_PREC = ("precursors", "Biomass Precursors")
_BAL = ("balance", "Reaction Balance")
_EXC = ("exchanges", "Exchange essentiality")
_GEN = ("genes", "Genes")

GUIDE = {
    "test_gene_product_annotation_presence": ("Genes carry no database cross-references, so they cannot be matched to other resources.",
        "Add gene annotations (e.g. NCBI, UniProt) in your source model.", _GEN),
    "test_metabolite_annotation_overview": ("Few metabolites are linked to chemical databases (BiGG, ChEBI, KEGG, MetaNetX ...).",
        "Open the annotation tab to see which namespace the ids use and download the full ID mapping to add the missing cross-references.", _ANN),
    "test_reaction_annotation_overview": ("Few reactions are linked to reaction databases.",
        "Use the annotation tab's ID mapping download to get database ids for every reaction.", _ANN),
    "test_gene_product_annotation_overview": ("Few genes are linked to gene databases.", "Add gene cross-references in your source model.", _GEN),
    "test_metabolite_annotation_wrong_ids": ("Some metabolite annotations do not follow the database's id format, so they will not resolve.",
        "Check the annotation tab and correct the malformed ids.", _ANN),
    "test_reaction_annotation_wrong_ids": ("Some reaction annotations do not follow the database's id format.", "Check the annotation tab.", _ANN),
    "test_gene_product_annotation_wrong_ids": ("Some gene annotations do not follow the database's id format.", "Check the gene annotations in your source model.", _GEN),
    "test_gene_protein_reaction_rule_presence": ("Reactions without a gene rule cannot be used for gene deletions or expression data.",
        "Filter the Reactions table with GPR: none, and add rules for the enzymatic ones (non-enzymatic reactions can stay empty).", _RXN),
    "test_transport_reaction_gpr_presence": ("Some transport reactions have no gene rule.", "Filter the Reactions table by type transport and GPR: none.", _RXN),
    "test_protein_complex_presence": ("Enzyme complexes (genes joined by AND) are present, which is expected; shown for information.", "Nothing to fix.", _GEN),
    "test_find_reversible_oxygen_reactions": ("Reactions with oxygen that can run in both directions are often thermodynamically wrong.",
        "Open the Reactions table, find the listed reactions and set the direction from the literature or a thermodynamic database.", _RXN),
    "test_biomass_consistency": ("The biomass coefficients do not add up to 1 g per gDW, so growth rates are not on a proper per-hour scale.",
        "Open the Objective tab, check the biomass coefficients and the GAM, and rescale if needed.", _OBJ),
    "test_biomass_precursors_default_production": ("Some biomass components cannot be made in the model's current medium.",
        "Use Biomass Precursors to see which cannot be produced and trace why; the cause is usually a missing uptake or a gap upstream.", _PREC),
    "test_biomass_precursors_open_production": ("Some biomass components cannot be made even with every nutrient available.",
        "These are true network gaps. Check Biomass Precursors, then Network Gaps for the blocked reactions that lead to them.", _PREC),
    "test_fast_growth_default": ("The predicted growth rate is unrealistically high.",
        "Check the uptake bounds in the Uptake & secretion tab and the biomass reaction; one very open uptake is the usual cause.", ("uptake", "Uptake & secretion")),
    "test_essential_precursors_not_in_biomass": ("Metabolites every cell must make (e.g. cofactors) are missing from the biomass reaction.",
        "Open the Objective tab and compare the biomass reaction with the literature for your organism.", _OBJ),
    "test_find_stoichiometrically_balanced_cycles": ("Loops of reactions that can carry flux without any nutrient, which can give impossible energy or growth.",
        "Look for the reactions in the Reactions table and fix their reversibility or bounds.", _RXN),
    "test_find_metabolites_not_produced_with_open_bounds": ("Some metabolites can never be produced even with all nutrients available.",
        "Open Network Gaps & Audits: dead ends and blocked reactions show where a reaction or transporter is missing.", _GAPS),
    "test_find_metabolites_not_consumed_with_open_bounds": ("Some metabolites can never be consumed.", "Open Network Gaps & Audits to see the dead ends.", _GAPS),
    "test_find_deadends": ("Dead-end metabolites are produced but never consumed (or the reverse), which blocks the reactions around them.",
        "Open Network Gaps & Audits and work through the dead ends.", _GAPS),
    "test_find_orphans": ("Metabolites that take part in no reaction.", "Delete them, or add the reactions they belong to.", _MET),
    "test_find_disconnected": ("Metabolites cut off from the rest of the network.", "Open Network Gaps & Audits.", _GAPS),
    "test_blocked_reactions": ("Reactions that can never carry flux.", "Run FVA (Reactions table) and open Network Gaps & Audits for the blocked list.", _GAPS),
    "test_find_reactions_unbounded_flux_default_condition": ("Some reactions have no upper limit and can carry unlimited flux.",
        "Filter the Reactions table by bounds and cap them to a realistic value.", _RXN),
    "test_reaction_mass_balance": ("Reactions whose atoms do not balance.", "Open Reaction Balance to see them and fix the stoichiometry or formulas.", _BAL),
    "test_reaction_charge_balance": ("Reactions whose charge does not balance.", "Open Reaction Balance; wrong charges or a missing H+ are the usual causes.", _BAL),
    "test_metabolites_formula_presence": ("Metabolites without a chemical formula cannot be mass-balanced.", "Add formulas; the annotation tab's mapping download lists reference formulas.", _MET),
    "test_metabolites_charge_presence": ("Metabolites without a charge cannot be charge-balanced.", "Add charges.", _MET),
    "test_stoichiometric_consistency": ("The stoichiometric matrix is inconsistent, so mass is created or lost somewhere.", "Open Reaction Balance and fix unbalanced reactions first.", _BAL),
    "test_unconserved_metabolites": ("Metabolites that cannot be mass-conserved by any set of weights.", "Open Reaction Balance.", _BAL),
    "test_inconsistent_min_stoichiometry": ("A smallest set of reactions whose stoichiometry is inconsistent.", "Open Reaction Balance and fix the listed reactions.", _BAL),
    "test_detect_energy_generating_cycles": ("Cycles that make ATP, NADH etc. out of nothing.", "Open the Reactions table and fix the reversibility of the reactions in the cycle.", _RXN),
    "test_find_duplicate_reactions": ("Reactions with identical stoichiometry.", "Remove or merge the duplicates in your source model.", _RXN),
    "test_find_duplicate_metabolites_in_compartments": ("The same metabolite appears twice in one compartment.", "Merge the duplicates in your source model.", _MET),
    "test_fbc_presence": ("The SBML file does not use the FBC package, which MEMOTE expects for constraint-based models.",
        "Save the model as SBML level 3 with FBC (only relevant when the model came from a JSON/MAT file).", None),
    "test_sbml_level": ("SBML is not level 3 version 1 or higher.", "Export again as SBML level 3.", None),
}
_SBO = ("SBO terms (a controlled vocabulary describing what each entity is) are missing.",
        "Optional but recommended for sharing: add SBO terms in your source model. Low priority.", None)
for _name in ("test_metabolite_sbo_presence", "test_reaction_sbo_presence", "test_gene_sbo_presence", "test_metabolic_reaction_specific_sbo_presence",
              "test_transport_reaction_specific_sbo_presence", "test_metabolite_specific_sbo_presence", "test_gene_specific_sbo_presence",
              "test_exchange_specific_sbo_presence", "test_demand_specific_sbo_presence", "test_sink_specific_sbo_presence", "test_biomass_specific_sbo_presence"):
    GUIDE[_name] = _SBO


def advice_for(test):
    """{"explain", "fix", "tab", "tab_label"} for one summarised test dict (see memote_worker._summarise_case)."""
    entry = GUIDE.get(test["name"])
    if entry:
        what, fix, tab = entry
    else:
        what, fix, tab = (test.get("summary") or test.get("title") or "A MEMOTE check failed."), "See the MEMOTE report for the affected items.", None
    return {"explain": what, "fix": fix, "tab": tab[0] if tab else None, "tab_label": tab[1] if tab else None}


def annotate(result):
    """Add `advice` to every issue and `todo`: the issues grouped by the tab that fixes them, biggest score impact first."""
    issues = [t for t in result["tests"].values() if t["status"] == "issue"]
    groups = {}
    for t in issues:
        t["advice"] = advice_for(t)
        a = t["advice"]
        if a["fix"] == "Nothing to fix.":      # shown for information only; not a to-do
            continue
        g = groups.setdefault(a["tab"], {"tab": a["tab"], "tab_label": a["tab_label"], "impact": 0.0, "items": []})
        g["impact"] += t["impact"]
        g["items"].append({"test": t["name"], "title": t["title"], "fix": a["fix"], "count": t["data_count"]})
    todo = sorted(groups.values(), key=lambda g: (g["tab"] is None, -g["impact"]))   # things fixable here first
    for g in todo:
        g["impact"] = round(g["impact"], 3)
        g["items"].sort(key=lambda i: -(result["tests"][i["test"]]["impact"]))
    result["todo"] = todo
    return result
