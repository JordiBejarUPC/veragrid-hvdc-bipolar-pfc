# ANDES

## Evidence-based professional assessment

ANDES documentation covers power flow, transient stability, symbolic model
processing, dynamic models, case conversion, examples, and a Python/CLI
workflow. That supports a credible assessment for open dynamic-analysis
research.

The same evidence does not establish commercial-grade model completeness,
full node-breaker support, or an integrated engineering GUI. Sources:
[official manual](https://docs.andes.app/) and
[official repository](https://github.com/CURENT/andes).

- **Class:** Python power-system dynamic simulation and modeling package.
- **Scope:** Power flow, transient stability, dynamic models, optimization integrations, and case conversion.
- **Architecture:** Component/model abstractions, symbolic preprocessing, numerical drivers, and Python/CLI
  workflows.
- **Strengths:** Python-native dynamics and integrated steady-state-to-dynamic workflow.
- **Cautions:** Dynamic model completeness and solver behavior must be pinned to a release.
- **Official docs:** [Documentation](https://docs.andes.app/) · [Repository](https://github.com/CURENT/andes)

## Documented feature inventory

AC power flow; transient stability; differential-algebraic equation models; synchronous machines; exciters;
  governors; power-system stabilizers; loads; FACTS and HVDC-related models; renewable/inverter models;
  events;
  numerical integration; symbolic preprocessing; MATPOWER and PSSE data interfaces; pandapower interface;
  plotting/reporting; test cases; command-line and Python APIs.

## Feature-by-feature implementation critique

- **AC power flow — Moderate research capability.** The model and solver pipeline are explicit, but initialization
  and model configuration require specialist knowledge.
- **Transient stability — Moderate scope, moderate workflow maturity.** DAE-based studies are supported, while the
  documented evidence is stronger for research use than turnkey operations.
- **DAE models — Moderate mathematical foundation.** Symbolic model generation is powerful, but model errors and
  initialization failures require users to understand the internal formulation.
- **Synchronous machines — Moderate documented model family.** Coverage is useful, but model parameter validity and
  cross-tool equivalence must be checked case by case.
- **Exciters, governors, and stabilizers — Moderate classical controls.** Explicit models are valuable, but broad
  names do not prove identical equations, limiters, or initialization to commercial tools.
- **FACTS and HVDC models — Partial.** The inventory establishes model coverage, not a unified nonlinear
  converter-network solve or full control compatibility across all algorithms.
- **Renewable and inverter models — Useful but model-dependent.** Quality depends on the exact device class,
  initialization, and supported solver path.
- **Events — Moderate DAE-study primitive.** Events are meaningful for dynamics, but event ordering and failure
  diagnostics remain important user concerns.
- **Numerical integration — Moderate configurable foundation.** Solver choice is explicit, though tolerances and
  stiffness behavior require expert configuration.
- **Symbolic preprocessing — Moderate extensibility.** It reduces repetitive model coding, but increases the
  conceptual gap between user declarations and numerical failures.
- **Data interfaces — Useful interoperability.** Parsing lowers migration cost, but conversion is not semantic
  or numerical equivalence.
- **Plotting, reporting, test cases, CLI, and Python API — Moderate research workflow.** These improve usability,
  but do not replace an integrated engineering study manager.

Source: [official repository](https://github.com/CURENT/andes).

## Source-claim audit

- **Source-confirmed:** Python model classes, symbolic preprocessing, power-flow and continuation workflows,
  dynamic models, data interfaces, tests, and Python/command-line entry points are present in the repository.
- **Narrower than the inventory wording:** FACTS, HVDC, and inverter coverage is device/model specific; source
  presence does not establish one joint converter-control solver.
- **Not source-confirmed:** Commercial-software numerical validation, complete topology processing, and a
  first-class engineering GUI.
[Audited source repository](https://github.com/CURENT/andes)

## Documentation quality

**Good.** The official manual includes installation, tutorials, model references, examples, API material, and
  generated documentation, although dynamic-model coverage is release-sensitive.

## Comparison with commercial software

**No verified commercial benchmark found.** ANDES supports PSS/E-oriented data/model workflows and common test
  cases, but the reviewed official docs do not establish simulation or test-result agreement against PSS/E and
  PowerFactory.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Islanding, line/generator/load trips, breaker operations, and topology
  processing for simulation are documented; broad network reduction is not a primary feature.
- **Node-breaker:** Limited. The manual states that only BUS_BREAKER topology is supported; it is not a full
  node-breaker/CIM workflow.

## User experience valuation

- **Coding/API: Moderate for Python researchers, mediocre for production guarantees.** Component models and
  symbolic preprocessing are coherent, but dynamic configuration and model coverage require specialist
  knowledge.
- **GUI: None as a first-class engineering GUI.** Users work through Python, files, and generated plots.

## Critical feature review

## Architecture and implementation-quality critique

ANDES has a coherent Python model and symbolic-to-numerical pipeline, which is a sound research architecture.
The model-generation layer, device classes, and solver backends are explicit, but users still need to understand
symbolic variables, model configuration, and initialization. The evidence supports good extensibility, not the
same turnkey guarantees as a complete engineering application.
[Official repository](https://github.com/CURENT/andes)

- **Power flow:** Useful initialization and static analysis; model coverage must be checked against the chosen
  case.
- **Transient stability:** Valuable open dynamic workflow; model-library breadth and parameter quality matter
  more than API breadth.
- **Symbolic preprocessing:** Can improve model construction/performance; adds a compiler-like layer that
  complicates debugging.
- **Events and breaker operations:** Useful for disturbances; BUS_BREAKER-only support limits substation
  topology fidelity.
- **PSSE/pandapower interfaces:** Moderate migration value; imported data is not automatically semantically
  equivalent.
- **Python/CLI workflow:** Easy automation; Python convenience does not guarantee solver robustness.

## Bottom-line assessment

**Promising open dynamic-analysis tool, not a commercial-suite replacement.** ANDES offers meaningful
  Python-native transient-stability capability, but topology fidelity, model breadth, GUI absence, and
  validation depth should be scored below mature commercial RMS products.

ANDES does not publish equivalent solver-by-control coverage for all listed controls; the control assessment is
  recorded in this dossier’s power-flow feature review.

## True nonlinear AC/DC hybrid capability

- **Status:** Partial/unclear, not full-credit.
- **Nonlinear coupled AC/DC PF:** AC PF and dynamic models are documented; a full static hybrid AC/DC Newton
  solve with converter/DC-network equations and a joint Jacobian is not clearly documented.
- **Converters/DC grid:** Converter and HVDC-related models may participate in dynamic studies, but that is
  not proof of a coupled static hybrid PF.
- **Joint nonlinear AC/DC OPF:** Not documented as a complete core capability.
- **Critique:** Do not count AC plus HVDC/dynamic model names as the requested nonlinear AC/DC PF/OPF.
