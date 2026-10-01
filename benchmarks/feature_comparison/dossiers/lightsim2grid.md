# lightsim2grid

## Evidence-based professional assessment

lightsim2grid documentation describes a C++ power-flow backend with Python
integration and performance-oriented use through host frameworks. That
supports an assessment as a focused numerical backend.

The documented scope does not establish a standalone network model, GUI, OPF,
dynamic simulator, or hybrid AC/DC converter solver. Sources:
[documentation](https://lightsim2grid.readthedocs.io/) and
[repository](https://github.com/Grid2op/lightsim2grid).

- **Class:** High-performance C++ power-flow backend with Python integration.
- **Scope:** Fast AC/DC power flow for repeated network-solving workloads.
- **Architecture:** Computational backend commonly used with grid2op and optionally pandapower.
- **Strengths:** High throughput and native sparse numerical execution.
- **Cautions:** Not a complete modeling, OPF, dynamic, or distribution-device platform.
- **Official docs:** [Documentation](https://lightsim2grid.readthedocs.io/) ·
  [Repository](https://github.com/Grid2op/lightsim2grid)

## Documentation quality

**Good for a backend.** Official API, installation, performance, and integration documentation exists, but it
  intentionally does not document a full solver-suite feature set.

## Comparison with commercial software

**No direct comparison found.** It is a power-flow backend, not a commercial-suite peer.

## Topology reduction and node-breaker handling

- **Complete topology processing:** No. It is a power-flow backend; topology reduction and island/reassembly
  behavior belong to the host model or framework.
- **Node-breaker:** No native documented node-breaker model.

## User experience valuation

- **Coding/API: Moderate for backend integration, poor as a standalone user experience.** A focused API minimizes
  scope, but users must supply network modeling, validation, and reporting.
- **GUI: None.** It is a computational backend.

## Critical feature review

- **Fast AC/DC PF:** Moderate narrow performance target; not a complete study engine.
- **C++ backend:** Appropriate for throughput; creates build/binding constraints for users.
- **Python integration:** Convenient in a host framework; little standalone modeling or error guidance.
- **Backend scope:** Narrowness is an advantage for speed but a hard limitation for feature comparisons.

## Source-claim audit

- **Source-confirmed:** C++ sparse PF backend code, Python bindings, AC/DC modes, grid2op integration, and a
  substantial test suite are present in the repository.
- **Narrower than the inventory wording:** The source is a backend and does not own the complete network data,
  study, topology, result, or OPF workflow.
- **Not source-confirmed:** Nonlinear hybrid AC/DC PF/OPF, complete topology processing, commercial validation,
  or a GUI.
[Audited source repository](https://github.com/Grid2op/lightsim2grid)

## Bottom-line assessment

**Good backend, bad standalone comparison target.** lightsim2grid should be benchmarked for repeated PF
  throughput and numerical behavior, not ranked against full modeling and study suites.

## True nonlinear AC/DC hybrid capability

- **Status:** No.
- **Nonlinear coupled AC/DC PF:** Focused AC/DC backend functionality is not a documented physical hybrid
  AC/DC converter-network solver.
- **Converters/DC grid:** No native converter/DC-grid model library.
- **Joint nonlinear AC/DC OPF:** No.
- **Critique:** It accelerates a narrow solve; it does not supply the missing hybrid system model.
