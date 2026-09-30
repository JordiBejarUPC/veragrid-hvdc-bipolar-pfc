# MATPOWER

## Evidence-based professional assessment

MATPOWER is documented as a MATLAB/Octave package for steady-state simulation
and optimization, with separate manuals for MATPOWER, MP-Opt-Model, MIPS, and
MOST. That supports a strong assessment for transparent PF/OPF research, not
a claim of a complete operational application.

The case format, function references, how-to guides, and benchmark cases support
reproducibility. The documented workflow is API/manual based rather than an
integrated engineering GUI. Sources: [official documentation](https://matpower.org/doc/)
and [official repository](https://github.com/MATPOWER/matpower).

- **Class:** MATLAB/Octave steady-state simulation and optimization package.
- **Scope:** AC/DC power flow, continuation power flow, OPF, and scheduling through MOST.
- **Architecture:** Matrix case format with procedural APIs; companion packages include MP-Opt-Model and MIPS.
- **Strengths:** Mature benchmark cases, readable research code, strong transmission PF/OPF baseline.
- **Cautions:** Not a native distribution, EMT, or dynamic simulator; solver backend affects OPF results.
- **Official docs:** [Documentation](https://matpower.org/doc/) ·
  [Repository](https://github.com/MATPOWER/matpower)

## Documented feature inventory

Power flow (AC/DC), continuation power flow, OPF (AC/DC and extensions), optimal transmission switching,
  generalized scheduling through MOST, flexible MP-Opt-Model formulation, MIPS interior-point NLP,
  user-defined
  elements/constraints/costs, three-phase PF guide, MATPOWER case format, test framework, benchmark cases,
  MATLAB/Octave API, and function/reference manuals.

## Feature-by-feature implementation critique

- **AC power flow — Moderate numerical research implementation.** The case format and solver functions are
  transparent, but positional arrays and caller-managed state weaken application safety.
- **DC power flow — Moderate approximation.** It is fast and inspectable, but it omits voltage magnitude and
  reactive-power physics and must not be treated as a nonlinear solution.
- **Continuation power flow — Moderate specialist capability.** The formulation is useful for voltage-collapse
  studies, but setup and interpretation remain script-driven.
- **AC OPF — Moderate research formulation.** Nonlinear optimization is exposed, but convergence and local-solution
  behavior require user diagnostics rather than a turnkey study contract.
- **DC OPF — Moderate and mature.** The linear formulation is easy to inspect and benchmark, but inherits DC-model
  limitations.
- **Optimal transmission switching — Useful research feature.** The combinatorial formulation is valuable, but
  scalability, solver configuration, and topology-result interpretation remain user responsibilities.
- **MOST scheduling — Broad but specialized.** It adds temporal scheduling capability, although the separate
  toolbox workflow increases configuration and integration burden.
- **MP-Opt-Model — Moderate formulation abstraction.** It supports reusable mathematical models, but is an
  optimization framework rather than a domain-safe grid model.
- **MIPS NLP solver — Useful included backend.** Its availability improves reproducibility, but it should not be
  interpreted as equivalent to commercial nonlinear solvers in robustness or performance.
- **User-defined elements, constraints, and costs — Moderate extensibility.** The extension points are explicit,
  but custom code can bypass physical validation and result-provenance guarantees.
- **Three-phase power flow — Limited evidence.** The guide establishes a feature direction, but not the same
  integrated, mature workflow as the core balanced transmission solvers.
- **Case format — Transparent but weakly protected.** It is easy to inspect and exchange, but arrays and indices
  permit invalid or semantically inconsistent states.
- **Test framework and benchmark cases — Moderate validation foundation.** Regression tests and cases support
  reproducibility, but do not prove commercial-equivalent coverage for every extension.
- **MATLAB/Octave API and manuals — Moderate documentation for specialists.** Function-level transparency is high,
  while discoverability and error guidance are weaker than a typed application API.

Sources: [official documentation](https://matpower.org/doc/) and
[official repository](https://github.com/MATPOWER/matpower).

## Source-claim audit

- **Source-confirmed:** AC/DC PF, AC/DC OPF, continuation PF, MOST, MP-Opt-Model, MIPS, user extensions,
  three-phase modules, and regression tests are present in the repository’s `lib`, `most`, `mips`, and `mptest`
  trees.
- **Narrower than the inventory wording:** Three-phase support is implemented as dedicated modules and should
  not be read as proof of parity with the balanced transmission workflow.
- **Not source-confirmed:** Commercial-software numerical validation, complete topology processing, and a
  commercial-style GUI were not found in the audited repository.
[Audited source repository](https://github.com/MATPOWER/matpower)

## Documentation quality

**Good.** Official HTML documentation, user/developer/reference manuals, package manuals, how-to guides,
  technical notes, release notes, and generated function references are available.

## Comparison with commercial software

**No verified commercial benchmark found.** MATPOWER uses common academic cases and is widely used as a
  research baseline, but the reviewed official documentation does not establish simulation or test-result
  agreement against PSS/E or DIgSILENT PowerFactory.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Bus/branch status, internal indexing, islands, and optimal transmission
  switching are supported; a general substation reduction engine is not a core documented feature.
- **Node-breaker:** No native documented node-breaker/ConnectivityNode model. The normal case is bus/branch.

## User experience valuation

- **Coding/API: Moderate for researchers, mediocre for applications.** The matrix case format and direct functions
  are transparent and easy to modify, but weakly typed data and MATLAB/Octave conventions provide few
  structural guarantees.
- **GUI: Poor/none in the core.** The normal workflow is command-line/script based; users build their own
  visualization and application layer.

## Critical feature review

## Architecture and implementation-quality critique

MATPOWER’s case-struct-and-function design is transparent and effective for research, but it is a weak
domain model for large applications. Results and inputs share the case structure, so provenance, repeated
scenarios, and safe parallel execution are caller responsibilities. The numerical routines are mature and
well tested, but structural guarantees are limited by MATLAB arrays and positional indices.
[Official repository](https://github.com/MATPOWER/matpower)

- **AC/DC PF and CPF:** Moderate, transparent research implementations; limited device/detail scope compared
  with commercial suites.
- **AC/DC OPF:** Mature and extensible, but convergence/local optima and solver choice remain the user’s
  problem.
- **MOST scheduling:** Useful steady-state scheduling framework; not a full market/UC/production-cost platform
  without substantial modeling work.
- **MP-Opt-Model/MIPS:** Moderate abstraction and included solver; external solver performance and licensing can
  dominate results.
- **Custom elements/constraints:** Moderate research extensibility, but custom code shifts correctness and
  validation burden to the user.
- **Cases and tests:** Moderate benchmark ecosystem; standard cases are not proof of industrial model fidelity.

## Bottom-line assessment

**Strong research reference; weak turnkey engineering product.** MATPOWER is one of the best transparent
  baselines for transmission PF/OPF algorithms. Its matrix data, MATLAB/Octave dependency, limited GUI, and
  user-owned model validation make it a poor substitute for PSS/E or PowerFactory as an integrated engineering
  environment.

## True nonlinear AC/DC hybrid capability

- **Status:** No.
- **Nonlinear coupled AC/DC PF:** AC and DC formulations exist, but not a documented integrated physical AC/DC
  grid solve with converter equations and one coupled Jacobian.
- **Converters/DC grid:** Not a full native hybrid AC/DC converter-network model.
- **Joint nonlinear AC/DC OPF:** No documented native capability.
- **Critique:** Calling MATPOWER “AC/DC” normally means separate AC and linearized DC study formulations, not
  the physical hybrid AC/DC problem defined here.

MATPOWER does not publish an equivalent converter/control-by-algorithm table; the control assessment is recorded
  in this dossier’s power-flow feature review.
