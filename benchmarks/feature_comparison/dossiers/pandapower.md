# pandapower

## Evidence-based professional assessment

pandapower documents a pandas-table network model, multiple PF backends,
OPF/state-estimation/short-circuit modules, converters, diagnostics, and
element-level validation against commercial software. That supports a strong
assessment for scripted static and distribution studies, but not whole-suite
equivalence.

The same documentation lists backend restrictions, conversion paths, and known
OPF/PF limitations. The evidence-based conclusion is “useful but easy to
over-credit.” Sources: [validation page](https://www.pandapower.org/about/),
[PF docs](https://pandapower.readthedocs.io/en/latest/powerflow/ac.html), and
[OPF docs](https://pandapower.readthedocs.io/en/latest/opf.html).

- **Class:** Python network modeling, analysis, and optimization framework; BSD licensed.
- **Scope:** Power flow, OPF, state estimation, short circuit, topology, and time series.
- **Architecture:** `pandapowerNet` stores element and result tables; documented power flow converts to a
  PYPOWER case and maps results back.
- **Strengths:** Engineering-oriented data model, broad workflows, strong Python automation fit.
- **Cautions:** Internal engine choice affects performance and feature coverage.
- **Official docs:** [Documentation](https://pandapower.readthedocs.io/en/latest/) · [Project
  site](https://www.pandapower.org/)

## Documented feature inventory

Element-table network model; balanced and three-phase power flow; DC and AC power flow; OPF; state estimation;
  short-circuit calculation; topology searches; network reduction;
time series; controllers; protection-related utilities; parameter standard types; plotting; diagnostic tools;
  MATPOWER/PYPOWER, PowerFactory, CGMES/CIM, UCTE, JAO, and OpenDSS converters;
  lightsim2grid and power-grid-model backends; benchmark networks; pandas/NumPy/SciPy Python API.

## Feature-by-feature implementation critique

- **Element-table model — Moderate ergonomics, weak guarantees.** Named tables are easy to inspect, but mutable
  columns and implicit conventions permit invalid states.
- **Balanced AC power flow — Mediocre relative to the complete standard.** Newton, Iwamoto Newton, BFSW, Gauss-Seidel,
  fast-decoupled, and HELMpy paths are documented, but they do not have equal ownership or integration. The Iwamoto
  multiplier is a compact native helper in the PYPOWER-derived path; HELM is delegated to external HELMpy.
- **Three-phase power flow — Useful specialized feature.** It expands distribution scope, but does not imply
  complete topology processing or universal controller parity.
- **DC power flow — Mediocre approximation.** Fast and useful for screening, but it omits nonlinear voltage and
  reactive behavior.
- **OPF — Moderate to good.** It is useful for common studies, but formulation and backend restrictions make
  numerical semantics less uniform than the high-level API suggests.
- **State estimation — Useful applied feature.** Quality depends strongly on measurement models, initialization,
  bad-data handling, and network observability.
- **Short-circuit calculation — Moderate specialist workflow.** It is valuable for standard studies, but should not
  be confused with a full dynamic fault simulation.
- **Topology searches and network reduction — Partial.** Connectivity utilities and reduction helpers exist,
  but the evidence does not establish complete topology processing with controlled island solving and reassembly.
- **Time series and controllers — Moderate automation surface, mutable-state risk.** Controller ordering and result
  mutation can make large studies difficult to reproduce.
- **Protection utilities — Limited scope.** Utilities assist studies, but do not establish a complete protection
  coordination or relay-simulation platform.
- **Standard types and plotting — Moderate convenience features.** They improve setup and inspection, not solver
  fidelity or physical validation.
- **Diagnostics — Valuable but not a complete guarantee.** Checks catch common errors while complex semantic and
  unit errors can still pass through.
- **Interoperability converters — Useful but conversion-sensitive.** Format support lowers migration effort;
  semantic equivalence must be tested per source and version.
- **lightsim2grid and power-grid-model backends — Moderate performance options.** Backend variation improves speed,
  but can create behavior and feature-parity differences.
- **Python API and benchmark networks — Moderate research UX.** The ecosystem is accessible, while pandas coupling
  and mutable state remain architectural liabilities.

Sources: [official documentation](https://pandapower.readthedocs.io/en/latest/) and
[project site](https://www.pandapower.org/about/).

## Source-claim audit

- **Source-confirmed:** Element tables, balanced and three-phase PF modules, OPF paths, short circuit,
  estimation, controllers, time series, topology searches, converters, and backend integrations are present in
  the `pandapower/` package and its tests.
- **Narrower than the inventory wording:** Network reduction and topology helpers do not establish complete
  topology processing with controlled island solving and result reassembly.
- **Documentation-only claim:** The source audit found a PowerFactory converter, but no reproducible
  PowerFactory/Sincal numerical-comparison test harness or result corpus.
- **Not source-confirmed:** Commercial-suite-wide numerical equivalence and complete node-breaker processing.
- **Iwamoto provenance evidence:** pandapower’s v1.6.1 documentation already lists `iwamoto_nr`; its current
  implementation is the short [Iwamoto helper][pp-iwamoto]. VeraGrid’s substantive implementation is recorded in
  the local repository history on 2022-03-30 at [the native Iwamoto solver][vg-iwamoto].
  Similar equations alone are not evidence of copied source.
[Audited source repository](https://github.com/e2nIEE/pandapower)

[pp-iwamoto]: https://github.com/e2nIEE/pandapower/blob/develop/pandapower/pf/iwamoto_multiplier.py
[vg-iwamoto]: ../../../src/VeraGridEngine/Simulations/PowerFlow/NumericalMethods/iwamoto_newton_raphson.py

## Documentation quality

**Good.** Current Read the Docs pages include tutorials, element reference, API material, examples,
  converters, installation, testing, and release documentation.

## Comparison with commercial software

**No verified commercial benchmark found in the source tree.** The documentation states that some element
  behavior is tested against DIgSILENT PowerFactory or PSS Sincal, and the source includes a PowerFactory
  converter. However, the audited source tree did not expose a PowerFactory/Sincal numerical-comparison test
  harness or result corpus. Treat the claim as documentation-only until reproducible comparison tests are found.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Topological searches, switch-state topology modification, islanding,
  network reduction utilities, and graph conversion are documented.
- **Node-breaker:** Partial. Switches and connectivity are modeled explicitly, but the standard in-memory
  representation is element/bus based rather than a full CIM ConnectivityNode/TopologicalNode database.

## Critical feature review

## Architecture and implementation-quality critique

pandapower improves entry-level ergonomics with named tables, creation functions, checks, and a network object.
The same table-centered mutable state remains a major architectural weakness: results, inputs, indices, units,
and backend representations are coupled through conventions rather than strong domain guarantees. This is
productive for notebooks but fragile for reproducible, concurrent, multi-solver studies.
[Documentation](https://pandapower.readthedocs.io/en/latest/)

- **Tabular `pandapowerNet` model:** One pandas table per element and result type **Critique:** Flexible but
  weakly typed: invalid combinations, missing columns, unit mistakes, and stale result tables remain possible
  at runtime. It is convenient data plumbing, not a physically safe model. **Comparison:** Good automation
  ergonomics; worse structural guarantees than a typed domain model.
- **Standard type libraries:** Reusable line and transformer parameter templates **Critique:** Templates
  reduce setup work but can hide assumptions about manufacturer data, zero-sequence data, temperature, taps,
  and units. “Standard type” does not mean validated for every study. **Comparison:** Useful for distribution
  studies; not evidence of broad model fidelity.
- **Balanced AC power flow:** Native Newton/Iwamoto Newton, BFSW, Gauss-Seidel, fast-decoupled, and delegated HELMpy
  **Critique:** Iwamoto is a native compact helper in the PYPOWER-derived path, while HELM is delegated to the
  optional external `helmpy` package through an adapter. The reviewed evidence does not show copied VeraGrid source:
  pandapower documented `iwamoto_nr` in v1.6.1, before the substantive VeraGrid implementation entered local history
  on 2022-03-30. Similar cubic-root equations are expected from the published Iwamoto/Tamura method. **Comparison:**
  The Iwamoto path is materially narrower and less integrated than an engine-owned implementation with native result,
  control, contingency, and analysis support; HELM ownership must not be attributed to pandapower.
- **PYPOWER-derived solver path:** Familiar MATPOWER/PYPOWER equations and cases **Critique:** The conversion
  from element tables to PPC and back adds semantic translation, index mapping, and possible feature loss. It
  is not a clean native solver architecture. **Comparison:** Good compatibility baseline; not inherently
  superior to MATPOWER/PYPOWER.
- **`lightsim2grid` backend:** Faster C++ Newton PF under specific conditions **Critique:** Unsupported
  voltage-dependent loads, multiple slacks without distributed slack, controllable shunts/impedances, DC
  elements, and TDPF cause fallback or failure. “Fast pandapower” is therefore conditional. **Comparison:**
  Performance comparison must report backend and fallback behavior.
- **`power-grid-model` backend:** Alternative C++ PF algorithms and asymmetric support **Critique:**
  Conversion currently excludes documented elements including generators, DC lines, SVC, TCSC, extended Ward,
  and impedance elements. It is not feature-equivalent to the standard path. **Comparison:** Useful for
  constrained high-throughput cases only.
- **Three-phase PF:** Asymmetric/three-phase power flow **Critique:** This is a separate calculation path with
  different model/solver coverage; feature parity with balanced PF must not be assumed. **Comparison:**
  Relevant for distribution; benchmark unbalanced cases independently.
- **Temperature-dependent PF:** Conductor thermal inertia and temperature-dependent line behavior
  **Critique:** Requires extra line parameters and assumptions; it is not a full thermal rating, weather,
  protection, or dynamic conductor model. **Comparison:** Valuable specialized extension, not a general
  thermal-network solution.
- **OPF:** AC/DC OPF through PYPOWER and optional PandaModels.jl **Critique:** Backend split creates different
  formulation and robustness profiles. The docs themselves list known OPF problems; convergence and model
  support need case-by-case verification. **Comparison:** Useful research/automation OPF, not a
  commercial-grade OPF guarantee.
- **State estimation:** Weighted least-squares estimation, measurements, zero injections, bad-data concepts
  **Critique:** Estimation quality depends heavily on measurement placement, covariance, observability, and
  bad-data configuration. The feature is an estimator, not a full control-center EMS. **Comparison:** Good
  educational/research feature; validate against an EMS-grade benchmark.
- **Short circuit:** IEC-style short-circuit calculations and element models **Critique:** Results depend on
  supported fault assumptions, sequence data, and model parameter completeness. It should not be treated as
  protection coordination or arc-flash analysis. **Comparison:** Useful calculation module; narrower than
  commercial protection suites.
- **Controllers and time series:** Repeated calculations with controller objects and data sources
  **Critique:** Primarily sequential simulation around a static solver; controller ordering, divergence
  handling, and mutable tables can make studies fragile. It is not a general dynamic simulator.
  **Comparison:** Good scripting layer; weak substitute for RMS/EMT dynamics.
- **Topological searches:** Graph searches and switch/topology queries **Critique:** Search and switch
  modification are not complete topology processing. They do not by themselves prove branch
  reduction, island solving, and result reassembly. **Comparison:** Useful preprocessing only.
- **Network reduction:** Utilities and element/bus transformations **Critique:** The documented feature set is
  not equivalent to complete topology processing or a controlled Kron-reduction engine.
  **Comparison:** Partial reduction capability; do not score as full node-breaker processing.
- **Import/export converters:** MATPOWER, PYPOWER, PowerFactory, CGMES/CIM, UCTE, OpenDSS, and others
  **Critique:** Conversion is not semantic equivalence. Unsupported fields, defaults, loss of controls, and
  changed topology can silently affect results. Every converter needs round-trip and numerical tests.
  **Comparison:** Strong interoperability breadth, uncertain fidelity per format.
- **Commercial validation:** Element-level comparisons against DIgSILENT PowerFactory or PSS Sincal
  **Critique:** This is the strongest part of the project, but the official claim is mainly element/load-flow
  validation with stated tolerances. It is not validation of every algorithm, controller, OPF, estimator,
  converter, or dynamic feature. **Comparison:** Positive evidence, but narrower than “commercial
  replacement.”
- **Diagnostics:** Checks for invalid values, disconnected elements, voltage mismatches, zero impedances,
  switch problems, and convergence causes **Critique:** Diagnostics detect common bad inputs; they cannot
  guarantee model correctness, observability, physical plausibility, or solver suitability. **Comparison:**
  Helpful guardrail, not a correctness proof.
- **Python/pandas ecosystem:** Easy scripting, notebooks, plotting, and data analysis **Critique:** Dependency
  and mutable-state complexity can make reproducibility and performance less predictable; large networks pay
  conversion/table overhead. **Comparison:** Excellent workflow ergonomics; not zero-cost abstraction.

## User experience valuation

- **Coding/API: Moderate ergonomics, mediocre guarantees.** Creation functions, tables, diagnostics, examples, and
  pandas integration are approachable. The central mutable DataFrame design is weakly typed and permits
  invalid combinations, unit mistakes, stale results, and backend-dependent semantics.
- **GUI: None as a first-class engineering GUI.** Plotting and notebooks help exploration, but they do not
  provide the integrated schematic editing, study management, topology visualization, and result navigation
  expected from PowerFactory or PSS/E-class applications.

## Bottom-line assessment

**Convenient Python wrapper/framework with real validation work, but over-promoted as a complete engineering
  platform.** Its strongest case is automated static and distribution analysis. Its weakest points are mutable
  weakly typed data, backend feature divergence, conversion layers, limited GUI, incomplete strict topology
  processing, and the gap between element-level commercial validation and whole-study equivalence.

## True nonlinear AC/DC hybrid capability

- **Status:** Partial model support; not proven as the real deal.
- **Nonlinear coupled AC/DC PF:** The documentation exposes DC buses/lines and a VSC element, but the common
  PF paths and backend conversions have documented feature restrictions. A fully coupled hybrid Newton solve
  with one documented joint AC/DC Jacobian is not established.
- **Converters/DC grid:** VSC, DC buses, DC lines, and DC links exist, but presence of elements is not proof
  that every PF backend solves a physical coupled AC/DC network.
- **Joint nonlinear AC/DC OPF:** AC and DC OPF are documented through PYPOWER or PowerModels interfaces, but
  the official material does not establish a complete nonlinear hybrid AC/DC OPF with converter and DC-network
  equations in the standard workflow.
- **Critique:** The label “AC/DC OPF” is unsafe without specifying backend, formulation, converter model, and
  whether the DC side is physical or merely a dispatch/link abstraction. [VSC
  docs](https://pandapower.readthedocs.io/en/v3.3.3/elements/vsc.html) · [PF backend
  limitations](https://pandapower.readthedocs.io/en/latest/powerflow/ac.html)

Pandapower’s controls are split across algorithms, controllers, VSC/DC elements, and backend-specific
  restrictions; the control assessment is recorded in this dossier’s power-flow feature review.
