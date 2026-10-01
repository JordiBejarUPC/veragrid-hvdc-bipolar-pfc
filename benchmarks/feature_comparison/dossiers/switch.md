# Switch

## Evidence-based professional assessment

Switch documentation and repository material describe modular long-term
capacity expansion, investment, dispatch, policy, storage, and renewable
planning. That supports an assessment as a planning model with deliberately
aggregated electrical detail.

The evidence does not support ranking Switch as a nonlinear PF, converter,
node-breaker, or dynamic-stability solver. Sources: [project site](https://switch-model.org/)
and [repository](https://github.com/switch-model/Switch).

- **Class:** Python open-source power-system planning model.
- **Scope:** Long-term capacity expansion, investment, dispatch, policy, and renewable integration.
- **Architecture:** Modular data and policy inputs construct large-scale optimization models.
- **Strengths:** Planning studies with storage, generation investment, and time sampling.
- **Cautions:** Not a general AC PF, distribution, or dynamic-stability engine.
- **Official docs:** [Project site](https://switch-model.org/) ·
  [Repository](https://github.com/switch-model/Switch)

## Documentation quality

**Good.** Official project documentation and repository material describe model components, inputs, workflows,
  and examples.

## Comparison with commercial software

**No direct comparison found.** Switch is a long-term planning optimizer.

## Topology reduction and node-breaker handling

- **Complete topology processing:** No. Planning-region aggregation and representative time periods do not
  constitute electrical branch reduction, island solving, and result reassembly.
- **Node-breaker:** No documented node-breaker/substation topology model.

## User experience valuation

- **Coding/API: Moderate for planning researchers.** Modular Python/model structure is understandable, but data
  preparation and solver assumptions are substantial.
- **GUI: None.** It is a programmable planning model.

## Critical feature review

- **Capacity expansion:** Moderate planning use case; highly dependent on scenarios, costs, and policy
  assumptions.
- **Dispatch/storage:** Useful optimization modules; not a detailed operational network model.
- **Regional/time aggregation:** Makes large studies tractable; can hide congestion, topology, and short-term
  dynamics.
- **Python/model structure:** Reasonably accessible for researchers; still requires substantial data and
  solver expertise.

## Source-claim audit

- **Source-confirmed:** Pyomo-based planning formulations, technologies, scenarios, policy constraints, and
  tests are present in the repository.
- **Narrower than the inventory wording:** Network representations are planning constraints, not a nonlinear
  electrical solver or topology engine.
- **Not source-confirmed:** AC/DC PF, complete topology processing, commercial validation, or a grid GUI.
[Audited source repository](https://github.com/switch-model/Switch)

## Bottom-line assessment

**Credible planning model with deliberately coarse electrical detail.** Switch can answer investment
  questions, but its aggregation and assumptions make it unsuitable as a direct PSS/E/PowerFactory
  replacement.

## True nonlinear AC/DC hybrid capability

- **Status:** No.
- **Nonlinear coupled AC/DC PF:** No physical hybrid AC/DC PF or joint Jacobian is documented.
- **Converters/DC grid:** Planning technologies and links are abstractions.
- **Joint nonlinear AC/DC OPF:** No.
- **Critique:** “AC/DC” planning terminology must not be counted as electrical AC/DC simulation.
