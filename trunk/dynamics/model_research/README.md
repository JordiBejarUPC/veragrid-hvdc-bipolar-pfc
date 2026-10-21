# Dynamic-model implementation research

This folder records the evidence used to expand native RMS models and reviewed
DYR import bindings. Work resumed on 2026-10-21 from **55 reviewed bindings**.
Current coverage is **65 reviewed bindings** and **125 native catalogue entries**.
A downloaded specification, a native template and an activated import binding
are three different completion states.

- [Priorities](PRIORITIES.md): impact-based implementation order and its rationale.
- [Sources](SOURCES.md): downloaded papers/specifications, exact URLs, retrieval
  times, byte counts and SHA-256 hashes.
- [Progress](PROGRESS.md): actual work, checks and unresolved questions.
- [Stabilizers](STABILIZERS.md): equations, switches and version decisions.
- [Renewable controls](RENEWABLES.md): generator/electrical/plant control chain.
- [Governors](GOVERNORS.md): thermal governor and load-control requirements.
- [Legacy wrappers](LEGACY_WRAPPERS.md): release-owned allocation contracts, source preservation and cross-compound references.
- [GGOV1 review](GGOV1.md): tracked PI equations, finite slew bounds, source profiles and scope.

The supplied model-library PDFs remain under
[PSSE docs](../../File_formats_docs/PSSE%20docs/). They establish source record
layouts for 33.10 and 35.2. Public specifications establish physical equations
and provide independent checks. Later specifications are not silently applied
to earlier source formats. A website update date is not a model revision date.

Native model docstrings describe physics, signals, units, states, limits and
initialization. Source-specific identifiers, release differences and research
attribution belong in this folder and the IO documentation. Original document
notices remain in all downloaded PDFs. No third-party implementation code is
copied into native models.

The complete inventory and current import coverage remain in
[PSSE_FILE_FORMATS.md](../../../src/VeraGridEngine/IO/raw/PSSE_FILE_FORMATS.md).
