# Annotation and translation

Models built by different groups use different identifier systems, which makes comparison and integration difficult. This module detects what a model uses, shows how completely it is annotated, and translates between systems. It has two groups of tabs: *Identifiers* and *Translation*.

## Identifiers: ID namespaces and annotation

The tab is arranged so that the most useful things are visible without scrolling.

![ID namespaces and annotation tab](../assets/annotation.png)
*The Identifiers tab: the download bar at the top, annotation coverage per database, and the expanded list of identifiers that did not map to MetaNetX.*


1. **Download all ID mappings** is at the top. One click gives every metabolite and reaction of the model with its MetaNetX identifier and its identifiers in BiGG, VMH, ModelSEED, KEGG and MetaCyc (several identifiers for one compound separated by semicolons) as TSV files or both in one ZIP. Metabolites are matched without their compartment tag. If MetaNetX's `chem_prop.tsv` is in the data folder, its reference name, formula and charge are added for comparison.
2. **Annotation coverage per database** follows. For metabolites, reactions and genes separately it shows how many carry at least one cross-reference, and for each database the model uses (KEGG, ChEBI, BiGG, MetaCyc, EC, SBO and so on) how many entities carry an identifier from it, as a bar and a percentage. The counts are read from the model's own `annotation` field, not inferred by matching identifiers, so they tell you what the model file actually contains. Compare them with what you expect: metabolites should usually carry ChEBI or KEGG, reactions KEGG, MetaCyc or EC numbers. A button downloads the entities that carry no cross-reference at all.
3. **Identifiers that did not map to MetaNetX** is shown as a red, collapsed error bar with the count (for example "14 identifiers did not map to MetaNetX — 9 metabolites, 5 reactions"). Clicking it opens a short explanation and the complete list of unmatched identifiers, with the detected model namespace and, where a metabolite has the same name as one that did map, a hint that it probably comes from another namespace. MetaNetX (MNXref; Moretti et al., 2021) is the reference that lets identifiers from BiGG, ModelSEED, KEGG, MetaCyc and other namespaces be resolved to the same chemical or reaction entity. An identifier with no match cannot be cross-linked, so it silently breaks model comparison, gap-filling against reference databases and merging with other reconstructions. Unmatched identifiers usually indicate mixed namespaces, deprecated or laboratory-specific names, or typos, and should be renamed to the model's dominant convention or annotated explicitly. The same rows are highlighted red in the Metabolites and Reactions tables. When everything maps, a green note says so instead.
4. **ID namespace and compartment convention** is a second collapsed section with the detected namespace of metabolites and reactions, an example identifier, the fraction of identifiers that matched, and the compartment convention. The result is also used by the comparison and report features to decide whether two models can be matched by identifier directly.

## Translation via MetaNetX

Identifiers of any supported namespace are mapped through the MetaNetX cross-reference tables (`chem_xref`, `reac_xref`) to MetaNetX, BiGG, VMH, ModelSEED, KEGG or MetaCyc. Each entity is reported as mapped, ambiguous, or without a mapping, and the translated model can be downloaded.

## SEED to VMH

A dedicated route converts ModelSEED-namespace models to VMH identifiers with the translation tables in the `data/` folder. Entities are reported as mapped, as errors (the table is ambiguous or the new identifier would collide with an existing one) or as unmapped. The translated model, in SBML and JSON, and the report are downloaded as one archive.
