# DPsim

## Evidence-based professional assessment

DPsim is documented as a C++/Python framework for EMT and phasor-domain power
system simulation with converter and real-time-oriented use cases. That supports
a focused assessment for detailed dynamic research.

The evidence does not support treating it as a planning suite or a static
AC/DC-OPF product, and the repository/API workflow is not an integrated GUI
application. Sources: [official documentation](https://dpsim.fein-aachen.org/)
and [official repository](https://github.com/sogno-platform/dpsim).

- **Class:** C++/Python power-system simulation framework.
- **Scope:** EMT and phasor-domain simulation, converter-heavy systems, and real-time-oriented studies.
- **Architecture:** Native C++ simulation core with Python access and EMT/phasor network models.
- **Strengths:** Detailed dynamic simulation and real-time-oriented workflows.
- **Cautions:** Benchmark domain, timestep, hardware, and partitioning separately from quasi-static PF
  throughput.
- **Official docs:** [Documentation](https://dpsim.fein-aachen.org/) ·
  [Repository](https://github.com/sogno-platform/dpsim)

## Documented feature inventory

EMT simulation; phasor-domain simulation; modified nodal analysis; dynamic phasor models; synchronous
  machines; inverter/converter models; lines, transformers, loads, switches, sources, and faults;
  real-time-oriented execution; C++ API; Python bindings; FMI/co-simulation-related workflows;
  distributed/parallel execution options; examples and benchmark networks.

## Feature-by-feature implementation critique

- **EMT simulation — Moderate specialist capability.** It is appropriate for converter and transient detail, but
  setup, step size, and model validation are demanding.
- **Phasor-domain simulation — Useful reduced-order mode.** It improves scale, but is not interchangeable with
  EMT and must be judged against the intended frequency-domain assumptions.
- **Modified nodal analysis — Moderate numerical foundation.** It is explicit and extensible, while stiffness and
  algebraic constraints remain user-visible numerical concerns.
- **Dynamic phasor models — Valuable intermediate abstraction.** They can reduce cost, but accuracy depends on
  bandwidth and averaging assumptions.
- **Machines and converters — Moderate model scope.** Component presence does not prove validated controls or
  parameter equivalence across devices.
- **Lines, transformers, loads, switches, sources, and faults — Broad circuit coverage.** The model library is
  useful, but edge cases and initialization require benchmark-specific validation.
- **Real-time-oriented execution — Moderate performance target.** Real-time suitability is workload and hardware
  dependent, not guaranteed by the API.
- **C++ API — Moderate for performance, demanding for users.** It offers control and speed at the cost of build and
  ownership complexity.
- **Python bindings — Moderate accessibility layer.** They improve experimentation but do not remove native-runtime
  or model-configuration complexity.
- **FMI/co-simulation — Useful interoperability.** Coupling semantics and time synchronization remain critical
  correctness risks.
- **Distributed/parallel execution — Promising but validation-sensitive.** Scaling, determinism, and coupling
  behavior require workload-specific evidence.
- **Examples and benchmarks — Moderate onboarding evidence.** They support reproducibility but do not certify every
  model combination.

Sources: [official documentation](https://dpsim.fein-aachen.org/) and
[official repository](https://github.com/sogno-platform/dpsim).

## Source-claim audit

- **Source-confirmed:** EMT/phasor simulation, modified nodal models, machines, converters, circuit components,
  C++/Python interfaces, real-time examples, and power-flow examples are present in the repository.
- **Narrower than the inventory wording:** FMI/co-simulation and distributed execution are integration paths,
  not proof of a complete multi-domain solver contract or deterministic scaling guarantee.
- **Not source-confirmed:** A joint nonlinear AC/DC OPF, commercial-software numerical validation, complete
  topology processing, and an integrated engineering GUI.
[Audited source repository](https://github.com/sogno-platform/dpsim)

## Documentation quality

**Mediocre to good.** Architecture and user documentation exist, but the project is specialized and the
  complete model/API surface is more repository- and example-driven than a mature commercial manual.

## Comparison with commercial software

**No direct systematic comparison found.** Its main reference domain is EMT/phasor and real-time simulation,
  where PSCAD/EMTP-style tools are more natural comparators than PSS/E or PowerFactory.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Network partitioning, sparse formulations, and component connectivity
  support are documented; a turnkey engineering topology-reduction workflow was not found.
- **Node-breaker:** No explicit full node-breaker/CIM feature was found in the reviewed documentation.

## User experience valuation

- **Coding/API: Mediocre.** C++ gives control and performance, Python improves access, but native builds,
  model wiring, and simulation configuration impose significant friction.
- **GUI: None as a first-class system.** Visualization and real-time integration are external or user-built.

## Critical feature review

## Architecture and implementation-quality critique

DPsim’s C++ core with Python bindings and distinct EMT/phasor workflows is appropriate for high-performance
dynamic simulation. The same split creates a boundary users must cross when building models, configuring runs,
and inspecting results. The architecture is credible for simulation research, but the evidence does not support
a unified planning, PF, OPF, and GUI workflow.
[Official documentation](https://dpsim.fein-aachen.org/)

- **EMT simulation:** Appropriate for converter/transient detail; far more computationally demanding than
  PF/RMS.
- **Phasor-domain simulation:** Useful compromise; results depend on phasor assumptions and timestep/model
  choices.
- **MNA/sparse core:** Technically appropriate for circuit simulation; does not itself guarantee robust
  power-system initialization.
- **Real-time orientation:** Valuable for HIL/research; hardware and configuration dominate reported
  performance.
- **C++/Python APIs:** Flexible; users must manage native build, memory, and model compatibility issues.

## Bottom-line assessment

**Specialized EMT/phasor engine, not a general power-system suite.** DPsim can be valuable for converter and
  real-time research, but its narrow scope, build burden, and lack of integrated GUI make it unsuitable as a
  universal PSS/E/PowerFactory alternative.

## True nonlinear AC/DC hybrid capability

- **Status:** Yes for converter-rich EMT/phasor simulation; no documented AC/DC OPF.
- **Nonlinear coupled AC/DC PF:** EMT/phasor circuit equations can couple AC and DC converter networks, but
  this is not the same workflow as a static Newton PF with a documented joint OPF interface.
- **Converters/DC grid:** Stronger than most static packages for physical converter/EMT behavior.
- **Joint nonlinear AC/DC OPF:** No documented native feature.
- **Critique:** A credible dynamic/EMT answer, not a complete static AC/DC PF-plus-ACOPF answer.
