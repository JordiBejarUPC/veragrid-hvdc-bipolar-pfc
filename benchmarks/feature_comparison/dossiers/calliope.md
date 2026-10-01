# Calliope

## Evidence-based professional assessment

Calliope documents configuration/data-driven technologies, locations,
timeseries, constraints, and objectives for capacity expansion and energy
system optimization. That supports an assessment for long-horizon planning.

The documented scope does not establish a physical nonlinear AC/DC PF, joint
Jacobian, or grid-operations GUI. Sources: [official documentation](https://calliope.readthedocs.io/)
and [repository](https://github.com/calliope-project/calliope).

- **Class:** Python energy-system optimization framework.
- **Scope:** Capacity expansion, dispatch, storage, multi-region, and multi-carrier models.
- **Architecture:** Configuration/data-driven technologies, locations, timeseries, constraints, and
  objectives.
- **Strengths:** Flexible long-horizon energy-system modeling.
- **Cautions:** Not a detailed AC power-flow or dynamic-stability tool.
- **Official docs:** [Documentation](https://calliope.readthedocs.io/) ·
  [Repository](https://github.com/calliope-project/calliope)

## Documentation quality

**Good.** Official user, model, API, examples, and installation documentation is available for the
  energy-optimization scope.

## Comparison with commercial software

**No direct comparison found.** Calliope is an energy-system optimizer, not an AC/RMS network-analysis peer.

## Topology reduction and node-breaker handling

- **Complete topology processing:** No. Calliope can aggregate energy-system regions and time resolution, but
  the documented feature set does not perform branch reduction, island segmentation, independent circuit
  solving, and result reassembly.
- **Node-breaker:** No documented electrical node-breaker model.

## User experience valuation

- **Coding/API: Moderate for planners, mediocre for electrical engineers.** Configuration-driven models are
  concise and reproducible, but hide mathematical details and provide no electrical type/physics guarantees.
- **GUI: None in the core.** Users rely on configuration files, notebooks, and external visualization.

## Critical feature review

## Source-claim audit

- **Source-confirmed:** Configuration-driven energy-system optimization, technology/cost constraints, time
  handling, examples, and tests are present in the Python package.
- **Narrower than the inventory wording:** The source does not contain a nonlinear electrical network solver;
  network-like links are optimization relationships.
- **Not source-confirmed:** AC/DC PF, OPF, complete topology processing, commercial validation, or a grid GUI.
[Audited source repository](https://github.com/calliope-project/calliope)

- **Capacity expansion:** Moderate energy-planning abstraction; no nonlinear network physics unless externally
  added.
- **Dispatch/storage:** Useful optimization components; results are assumption-heavy and solver-dependent.
- **Multi-region/multi-carrier:** Major planning strength; regional aggregation hides detailed electrical
  topology.
- **Configuration-driven model:** Reproducible in principle; invalid or oversimplified data can still produce
  plausible nonsense.

## Bottom-line assessment

**Good energy-planning model, irrelevant as a detailed network solver.** Calliope should be compared with
  PyPSA/oemof/Switch, not with PSS/E or PowerFactory’s electrical analysis stack.

## True nonlinear AC/DC hybrid capability

- **Status:** No.
- **Nonlinear coupled AC/DC PF:** No physical AC/DC network solver or joint Jacobian is documented.
- **Converters/DC grid:** Technologies and links are energy-system abstractions.
- **Joint nonlinear AC/DC OPF:** No.
- **Critique:** Any AC/DC language in an energy model must not be read as electrical AC/DC simulation.
