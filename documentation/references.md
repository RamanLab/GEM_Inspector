# References

The works below are grouped by what they support in the tool. Where a method is implemented, the page that describes it is named.

## Constraint-based modelling and its software

* Orth JD, Thiele I, Palsson BØ (2010). What is flux balance analysis? *Nature Biotechnology* 28:245–248. [doi:10.1038/nbt.1614](https://doi.org/10.1038/nbt.1614)
* Ebrahim A, Lerman JA, Palsson BO, Hyduke DR (2013). COBRApy: COnstraints-Based Reconstruction and Analysis for Python. *BMC Systems Biology* 7:74. (Model loading, FBA, FVA, deletions and the solver interface.)
* Heirendt L, et al. (2019). Creation and analysis of biochemical constraint-based models using the COBRA Toolbox v.3.0. *Nature Protocols* 14:639–702.
* Mahadevan R, Schilling CH (2003). The effects of alternate optimal solutions in constraint-based genome-scale metabolic models. *Metabolic Engineering* 5:264–276. [doi:10.1016/j.ymben.2003.09.002](https://doi.org/10.1016/j.ymben.2003.09.002) (Flux variability analysis.)
* Gudmundsson S, Thiele I (2010). Computationally efficient flux variability analysis. *BMC Bioinformatics* 11:489. [doi:10.1186/1471-2105-11-489](https://doi.org/10.1186/1471-2105-11-489)
* Lewis NE, et al. (2010). Omic data from evolved *E. coli* are consistent with computed optimal growth from genome-scale models. *Molecular Systems Biology* 6:390. [doi:10.1038/msb.2010.47](https://doi.org/10.1038/msb.2010.47) (Parsimonious FBA.)
* Thiele I, Palsson BØ (2010). A protocol for generating a high-quality genome-scale metabolic reconstruction. *Nature Protocols* 5:93–121.
* Orth JD, et al. (2011). A comprehensive genome-scale reconstruction of *Escherichia coli* metabolism, 2011. *Molecular Systems Biology* 7:535. [doi:10.1038/msb.2011.65](https://doi.org/10.1038/msb.2011.65) (iJO1366, the model used for the screenshots and benchmarks.)
* Monk JM, et al. (2017). iML1515, a knowledgebase that computes *Escherichia coli* traits. *Nature Biotechnology* 35:904–908. [doi:10.1038/nbt.3956](https://doi.org/10.1038/nbt.3956)

## Model quality, consistency and gap analysis

* Kumar VS, Dasika MS, Maranas CD (2007). Optimization based automated curation of metabolic reconstructions. *BMC Bioinformatics* 8:212. [doi:10.1186/1471-2105-8-212](https://doi.org/10.1186/1471-2105-8-212) (GapFind and GapFill: dead-end metabolites; see [Network gaps](methods/network-gaps.md).)
* S PK, Sridhar S, Alsmadi N, Mahadevan R, Bhatt NP (2026). Generalist method to reconstruct metabolic networks from multi-omics data at large-scale. *bioRxiv*. [doi:10.64898/2026.04.02.716249](https://doi.org/10.64898/2026.04.02.716249) (SPECTRA; the consistency check `spectra_cc` used for blocked reactions, available as a [cobrapy contribution](https://github.com/opencobra/cobrapy/pull/1495) and as a [Python port](https://github.com/bisect-group/spectra-cobra).)
* ThermOptCobra: thermodynamically optimal construction and analysis of metabolic networks for reliable phenotype predictions. *iScience* (2025). [Article](https://www.cell.com/iscience/fulltext/S2589-0042(25)01266-0) (ThermOptCC, thermodynamically blocked reactions and feasible directions.)
* Fritzemeier CJ, Hartleb D, Szappanos B, Papp B, Lercher MJ (2017). Erroneous energy-generating cycles in published genome scale metabolic networks: identification and removal. *PLoS Computational Biology* 13:e1005494. [doi:10.1371/journal.pcbi.1005494](https://doi.org/10.1371/journal.pcbi.1005494) ([Energy-generating cycles](methods/growth-and-cycles.md#energy-generating-cycles).)
* Lieven C, Beber ME, Olivier BG, et al. (2020). MEMOTE for standardized genome-scale metabolic model testing. *Nature Biotechnology* 38:272–276. [doi:10.1038/s41587-020-0446-y](https://doi.org/10.1038/s41587-020-0446-y)
* Raman K, Kratochvíl M, Olivier BG, König M, et al. (2024). FROG analysis ensures the reproducibility of genome scale metabolic models. *bioRxiv*. [doi:10.1101/2024.09.24.614797](https://doi.org/10.1101/2024.09.24.614797)
* Moyer DC, Reimertz J, Segrè D, Fuxman Bass JI (2025). MACAW: a method for semi-automatic detection of errors in genome-scale metabolic models. *Genome Biology* 26. [doi:10.1186/s13059-025-03533-6](https://doi.org/10.1186/s13059-025-03533-6)
* Martyushenko N, Almaas E (2019). ModelExplorer: software for visual inspection and inconsistency correction of genome-scale metabolic reconstructions. *BMC Bioinformatics* 20:56.
* Wang H, et al. (2018). RAVEN 2.0: a versatile toolbox for metabolic network reconstruction and a case study on *Streptomyces coelicolor*. *PLoS Computational Biology* 14:e1006541.

## Growth conditions

* Bochner BR, Gadzinski P, Panomitros E (2001). Phenotype MicroArrays for high-throughput phenotypic testing and assay of gene function. *Genome Research* 11:1246–1255. (Design of the single-source and carbon × nitrogen screens and of the comparison with a plate; see [Growth conditions](methods/growth-and-cycles.md#nutrient-source-screens).)

## Identifiers, databases and namespaces

* Moretti S, et al. (2021). MetaNetX/MNXref: unified namespace for metabolites and biochemical reactions in the context of metabolic models. *Nucleic Acids Research* 49:D570–D574. (Identifier translation, annotation coverage and model comparison.)
* Norsigian CJ, et al. (2020). BiGG Models 2020: multi-strain genome-scale models and expansion across the phylogenetic tree. *Nucleic Acids Research* 48:D402–D406.
* King ZA, et al. (2016). BiGG Models: a platform for integrating, standardizing and sharing genome-scale models. *Nucleic Acids Research* 44:D515–D522. [doi:10.1093/nar/gkv1049](https://doi.org/10.1093/nar/gkv1049)
* Seaver SMD, et al. (2021). The ModelSEED Biochemistry Database for the integration of metabolic annotations and the reconstruction, comparison and analysis of metabolic models for plants, fungi and microbes. *Nucleic Acids Research* 49:D575–D588. [doi:10.1093/nar/gkaa746](https://doi.org/10.1093/nar/gkaa746)
* Noronha A, et al. (2019). The Virtual Metabolic Human database: integrating human and gut microbiome metabolism with nutrition and disease. *Nucleic Acids Research* 47:D614–D624. [doi:10.1093/nar/gky992](https://doi.org/10.1093/nar/gky992)
* Kanehisa M, Furumichi M, Sato Y, Kawashima M, Ishiguro-Watanabe M (2023). KEGG for taxonomy-based analysis of pathways and genomes. *Nucleic Acids Research* 51:D587–D592. [doi:10.1093/nar/gkac963](https://doi.org/10.1093/nar/gkac963)
* Caspi R, et al. (2020). The MetaCyc database of metabolic pathways and enzymes and the BioCyc collection of pathway/genome databases. *Nucleic Acids Research* 48:D445–D453. [doi:10.1093/nar/gkz862](https://doi.org/10.1093/nar/gkz862)
* Hastings J, et al. (2016). ChEBI in 2016: improved services and an expanding collection of metabolites. *Nucleic Acids Research* 44:D1214–D1219. [doi:10.1093/nar/gkv1031](https://doi.org/10.1093/nar/gkv1031)

## Visualisation

* Franz M, et al. (2016). Cytoscape.js: a graph theory library for visualisation and analysis. *Bioinformatics* 32:309–311. (Pathway tracer, subsystem view and exchange maps.)
* King ZA, et al. (2015). Escher: a web application for building, sharing, and embedding data-rich visualizations of biological pathways. *PLoS Computational Biology* 11:e1004321.

## Software dependencies

COBRApy, optlang, GLPK, SciPy (HiGHS), python-libsbml, Flask, gunicorn, openpyxl, Cytoscape.js. Optional: Gurobi, CPLEX, MEMOTE. Each is used under its own licence; see the project's `requirements` files for the exact versions.
