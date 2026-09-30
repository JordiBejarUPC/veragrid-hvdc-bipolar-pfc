# OpenDSS

## Evidence-based professional assessment

OpenDSS documentation shows a detailed distribution object model, unbalanced
solution modes, controls, circuit reduction, harmonics/frequency features, and
automation interfaces. That supports a high assessment for feeder simulation.

The documentation shows a script/object workflow rather than an integrated
commercial-style GUI and does not establish general coupled nonlinear AC/DC
PF/OPF. Sources: [official documentation](https://opendss.epri.com/),
[reduction options](https://opendss.epri.com/ReductionOptions.html), and
[circuit-reduction update](https://opendss.epri.com/CircuitReductionforVersion85.html).

- **Class:** Distribution-system simulator.
- **Scope:** Multiphase unbalanced power flow, time series, controls, hosting capacity, and feeder studies.
- **Architecture:** Text circuit description with objects, properties, controls, and solution modes.
- **Strengths:** Detailed distribution equipment and control modeling; large feeder benchmark ecosystem.
- **Cautions:** Scripting/control iteration semantics differ from optimization-first frameworks; verify
  engine/license variant.
- **Official docs:** [Documentation](https://opendss.epri.com/) · [DSS C-API
  repository](https://github.com/dss-extensions/dss_capi)

## Documented feature inventory

Multiphase/unbalanced power flow; snapshot, daily, yearly, duty-cycle, and Monte Carlo solution modes;
  distribution lines, transformers, regulators, switches, capacitors, reactors, loads, generators, PV,
  storage,
  faults, meters, monitors, controls, harmonics, frequency scans, dynamics, fault studies, reliability-related
  objects, scripting, COM/automation, and circuit export/reporting.

## Feature-by-feature implementation critique

- **Multiphase/unbalanced power flow — Moderate distribution scope.** It is a major strength, though stateful
  controls and solution modes complicate reproducibility.
- **Snapshot, daily, yearly, duty-cycle, and Monte Carlo modes — Broad time-study coverage.** These modes are
  practical, but each introduces sequencing and state-reset obligations.
- **Lines, transformers, regulators, switches, capacitors, and reactors — Moderate feeder component coverage.**
  Device breadth is high; parameter conventions and control interactions require careful validation.
- **Loads, generators, PV, and storage — Moderate applied models.** Fidelity varies by model type and operating mode;
  names alone do not establish inverter-level detail.
- **Faults, meters, and monitors — Useful study instrumentation.** Results are valuable, but users must manage
  sampling, initialization, and output interpretation.
- **Controls — Broad but stateful.** Iterative control actions are powerful, yet hidden ordering and convergence
  behavior are significant implementation risks.
- **Harmonics and frequency scans — Valuable specialist functions.** They expand scope but require dedicated
  model and numerical validation beyond ordinary power flow.
- **Dynamics and fault studies — Useful, bounded simulation features.** They should not be interpreted as a
  general EMT or full transient-stability platform.
- **Reliability-related objects — Useful data support.** The inventory does not establish a complete reliability
  analysis workflow or validated probabilistic methodology.
- **Scripting and COM automation — Broad integration surface.** Automation is practical but inherits global
  circuit and solution-state semantics.
- **Circuit export/reporting — Moderate interoperability.** Export is useful, but semantic and unit preservation
  must be verified for each target format.

Sources: [official documentation](https://opendss.epri.com/) and
[reduction documentation](https://opendss.epri.com/ReductionOptions.html).

## Source-claim audit

- **Documentation-confirmed:** The public OpenDSS documentation exposes the claimed circuit elements, solution
  modes, controls, monitors, scripting, and reduction functions.
- **Source audit status:** The core OpenDSS implementation was not inspected directly in this pass; documentation
  claims about internal implementation and test coverage remain unverified.
- **Not source-confirmed:** A verified complete node-breaker workflow, joint nonlinear hybrid AC/DC OPF, or
  systematic PSS/E/PowerFactory numerical validation.
[Public API material](https://opendss.epri.com/)

## Documentation quality

**Good but fragmented.** The official material includes a substantial user guide and object/property
  references; practical usage also relies on engine repositories and community bindings.

## Comparison with commercial software

**No general official comparison found.** OpenDSS is a detailed distribution reference engine; comparisons to
  commercial distribution tools exist in the wider literature, but the reviewed core documentation does not
  provide a systematic PSS/E/PowerFactory benchmark matrix.

## Topology reduction and node-breaker handling

- **Complete topology processing:** Partial. EnergyMeter reduction supports dropping dangling ends, merging
  short lines, breaking loops, merging parallel lines, reducing switches, removing laterals, and keep-lists;
  however, the reviewed docs do not establish complete topology processing, including island solve and result-reassembly
  workflow.
- **Node-breaker:** Partial. OpenDSS has switches, open/closed terminals, topology interfaces, and circuit
  objects, but not a CIM-style explicit ConnectivityNode/TopologicalNode substation model as its primary data
  structure.

## User experience valuation

- **Coding/API: Mediocre.** The text/object language is compact and powerful, but implicit state, global
  solution modes, control iteration, and scripting conventions make large automated studies difficult to
  reason about.
- **GUI: None in the core.** Users rely on scripts and third-party interfaces; this is a major usability gap
  versus PowerFactory and PSS/E.

## Critical feature review

## Architecture and implementation-quality critique

OpenDSS’s circuit-object and command-driven model is expressive, but its global active-circuit and solution
state make provenance and composition difficult. Controls, solver modes, and scripts interact through mutable
state. This is a serious usability and reproducibility cost for large studies, even though the engine has broad
distribution-model coverage.
[Official documentation](https://opendss.epri.com/)

- **Unbalanced distribution PF:** Moderate and detailed for feeder studies; scripting/object semantics are
  specialized and less convenient for general optimization.
- **Controls and solution modes:** Rich operational behavior; control iterations can be difficult to debug and
  reproduce.
- **Circuit reduction:** Real reduction commands exist, but they modify structure and can move/lump elements;
  save/reload and validate the reduced model.
- **Harmonics/frequency/dynamics:** Valuable specialized modes; each has different assumptions and should not
  be conflated with full EMT.
- **PV/storage/DER:** Useful distribution representations; fidelity depends on object type and study mode.
- **Switch/topology support:** Moderate switch behavior, but not a full CIM node-breaker/topological-node
  workflow.

## Bottom-line assessment

**One of the strongest open distribution engines, with poor user ergonomics and a specialized scope.** OpenDSS
  deserves high marks for feeder detail, unbalanced PF, controls, and reduction commands. It deserves low
  marks
  for integrated UX, type safety, reproducibility of implicit control state, and equivalence to a full
  transmission/commercial suite.

## True nonlinear AC/DC hybrid capability

- **Status:** No/partial for this criterion.
- **Nonlinear coupled AC/DC PF:** OpenDSS has nonlinear AC distribution PF and DC-related objects/modes, but
  the reviewed documentation does not establish a physical hybrid AC/DC network solved through one coupled
  Jacobian.
- **Converters/DC grid:** Converter-like DER and power-electronic objects exist, but they are not evidence of
  a general multi-terminal DC grid plus converter-station PF engine.
- **Joint nonlinear AC/DC OPF:** No documented full nonlinear hybrid AC/DC OPF.
- **Critique:** OpenDSS is a serious nonlinear AC distribution simulator; it should not receive hybrid AC/DC
  credit merely because it contains DC lines, storage, or converter-related objects.

OpenDSS controls are rich but iterative/object-mode dependent rather than summarized by one solver compatibility
  contract; the control assessment is recorded in this dossier’s power-flow feature review.
