# CGMES Dynamics templates

The RDF parser owns the complete canonical CGMES class surface. The template catalog contains equation-owning device models and model components only. Intermediate association nodes, abstract bases, physical equipment classes, remote-signal records, lookup data, and proprietary parameter records stay in the parsed CGMES graph and do not get empty RMS templates.

Each retained template represents a standard dynamic equation block, whether its equations are already implemented or remain queued with a source-specific TODO. The catalog deliberately does not mirror the RDF class count: parser classes remain canonical and complete, while only dynamic blocks become templates. Standalone equation blocks are imported individually and associated/composed through their CGMES links. Existing RMS standard models remain untouched and are reused only where their equations apply.

The equation modules live under `Templates/Rms/international_standards/` in their physical model-family subfolders. The CGMES package retains only the importer-facing registry, crosswalk, and RDF conversion surface. During conversion, equation-bearing objects become VeraGrid `RmsModelTemplate` records, receive parsed scalar values, and retain the associated physical device. Data-only and intermediate objects remain available in the CGMES graph and are skipped by template construction. Imported per-block templates are stored in `MultiCircuit.rms_models`; connected blocks are composed through their RDF associations. RDF multiplicity and class/property names remain literal in the parser.

The verified RMS equation reuse crosswalk is in `model_mapping.py` and is
annotated on built templates by the CGMES dispatcher. It covers the CGMES
wrappers that directly reuse RMS equation modules; all other CGMES equations
remain in this package unless a model-specific topology and parameter audit
proves a safe adapter. Matching names alone are not treated as equivalence.
