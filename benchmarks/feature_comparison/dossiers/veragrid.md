# GridCal / VeraGrid

## Evidence-based professional assessment

The documentation presents VeraGrid as a Python engine/GUI with static
analysis, optimization, topology processing, converters, and multiple study
drivers. Its topology documentation explicitly separates the source model from
the numerical snapshot and describes reduction, islands, subcircuits, solving,
and reassembly.

The evidence supports “strong open candidate requiring release-pinned
validation,” not automatic production proof. Sources: [official
  documentation](https://veragrid.readthedocs.io/),
[topology theory](https://veragrid.readthedocs.io/en/latest/md_source/topology.html#theory),
and [power-flow controls](https://veragrid.readthedocs.io/en/latest/md_source/power_flow.html).

- **Class:** Python power-system analysis platform with GUI and engine layers.
- **Scope:** Power flow, OPF, time series, contingency, short circuit, continuation, planning, and selected
  advanced studies.
- **Architecture:** Grid model classes and simulation drivers are shared by the GUI and Python API.
- **Strengths:** Broad integrated feature surface, GUI plus scriptable engine, native model/result inspection.
- **Cautions:** Pin the release when comparing features; GUI labels do not alone establish solver equivalence.
- **Official docs:** [VeraGrid documentation](https://veragrid.readthedocs.io/) ·
  [Repository](https://github.com/SanPen/VeraGrid)

## Documented feature inventory

GUI and Python engine; AC/DC power flow; Newton, fast-decoupled, linear, and specialized PF methods; OPF and
  nonlinear optimization; continuation power flow; time series; contingency analysis; short circuit; state
  estimation; clustering/reduction; topology and islanding; investment/planning studies; stochastic and
  nonlinear workflows; multi-grid studies; result plotting/export; MATPOWER, PSS/E RAW, CIM/CGMES, and other
  import/export paths; scripted simulation drivers.

## Documentation quality

**Good, with a moving-target caveat.** The official documentation has user-interface, installation, examples,
  simulation, engine, and API sections. Feature coverage and names should be checked against the target
  release.

## Comparison with commercial software

**Partial indirect evidence, but no complete direct commercial benchmark matrix.** The repository contains a
  DIgSILENT PowerFactory-exported DGS reconstruction test and extensive format round-trip benchmarks. The
  PowerFactory
  test does not execute both solvers on identical cases, so it is not direct solver-result validation. A complete
  feature-by-feature benchmark against PSS/E and PowerFactory remains unpublished.

## Topology reduction and node-breaker handling

- **Topology reduction:** Yes. Automatic topology processing reduces zero-impedance/reducible branches, finds
  islands, segments circuits, solves subcircuits, and reassembles results; GUI reduction can remove redundant
  branches.
- **Node-breaker:** Yes. The source implements ConnectivityNode-based CGMES import, node-breaker topology
  selection, PSS/E node-breaker import/export, and switch-to-topology conversion. The numerical solver then
  reduces the processed topology to its solver representation while preserving mappings.
- It deliberately performs reduction on a numerical snapshot rather than mutating the source model.

## User experience valuation

- **Coding/API: Good, with release churn risk.** The engine exposes domain objects, drivers, numerical
  snapshots, and import/export paths; the model/snapshot separation is a strong design choice. Broad scope and
  evolving APIs require version pinning and tests.
- **GUI: Good.** VeraGrid provides integrated grid editing, schematic inspection, numerical results, plots,
  topology operations, and study configuration. GUI completeness should still be judged study-by-study rather
  than by feature count.

## Critical feature review

- **AC/DC PF:** Broad algorithm coverage and proper numerical topology processing; release-specific behavior
  still needs benchmarks.
- **OPF/nonlinear optimization:** Wide research feature surface, but breadth increases solver/configuration
  complexity and does not equal commercial robustness.
- **Continuation, contingency, time series:** Valuable integrated studies; each driver needs independent
  convergence and result-validation tests.
- **Node-breaker/topology processing:** A genuine differentiator: reduction, islands, subcircuits, and
  reassembly are explicitly designed into the numerical-circuit workflow. Edge cases still need testing.
- **PSS/E/CIM interoperability:** Useful conversion/export paths; format compatibility does not prove semantic
  or numerical equivalence.
- **GUI and plotting:** Improves inspection and teaching; GUI breadth is not evidence of solver correctness.

## Source-claim audit

- **Source-confirmed:** `compile_numerical_circuit_at` compiles a `MultiCircuit` into a
  `NumericalCircuit`, including snapshot selection, topology-relevant controls, OPF results, and optional
  three-phase and grounding data. [Compiler source](../../src/VeraGridEngine/Compilers/circuit_to_data.py:2546)
- **Source-confirmed:** `process_reducible_branches` builds a bus map, deactivates reduced buses, propagates
  controls, and remaps branches, VSC, HVDC, loads, generators, batteries, and shunts. `split_into_islands`
  then finds islands and creates mapped island circuits.
  [Numerical circuit source](../../src/VeraGridEngine/DataStructures)
  File: `numerical_circuit.py`, around line 1134.
- **Source-confirmed:** The complete-support multi-island PF path calls topology processing, solves each island,
  and reassembles bus, branch, HVDC, and VSC results using original indices.
  [PF worker source](../../src/VeraGridEngine/Simulations/PowerFlow)
  File: `power_flow_worker.py`, around line 781.
- **Source-confirmed:** CGMES classes and parsers contain `ConnectivityNode` objects and terminal associations;
  file loading exposes `ConnectivityNode` versus `TopologicalNode` topology modes. RAW import creates buses from
  node-breaker nodes, and RAW export has an explicit node-breaker projection for supported versions.
  [CIM source](../../src/VeraGridEngine/IO/cim) · [File-open source](../../src/VeraGridEngine/IO/file_open.py)
  · [RAW source](../../src/VeraGridEngine/IO/raw)
- **Benchmark-confirmed compatibility:** The repository contains runnable round-trip checks for CIM/OpenDSS,
  PSS/E RAW/RAWX, MATPOWER, UCTE, CGMES, pandapower, and powsybl formats. The runners compare model structure,
  numerical-circuit equivalence, convergence, bus voltages, and branch flows according to each format’s criterion.
  [Round-trip benchmark README](../roundtrips/README.md)
- **Benchmark-confirmed external comparison:** A three-phase test reconstructs a feeder independently and
  compares it with a DIgSILENT PowerFactory-exported DGS model, including parameters and solved complex phase
  voltages. This validates import/model reconstruction against a PowerFactory export; it is not a direct
  execution of DIgSILENT PowerFactory and VeraGrid on identical cases with solver-result comparison.
  [Three-phase benchmark](../3ph_power_flow/ieee13_bus_test_feeder.py)
- **Important implementation caveat:** `topology_reduction_driver.py` also exposes an in-place `MultiCircuit`
  reduction path using bus merging and deletion. That destructive utility is distinct from the numerical-circuit
  PF path and must not be conflated with source-model-preserving topology processing.
  [Reduction source](../../src/VeraGridEngine/Simulations/Topology)
  File: `topology_reduction_driver.py`, around line 73.
- **Important maintenance caveat:** The PF worker contains a source TODO that flags result-merge placement as
  refactoring debt. It is not evidence of incorrect results, but it prevents an unqualified perfect rating.
- **Hybrid AC/DC qualification:** The source confirms dedicated nonlinear AC/DC PF equations and a coupled
  nonlinear AC/DC OPF formulation, not only linear AC/DC factors. The remaining uncertainty is release-level
  robustness across every converter control combination, which requires targeted numerical benchmarks.
- **Not source-confirmed:** A complete published commercial-software benchmark matrix covering every listed
  feature.
[Audited local source repository](/home/santi/Git/eRoots/VeraGrid/src)

## Bottom-line assessment

**The strongest candidate in this set for an integrated open-source engineering workflow.** Local source
  inspection confirms the central model-to-numerical boundary, topology reduction, island solving, result
  reassembly, nonlinear hybrid AC/DC PF, and nonlinear AC/DC OPF paths. Its main risks are breadth, release
  movement, incomplete commercial benchmark evidence, and the need to validate each study driver against
  authoritative results.

## True nonlinear AC/DC hybrid capability

- **Status:** Source-supported, with benchmark work still required for release-level confidence.
- **Nonlinear coupled AC/DC PF:** The source contains a full AC/DC formulation with VSC and HVDC unknowns,
  residual equations, converter controls, current limits, and Newton-style numerical solution paths.
  [AC/DC formulation source](../../src/VeraGridEngine/Simulations/PowerFlow/Formulations)
  File: `pf_full_acdc_with_negative_poles.py`, around line 465.
- **Converters/DC grid:** The source models DC buses, VSC pole variables, HVDC variables, converter losses,
  droop, voltage controls, and current limits. This is materially more than a linear DC approximation.
- **Joint nonlinear AC/DC OPF:** The nonlinear OPF formulation contains DC-bus variables, VSC equalities and
  inequalities, HVDC dispatch variables, AC nodal balances, and derivatives.
  [Nonlinear OPF source](../../src/VeraGridEngine/Simulations/OPF/Formulations)
  File: `ac_opf_problem.py`, around line 429.
- **Qualification:** The source establishes the formulation and coupling. It does not, by itself, establish
  commercial-equivalent robustness across every control combination; residual, Jacobian, limit, and benchmark
  tests are still required.

The documented [power-flow control table](https://veragrid.readthedocs.io/en/latest/md_source/power_flow.html)
  is reproduced as the basis for the individual control assessments in this dossier.
