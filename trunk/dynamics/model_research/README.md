# Dynamic-model implementation research

This folder records the evidence used to expand native RMS models and reviewed
DYR import bindings. Work resumed on 2026-10-21 from **55 reviewed bindings**.
Current coverage is **193/445 reviewed source bindings**, **one documented
PSS1A-to-IEEEST parameter projection**, **251 pending identifiers** and **182
native catalogue entries**. The projection is tracked separately because
PSS/E provides no direct PSS1A DYR record.
A downloaded specification, a native template and an activated import binding
are three different completion states.

- [Detailed continuation handoff](HANDOFF.md): user requirements, architecture, exact current checkpoint, validation, Git state and AC6C/AC6C2 research to resume.
- [Implementation plan](IMPLEMENTATION_PLAN.md): ordered model batches, affected code and evidence required to promote source bindings.
- [Two-stage brushless excitation](TWO_STAGE_BRUSHLESS_EXCITATION.md): AC6C/AC6C2 equations, source release and limiter distinctions.
- [Complete coverage ledger](MODEL_COVERAGE.csv): all 445 source identifiers and live per-profile schema/binding status.
- [Rational filter controls](RATIONAL_FILTER_CONTROLS.md): IVOST electrical-power damping, IVOGO load balance and distinct stage limiting.
- [Parallel-channel excitation](PARALLEL_CHANNEL_EXCITATION.md): bounded output-tracking compensators, active channel selection and moving field capability.
- [PID brushless excitation](PID_BRUSHLESS_EXCITATION.md): independent PID/amplifier stops, rotating winding and loaded commutation initialization.
- [Filtered cascaded PI excitation](FILTERED_COMPOUND_PI_EXCITATION.md): distinct ST4C bridge feedback, supply choices and takeover gates.
- [Exciter families](EXCITERS.md): PID rotating excitation and distinct additive/multiplicative compound-source structures.
- [Cascaded/PID hydraulic families](HYDRAULIC_GOVERNORS.md): six direct/legacy bindings, feedback selection, curve inversion and power bases.
- [Deadband governor family](DEADBAND_GOVERNORS.md): eight direct/legacy bindings and corrected nonlinear hydraulic equations.
- [Priorities](PRIORITIES.md): impact-based implementation order and its rationale.
- [Sources](SOURCES.md): downloaded papers/specifications, exact URLs, retrieval
  times, byte counts and SHA-256 hashes.
- [Progress](PROGRESS.md): actual work, checks and unresolved questions.
- [Stabilizers](STABILIZERS.md): equations, switches and version decisions.
- [Renewable controls](RENEWABLES.md): generator/electrical/plant control chain.
- [Delayed engine governors](DELAYED_ENGINE_GOVERNORS.md): transport history, physical droop signals, torque/power distinction and release-owned deadband contracts.
- [Governors](GOVERNORS.md): thermal governor and load-control requirements.
- [Legacy wrappers](LEGACY_WRAPPERS.md): release-owned allocation contracts, source preservation and cross-compound references.
- [GGOV1 review](GGOV1.md): tracked PI equations, finite slew bounds, source profiles and scope.

The supplied model-library PDFs remain under
[PSSE docs](../../File_formats_docs/PSSE%20docs/). They establish source record
layouts for 33.10 and 35.2. Public specifications establish physical equations
and provide independent checks. Later specifications are not silently applied
to earlier source formats. A website update date is not a model revision date.
Downloaded research references and their SHA-256 hashes are listed in
[SOURCES.md](SOURCES.md).

Native model docstrings describe physics, signals, units, states, limits and
initialization. Source-specific identifiers, release differences and research
attribution belong in this folder and the IO documentation. Original document
notices remain in all downloaded PDFs. No third-party implementation code is
copied into native models.

The complete inventory and current import coverage remain in
[PSSE_FILE_FORMATS.md](../../../src/VeraGridEngine/IO/raw/PSSE_FILE_FORMATS.md).

Regenerate the executable coverage ledger with
`.venv/bin/python trunk/dynamics/model_research/update_coverage.py` from the
repository root; add `--check` to verify it against current bindings and schemas.
An existing native catalogue entry does not promote a pending import binding.
