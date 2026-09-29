# PyPSA

## Evidence-based professional assessment

PyPSA’s documentation explicitly covers optimization, simulation, unit
commitment, storage, sector coupling, linearized power flow, clustering, and
open/commercial solver use. That supports a high assessment for long-horizon
planning and dispatch.

The same scope does not establish a full nonlinear converter-coupled AC/DC
solver or commercial operational-suite replacement. Sources: [user
  guide](https://docs.pypsa.org/latest/user-guide/user-guide/),
[comparable software](https://docs.pypsa.org/v0.28.0/comparable_software.html),
and [project site](https://pypsa.org/).

- **Class:** Python framework for power-system and multi-energy optimization; MIT licensed.
- **Scope:** Linearized/nonlinear power flow, capacity expansion, dispatch, unit commitment, storage, sector
  coupling, and time series.
- **Architecture:** Component tables plus time-dependent series feed shared optimization and simulation
  layers.
- **Strengths:** Moderate planning, temporal, storage, and sector-coupling abstractions.
- **Cautions:** Not a detailed EMT or device-level distribution simulator; resolution and solver choice
  dominate results.
- **Official docs:** [User guide](https://docs.pypsa.org/latest/user-guide/user-guide/) · [Project
  site](https://pypsa.org/)

## Documented feature inventory

- **Network and power flow:** Network components; nonlinear AC power flow; linearized AC/DC power flow; nodal
  and meshed networks. [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Optimization:** Linear OPF; capacity expansion; economic dispatch; unit commitment; security-constrained
  optimization; multiple investment periods. [Optimization documentation](https://docs.pypsa.org/v1.0.0/home/features/)
  [System optimization reference](https://docs.pypsa.org/v0.30.2/user-guide/optimal-power-flow.html)
- **Assets and sectors:** Storage; hydro; wind; solar; heat; gas; transport links; and sector coupling.
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
  [Storage documentation](https://docs.pypsa.org/latest/user-guide/components/storage-units/)
- **Time and analysis tools:** Time series; clustering; statistics; plotting; and import/export utilities.
  [User-guide overview](https://docs.pypsa.org/latest/user-guide/user-guide/)
- **Optimization interface and solvers:** Linopy model generation and support for open-source and commercial
  LP/MIP solvers. [Optimize API](https://docs.pypsa.org/latest/api/networks/optimize/)
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Model workflows:** PyPSA-Eur, PyPSA-Earth, PyPSA-USA, and other open-source model implementations.
  [PyPSA model catalogue](https://docs.pypsa.org/latest/home/models/)

## Professional implementation-quality critique

This is a documentation-based implementation assessment. It evaluates the stated formulation, API structure,
and exposed limitations. It is not a substitute for source-code inspection or an independent benchmark.

- **Network component model — Moderate, with abstraction limits.** The component system is coherent and reusable,
  but generic components and tabular data do not by themselves guarantee engineering-grade validation of every
  parameter combination. [Component documentation](https://docs.pypsa.org/latest/user-guide/user-guide/)
- **Nonlinear AC power flow — Mediocre in this comparison.** Newton-Raphson power flow is explicitly documented,
  including distributed slack and shunt options, but it is a separate post-optimization simulation path rather
  than a joint nonlinear AC network optimization formulation.
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
  [Optimize API](https://docs.pypsa.org/latest/api/networks/optimize/)
- **Linearized AC/DC power flow — Mediocre for complete power-flow requirements.** The documented formulations
  expose
  the approximation clearly and support meshed AC/DC networks. They are unsuitable as a replacement for full
  nonlinear equations where voltage magnitude, reactive power, or converter physics matter.
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Linear OPF — Moderate for planning and dispatch.** The implementation is modular and Linopy-backed, but the
  central network equations are linearized. Results should therefore be validated with nonlinear power flow
  before operational interpretation.
  [System optimization](https://docs.pypsa.org/v0.30.2/user-guide/optimal-power-flow.html)
- **Capacity expansion — Moderate within a linear/MILP planning formulation.** Extendable component capacities,
  investment periods, and discrete formulations are documented. The formulation inherits linearization and
  solver tolerances, so it is not equivalent to nonlinear AC expansion planning.
  [Capacity limits](https://docs.pypsa.org/stable/user-guide/optimization/capacity-limits/)
- **Economic dispatch — Moderate and well integrated.** Dispatch, costs, snapshots, and network constraints share
  one optimization model. The quality is appropriate for system planning, but depends on input time series,
  cost assumptions, and the chosen linear network representation.
  [System optimization](https://docs.pypsa.org/v0.30.2/user-guide/optimal-power-flow.html)
- **Unit commitment — Moderate for documented generator/link formulations.** Binary status, ramping, startup,
  shutdown, and minimum up/down-time constraints are exposed. The implementation should not be generalized to
  every component without checking the documented compatibility table.
  [Capacity limits](https://docs.pypsa.org/stable/user-guide/optimization/capacity-limits/)
- **Security-constrained optimization — Moderate but specifically linear.** SCLOPF is explicitly exposed as an
  optimization method, giving the feature a clear formulation. It should be described as security-constrained
  linear OPF, not as a nonlinear contingency solver.
  [Optimize API](https://docs.pypsa.org/latest/api/networks/optimize/)
- **Storage — Moderate for energy-system studies.** Separate storage abstractions cover coupled power/energy and
  independently expandable storage. This is useful design, but storage dynamics are model abstractions rather
  than a detailed electrochemical or electromagnetic model.
  [Storage units](https://docs.pypsa.org/latest/user-guide/components/storage-units/)
- **Hydro — Moderate for planning-level reservoir representation.** Inflow, spillage, storage, and dispatch are
  documented in the feature scope. The evidence supports planning functionality, not hydraulic-network or
  turbine-governor fidelity. [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Moderate wind and solar implementation —** Renewable availability is represented through
  component time series. The evidence does not establish detailed plant electrical controls, inverter models,
  or weather-model validation. [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Sector coupling — Moderate as a composable optimization abstraction.** Links and buses make multi-carrier
  coupling structurally clear. Generic conversion links should not be mistaken for validated thermodynamic,
  gas-flow, heat-network, or transport physics.
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Heat, gas, and transport links — Moderate to good for system planning.** The framework can represent these
  carriers and conversions, but the cited evidence supports energy-balance optimization rather than detailed
  domain-specific network solvers. [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Time series — Moderate.** Snapshot indexing, weighting, rolling horizons, and multi-period optimization are
  integrated into the model structure. The implementation quality still depends on temporal resolution and
  representative-period assumptions chosen by the user.
  [System optimization](https://docs.pypsa.org/v0.30.2/user-guide/optimal-power-flow.html)
- **Nodal and meshed networks — Moderate for the supported formulations.** Kirchhoff constraints and meshed-network
  examples are documented. This does not imply breaker-level topology, protection, or node-breaker modeling.
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **Multiple investment periods — Moderate within the planning abstraction.** The optimization documentation
  explicitly includes single and multiple investment periods. Inter-period assumptions should be audited for
  discounting, lifetime, lead time, and chronology in each model.
  [System optimization](https://docs.pypsa.org/v0.30.2/user-guide/optimal-power-flow.html)
- **Clustering — Moderate.** Clustering is useful for reducing model size, but it deliberately discards spatial
  or temporal detail. Its numerical value depends on the clustering method and validation against the unclustered
  case; the feature listing alone does not prove preservation of critical constraints.
  [User-guide overview](https://docs.pypsa.org/latest/user-guide/user-guide/)
- **Statistics and plotting — Moderate utility support.** These functions improve inspection and reporting, but they
  are post-processing tools and do not increase the fidelity or correctness of the underlying optimization.
  [User-guide overview](https://docs.pypsa.org/latest/user-guide/user-guide/)
- **Import/export utilities — Moderate for workflow interoperability, subject to schema checks.** Utilities reduce
  data-entry friction, but conversion correctness depends on units, topology conventions, snapshots, and source
  metadata. Documentation evidence alone cannot certify lossless conversion for every format.
  [User-guide overview](https://docs.pypsa.org/latest/user-guide/user-guide/)
- **Linopy optimization interface — Moderate architectural choice.** The documented API separates model creation,
  solving, assignment, and post-processing. This is a clear design, while practical robustness still depends on
  Linopy and the selected solver backend.
  [Optimize API](https://docs.pypsa.org/latest/api/networks/optimize/)
- **Open and commercial LP/MIP solver support — Moderate solver flexibility, not solver equivalence.** The feature
  documentation names both open and commercial backends. Different solvers can produce different runtimes,
  tolerances, infeasibility diagnostics, and incumbent quality, so results require solver-aware validation.
  [Feature documentation](https://docs.pypsa.org/v1.0.0/home/features/)
- **PyPSA-Eur, PyPSA-Earth, PyPSA-USA, and related workflows — Moderate ecosystem evidence, separate software
  quality.** The catalogue demonstrates substantial reuse and public workflows. It does not prove that every
  workflow is maintained, reproducible, or numerically validated to the same standard as the core package.
  [PyPSA model catalogue](https://docs.pypsa.org/latest/home/models/)

## Source-claim audit

The current source tree supports a generally mature implementation assessment, but also provides evidence for
specific qualifications:

- **Power-flow separation is explicit.** `power_flow.py` contains separate nonlinear `pf`, linear `lpf`,
  admittance preparation, susceptance preparation, and contingency paths. This supports a clear formulation
  boundary, while confirming that nonlinear PF and linear optimization are separate stages.
  [Power-flow source](https://github.com/PyPSA/PyPSA/blob/master/pypsa/network/power_flow.py)
- **Optimization is modular.** The optimization module imports separate functions for nodal balance, Kirchhoff
  constraints, capacity, storage, unit commitment, losses, and global constraints. This is positive design
  evidence, but modular functions do not prove that all combinations are physically valid.
  [Optimization source](https://github.com/PyPSA/PyPSA/blob/master/pypsa/optimization/optimize.py)
- **Validation coverage is substantial.** The repository includes tests for AC/DC linear OPF, nonlinear power
  flow, comparisons against PYPOWER and pandapower, unit commitment, storage, clustering, I/O, and
  security-constrained LOPF. This supports a good engineering baseline, not universal numerical certification.
  [Test suite](https://github.com/PyPSA/PyPSA/tree/master/test)
- **Maintenance debt is visible and should be reported.** The current power-flow source contains refactoring
  TODOs, deprecated compatibility paths, and explicit warnings for non-convergence and singular linear models.
  These are not proof of incorrectness, but they justify avoiding an unqualified “excellent” rating.
  [Power-flow source](https://github.com/PyPSA/PyPSA/blob/master/pypsa/network/power_flow.py)

## Documentation quality

**Good.** Current docs provide user guide, optimization and simulation sections, API reference, examples,
  tutorials, FAQ, release notes, and ecosystem documentation.

## Comparison with commercial software

**No verified commercial benchmark found.** PyPSA maintains a
  [comparable-software page](https://docs.pypsa.org/v0.28.0/comparable_software.html), but that page only names
  software and compares scope or methodology. It is not evidence of simulation or test-result agreement with
  PSS/E or DIgSILENT PowerFactory.

## Topology reduction and node-breaker handling

- **Complete topology processing:** No. Spatial bus clustering, line aggregation, temporal clustering, bus
  mapping, and topology determination are documented, but these are planning abstractions rather than the
  required complete topology processing.
- **Node-breaker:** No documented detailed node-breaker/substation switch model in the core network
  representation; PyPSA uses buses and branches for system optimization.

## User experience valuation

- **Coding/API: Moderate for planners, mediocre for detailed network engineers.** Component tables and high-level
  optimization APIs are productive, but assumptions are easy to encode incorrectly and type/physics guarantees
  are limited.
- **GUI: None in the core.** Plotting and ecosystem tools support analysis, but there is no integrated
  commercial-style schematic/study GUI.

## Critical feature review

- **Network component model:** Moderate for planning; intentionally simplified relative to detailed
  operational equipment models.
- **Linear/DC PF and OPF:** Fast and scalable; approximates nonlinear voltage/reactive behavior.
- **AC PF:** Useful, but not the central strength and not a substitute for detailed RMS studies.
- **Unit commitment/dispatch:** Moderate temporal optimization; results depend heavily on time resolution,
  costs, and omitted constraints.
- **Storage and sector coupling:** Major planning strength; increases data and assumption sensitivity.
- **Spatial/temporal clustering:** Powerful reduction, but not physical node-breaker topology processing.
- **Commercial comparison:** Scope comparison is explicit; systematic numerical equivalence to
  PSS/E/PowerFactory is not established.

## Bottom-line assessment

**Excellent open planning/energy-system framework; routinely over-scored as a power-system simulator.** PyPSA
  is strong for scalable dispatch, investment, storage, sector coupling, and aggregation. It is not a detailed
  replacement for PSS/E or PowerFactory’s operational network, dynamic, protection, or node-breaker workflows.

## True nonlinear AC/DC hybrid capability

- **Status:** No for the requested criterion.
- **Nonlinear coupled AC/DC PF:** PyPSA can represent AC and DC buses/links, but its central optimization
  workflow uses linearized network equations and link abstractions rather than a physical converter-coupled
  nonlinear Jacobian solve.
- **Converters/DC grid:** AC/DC links are useful planning abstractions, not proof of detailed converter
  station and DC-network physics.
- **Joint nonlinear AC/DC OPF:** No documented full nonlinear hybrid AC/DC OPF in the core workflow.
- **Critique:** PyPSA’s “AC/DC” language must be read as network-carrier and optimization modeling, not as a
  full nonlinear hybrid power-flow engine.

PyPSA controls are primarily planning constraints, links, and optimization variables; the control assessment is
  recorded in this dossier’s power-flow feature review.
