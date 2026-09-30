# PowerModelsDistribution.jl

## Evidence-based professional assessment

PowerModelsDistribution.jl documents multiphase unbalanced formulations,
nonlinear models, SOC/SDP relaxations, linear approximations, and OpenDSS-based
feeder validation in its published project material. That supports a strong
assessment for distribution-optimization research.

The evidence does not support treating it as a turnkey feeder application:
formulation, solver, phase conventions, and data conversion remain explicit
user responsibilities. Sources: [repository](https://github.com/lanl-ansi/PowerModelsDistribution.jl)
and [published formulation description](https://arxiv.org/abs/2004.10081).

- **Class:** Julia/JuMP distribution optimization framework.
- **Scope:** Multiphase unbalanced power flow, OPF, and relaxations.
- **Architecture:** Extends PowerModels patterns to phase-aware distribution components and formulations.
- **Strengths:** Explicit comparison of exact and relaxed distribution OPF models.
- **Cautions:** A formulation framework, not a turnkey OpenDSS-style device/time-series simulator.
- **Official source:** [Repository](https://github.com/lanl-ansi/PowerModelsDistribution.jl)

## Documented feature inventory

Multiphase unbalanced network models; AC polar and rectangular formulations; branch-flow and bus-injection
  models; SOC and SDP relaxations; linearized and simplified unbalanced models; power flow; OPF; network
  expansion variants; OpenDSS parsing; IEEE 13-, 34-, and 123-bus feeder cases; JuMP solver integration;
  PowerModels extension architecture.

## Feature-by-feature implementation critique

- **Multiphase unbalanced models — Moderate research scope.** Explicit phase variables are valuable, but model
  choice and data conventions require specialist validation.
- **AC polar and rectangular formulations — Moderate comparative coverage.** Multiple formulations aid research,
  while increasing the responsibility to choose compatible constraints.
- **Branch-flow and bus-injection models — Moderate mathematical alternatives.** They are not interchangeable in
  numerical behavior or relaxation quality.
- **SOC and SDP relaxations — Moderate optimization research tools.** They can provide bounds or approximations,
  but do not prove an exact feasible AC solution.
- **Linearized and simplified models — Useful screening tools.** Applicability depends on feeder regime, phase
  imbalance, and operating point.
- **Power flow and OPF — Moderate formulation framework.** Solver generation is explicit, but no unified engineering
  study workflow or universal convergence guarantee is established.
- **Network expansion variants — Useful planning capability.** Results inherit formulation and relaxation limits.
- **OpenDSS parsing — Valuable interoperability.** Parsing reduces setup effort, but semantic conversion needs
  feeder-by-feeder validation.
- **IEEE feeder cases — Moderate regression evidence.** Standard cases support comparison, not broad operational
  certification.
- **JuMP and extension architecture — Moderate for researchers.** It is extensible, but solver and formulation
  composition remains technically demanding.

Sources: [official repository](https://github.com/lanl-ansi/PowerModelsDistribution.jl) and
[official documentation](https://lanl-ansi.github.io/PowerModels.jl/stable/).

## Source-claim audit

- **Source-confirmed:** Multiphase models, branch-flow and bus-injection formulations, relaxations, OPF/PF
  tests, OpenDSS parsing, feeder data, and JuMP integration are present in `src/` and `test/`.
- **Narrower than the inventory wording:** Relaxed and simplified models are distinct formulations, not exact
  substitutes for a full nonlinear unbalanced solve.
- **Not source-confirmed:** Commercial-software numerical validation, complete topology processing, and a
  first-class engineering GUI.
[Audited source repository](https://github.com/lanl-ansi/PowerModelsDistribution.jl)

## Documentation quality

**Mediocre to good.** The repository and package documentation explain formulations and examples, but the
  documentation is more research-oriented and less turnkey than OpenDSS or pandapower documentation.

## Comparison with commercial software

**No direct commercial comparison found.** Official research material validates AC power flow against OpenDSS
  feeder cases. PSS/E and PowerFactory are not the natural reference tools for its unbalanced distribution
  formulation scope.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Switches, network formulations, and relaxations can change the modeled
  topology; no turnkey feeder reduction workflow comparable to OpenDSS’s Reduce command was found.
- **Node-breaker:** Partial at most. Phase-aware switches and connectivity are modeled, but a full CIM
  node-breaker/substation topology workflow is not a primary documented feature.

## User experience valuation

- **Coding/API: Moderate for formulation research, mediocre for engineering workflows.** The formulation
  architecture is explicit and extensible, but phase conventions, relaxations, JuMP, and solver configuration
  create a steep learning curve.
- **GUI: None.** Users must provide their own feeder editing, visualization, and study-management layer.

## Critical feature review

## Architecture and implementation-quality critique

PowerModelsDistribution.jl provides an explicit formulation layer for multiphase distribution optimization,
which is valuable for comparing relaxations and mathematical models. Its abstraction is solver/formulation
centric rather than a unified network database with immutable inputs and reusable result objects. Engineering
workflow guarantees therefore remain limited and depend on the selected formulation.
[Official repository](https://github.com/lanl-ansi/PowerModelsDistribution.jl)

- **Multiphase unbalanced models:** Moderate formulation coverage; correctness depends on phase conventions and
  data conversion.
- **AC polar/rectangular PF:** Useful exact baselines; nonlinear convergence remains difficult in stressed
  feeders.
- **SOC/SDP/linear relaxations:** Moderate research tools; relaxed optima may be infeasible or inaccurate for
  real feeders.
- **OpenDSS parsing:** Practical validation bridge; parser compatibility is not identical to OpenDSS
  control/device semantics.
- **Distribution OPF:** Moderate formulation research capability, but not a turnkey feeder-operations product.

## Bottom-line assessment

**Strong distribution-optimization research framework, not a distribution utility application.** It earns
  credit for explicit multiphase formulations and relaxations, but users must provide data hygiene, solver
  expertise, controls, topology processing, and operational validation.

## True nonlinear AC/DC hybrid capability

- **Status:** No documented full hybrid AC/DC capability.
- **Nonlinear coupled AC/DC PF:** Moderate nonlinear multiphase AC formulations, but no documented integrated
  physical DC network plus converter Jacobian equivalent to the requested criterion.
- **Converters/DC grid:** Distribution switches and phase models are not the same as AC/DC converter stations
  and a DC grid.
- **Joint nonlinear AC/DC OPF:** No in the documented core scope.
- **Critique:** Its “AC” is genuine nonlinear AC distribution formulation work; its absence of hybrid DC does
  not make it a weak AC tool, but it makes it a no for this specific AC/DC criterion.

Phase formulations should not be mistaken for integrated converter-control coverage; the control assessment is
  recorded in this dossier’s power-flow feature review.
