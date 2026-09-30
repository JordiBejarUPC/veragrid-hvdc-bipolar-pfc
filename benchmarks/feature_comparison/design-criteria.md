# Design and implementation-quality criteria

This subject evaluates software architecture independently from feature count. A project can expose many
algorithms and still have an unsafe or under-engineered implementation design.

## Evidence standard

Every valuation must distinguish three evidence classes:

- **Documented design:** The project explicitly describes the architecture, data model, state model, or API.
- **Source implementation:** The source code demonstrates the claimed boundary, ownership, or algorithm.
- **Validation evidence:** Tests, references, reproducible examples, or numerical comparisons support the claim.

Documentation alone can establish intended design, but not implementation correctness. Source inspection can
establish what is implemented, but not broad numerical reliability. Tests and independent comparisons provide
stronger evidence, but their scope must be stated.

## Design dimensions

### Domain model

Assess whether network and device concepts have explicit types, relationships, units, constraints, and lifecycle
rules. Penalize positional arrays, unvalidated dictionaries, stringly typed properties, and hidden conventions
when they are the primary user-facing model.

### Input ownership and result ownership

Assess whether simulations preserve the original inputs and return results with clear provenance. A design that
writes solver results into the input model creates problems for reproducibility, scenario comparison, caching,
parallel execution, and debugging.

### Numerical boundary

Assess whether user-facing objects are separated from solver-ready arrays or matrices through an explicit,
inspectable compilation or preparation step. The boundary should preserve mappings, units, topology, and error
context. A hidden conversion layer is a risk; no conversion layer can be worse when object traversal enters the
numerical kernel.

### Simulation orchestration

Assess whether a study is represented by an explicit analysis object, job, or function contract with declared
inputs, options, outputs, and failure states. Separate orchestration is valuable only when it reduces ambiguity
and preserves a coherent user workflow; extra processes, formats, and languages are implementation costs unless
the user-facing contract justifies them.

### Time-series and scenario design

Assess whether snapshots, profiles, scenario branches, investment periods, and results are first-class concepts.
The design should make it possible to run multiple cases without overwriting inputs or confusing results from
different time steps.

### Topology and references

Assess whether device relationships use stable object references or validated identifiers, and whether topology
changes preserve references and result mappings. Numerical bus indices are acceptable inside a compiled kernel;
they are weak as the primary user data model when users must maintain them manually.

### Numerical guarantees and failure behavior

Assess convergence reporting, infeasibility diagnostics, unit validation, limits handling, singularity handling,
and consistency checks. A solver call that returns arrays without a precise status contract is not a strong
engineering interface.

### Extensibility and compatibility

Assess whether adding a device, formulation, solver, or result type follows a documented extension point. Penalize
copy-paste model additions, global mutable registries, implicit plugin discovery, and version-sensitive schemas.

### Testing and validation

Assess test coverage by behavior, not test count. Strong evidence includes analytical cases, cross-solver or
cross-tool comparisons, failure-path tests, serialization tests, topology cases, and tests for repeated or
parallel execution.

### Coding and GUI experience

The coding valuation covers discoverability, type and unit safety, explicit state, error messages, composability,
and reproducibility. The GUI valuation covers model editing, topology visibility, study configuration, result
navigation, scenario management, and traceability. A plotting library or notebook is not an engineering GUI.

## Valuation scale

The ratings are calibrated against the complete integrated engineering standard represented by the local
reference implementation: explicit domain and numerical models, complete topology processing, integrated
nonlinear AC/DC equations where claimed, inspectable controls, result ownership, GUI/API coherence, and
validation evidence. A narrower tool can be excellent within its own research niche, but it must not receive
“Good” for a feature merely because the feature name exists.

- **Excellent:** Explicit model and result ownership, inspectable numerical boundary, strong failure contracts,
  broad validation evidence, and low-friction workflows.
- **Good:** Meets the complete engineering standard across the relevant feature, architecture, failure handling,
  and validation dimensions. “Useful,” “well documented,” or “strong for research” is not sufficient.
- **Moderate:** Sound and useful within a narrower formulation or workflow, but materially below the complete
  engineering standard.
- **Mediocre:** Useful algorithms, but hidden state, weak guarantees, fragmented workflows, or limited validation.
- **Poor:** The user must manually coordinate indices, state, files, conversions, and failure interpretation.
- **Unknown:** The required source or documentation evidence is unavailable or identifies no single project.

The dossier verdict must explain which dimensions drive the rating. Feature breadth must never compensate for
unsafe state ownership, unclear numerical semantics, or absent validation evidence.
