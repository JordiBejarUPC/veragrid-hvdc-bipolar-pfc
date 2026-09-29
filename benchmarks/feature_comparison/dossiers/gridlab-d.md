# GridLAB-D

## Evidence-based professional assessment

GridLAB-D documentation identifies three-phase unbalanced power flow, end-use
loads, markets, modules, Python API support, and simulation over disparate time
scales. That supports a strong assessment for detailed distribution and
smart-grid simulation.

It does not support treating GridLAB-D as a compact PF/OPF library: modules,
schedules, and model files are central to behavior, and the reviewed material
does not establish full hybrid AC/DC PF/OPF. Sources:
  [introduction](https://gridlab-d.readthedocs.io/en/latest/docs/0.0%20-%20GridLAB-D%E2%84%A2/0.1%20-%20Introduction/),
[modeling reference](https://gridlab-d.readthedocs.io/en/latest/), and
[project site](https://www.gridlabd.org/).

- **Class:** Modular agent-based distribution simulation platform.
- **Scope:** Three-phase unbalanced power flow, end-use loads, DER, controls, markets, and multi-timescale
  simulation.
- **Architecture:** Core plus dynamically loaded modules and object/property model files.
- **Strengths:** Detailed end-use and distribution co-simulation orientation; extensible modules.
- **Cautions:** Reproducibility depends on modules, schedules, solver flags, and model files.
- **Official docs:** [Documentation](https://gridlab-d.readthedocs.io/en/latest/) · [Project
  site](https://www.gridlabd.org/)

## Documented feature inventory

Three-phase unbalanced Newton-Raphson power flow; residential, commercial, and industrial end-use loads;
  climate/weather; schedules and loadshapes; generators; solar and wind; batteries and storage; inverters;
  markets; demand response; controllers; recorders/collectors; multi-timescale event scheduling; dynamic
  modules; Python API; command-line operation; module/plugin architecture; multithreading; examples and
  validation utilities.

## Documentation quality

**Good but uneven.** Current Read the Docs material covers installation, tutorials, modeling reference,
  modules, APIs, examples, architecture, and developer workflows; some older wiki material remains important.

## Comparison with commercial software

**No systematic official comparison found.** Its documented focus is detailed distribution and end-use
  simulation, while PSS/E and PowerFactory are not the primary reference implementations in the current docs.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Islanding, switch state, module-level topology, and simulation partitioning
  are supported; a single general-purpose network-reduction workflow is not a central documented feature.
- **Node-breaker:** Partial. Switch objects and breaker operations are modeled, but the standard workflow is
  object/phase based rather than a full CIM node-breaker topology database.

## User experience valuation

- **Coding/API: Mediocre.** The modular object language is expressive, but model files, modules, schedules,
  and timescales create a large implicit state space and a steep debugging burden.
- **GUI: Poor/none in the core.** The normal workflow is file/API based; visualization and model editing
  depend heavily on external tools.

## Critical feature review

## Architecture and implementation-quality critique

GridLAB-D’s module/object/schedule architecture is extensible, but behavior is distributed across modules,
solver objects, clocks, and configuration files. That makes ownership, initialization order, and result
provenance harder to reason about than in a typed analysis API. It is a flexible simulation kernel, not a
cohesive study-management model.
[Official documentation](https://gridlab-d.readthedocs.io/en/latest/)

## Source-claim audit

- **Source-confirmed:** Power-flow modules, distribution objects, schedules, weather-related modules, controls,
  recorders, event scheduling, plugins, multithreading, examples, and validation tests are present in the tree.
- **Narrower than the inventory wording:** Module presence does not establish consistent behavior across solver
  modes, timescales, or coupled controls; those combinations require case-specific tests.
- **Not source-confirmed:** Commercial-software numerical validation, complete topology processing, and a
  unified engineering GUI.
[Audited source repository](https://github.com/gridlab-d/gridlab-d)

- **Unbalanced distribution PF:** Detailed and useful, but model setup is more complex than a simple PF API.
- **End-use/building loads:** A major differentiator; increases calibration, data, and runtime burden.
- **Controls/markets:** Rich co-simulation behavior; hard to reproduce and validate across modules and
  timescales.
- **Module architecture:** Extensible, but dynamic modules create compatibility and documentation risk.
- **Multi-timescale simulation:** Broad scope; broad scope also makes numerical guarantees less uniform than
  in a focused PF solver.
- **Python/API tooling:** Helpful integration layer, not a substitute for validating the underlying model and
  schedule semantics.

## Bottom-line assessment

**Deep distribution and end-use simulator; difficult to operate and validate.** GridLAB-D is valuable when
  appliance/building behavior and multi-timescale interactions matter. Its complexity, modular runtime, weak
  GUI, and large calibration burden make it a poor general-purpose PF/OPF replacement.

GridLAB-D control support is module- and schedule-dependent; the control assessment is recorded in this dossier’s
  power-flow feature review.

## True nonlinear AC/DC hybrid capability

- **Status:** No/partial.
- **Nonlinear coupled AC/DC PF:** GridLAB-D provides nonlinear unbalanced AC distribution simulation, but the
  reviewed documentation does not establish a physical hybrid AC/DC network with one joint Jacobian.
- **Converters/DC grid:** DER/inverter objects are not equivalent to a multi-terminal DC-grid converter
  formulation.
- **Joint nonlinear AC/DC OPF:** No documented full capability.
- **Critique:** Detailed distribution and end-use simulation should not be mistaken for hybrid AC/DC
  transmission simulation.
