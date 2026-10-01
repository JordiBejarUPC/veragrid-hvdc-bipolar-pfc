# SpineOpt

## Evidence-based professional assessment

SpineOpt documentation describes structured data/model workflows for planning,
unit commitment, dispatch, investment, and multi-energy optimization. That
supports an assessment as a scenario-driven optimization model.

The documented scope does not establish a nonlinear network PF, physical
converter AC/DC solve, or commercial-style electrical GUI. Sources:
[official documentation](https://spine-tools.github.io/SpineOpt.jl/stable/) and
[repository](https://github.com/spine-tools/SpineOpt.jl).

- **Class:** Open energy-system optimization model in the Spine ecosystem.
- **Scope:** Planning, unit commitment, dispatch, investment, and multi-energy optimization.
- **Architecture:** Structured data/model workflow generates mathematical-programming problems.
- **Strengths:** Scenario-driven, transparent planning workflow.
- **Cautions:** Not a standalone nonlinear PF or dynamic simulator.
- **Official docs:** [Documentation](https://spine-tools.github.io/SpineOpt.jl/stable/) ·
  [Repository](https://github.com/spine-tools/SpineOpt.jl)

## Documentation quality

**Good.** Official documentation covers the model structure, workflow, configuration, and optimization
  concepts.

## Comparison with commercial software

**No direct comparison found.** SpineOpt is a planning/optimization model, not a network-analysis replacement.

## Topology reduction and node-breaker handling

- **Complete topology processing:** No. Scenario/model aggregation is not complete topology processing for an
  electrical network.
- **Node-breaker:** No documented native node-breaker model.

## User experience valuation

- **Coding/API: Moderate workflow structure, medium complexity.** Structured data and model generation are useful,
  but the Spine ecosystem and solver configuration are not lightweight.
- **GUI: Mediocre/indirect.** Spine tooling can support workflow visualization, but SpineOpt itself is not a
  commercial-style electrical GUI.

## Critical feature review

## Source-claim audit

- **Source-confirmed:** Spine database interfaces, temporal/stochastic structures, optimization variables and
  constraints, examples, and tests are present in the Julia source tree.
- **Narrower than the inventory wording:** Multi-energy and electrical objects are planning abstractions; source
  inspection did not identify a nonlinear electrical network solver.
- **Not source-confirmed:** Complete topology processing, commercial validation, standalone PF/OPF, or an
  integrated electrical GUI.
[Audited source repository](https://github.com/spine-tools/SpineOpt.jl)

- **Planning/dispatch formulation:** Useful and configurable; not a nonlinear network or dynamic solver.
- **Scenario-driven data model:** Moderate traceability in principle; configuration complexity creates a steep
  learning curve.
- **Multi-energy modeling:** Broad planning scope; electrical device/topology fidelity is not its purpose.
- **Spine tooling integration:** Helps workflow management; does not provide a PowerFactory-like electrical
  GUI.

## Bottom-line assessment

**Planning workflow product, not electrical simulation software.** SpineOpt is worth comparing on scenario
  management and optimization formulation, not PF accuracy, node-breaker processing, or dynamic studies.

## True nonlinear AC/DC hybrid capability

- **Status:** No.
- **Nonlinear coupled AC/DC PF:** No native physical network PF or joint Jacobian is documented.
- **Converters/DC grid:** Multi-energy conversion is not electrical converter modeling.
- **Joint nonlinear AC/DC OPF:** No.
- **Critique:** It belongs outside a true nonlinear AC/DC solver ranking.
