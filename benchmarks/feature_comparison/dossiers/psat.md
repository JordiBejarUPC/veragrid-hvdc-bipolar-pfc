# PSAT

## Evidence-based professional assessment

PSAT’s documented scope covers classical power flow, continuation, OPF,
small-signal, and transient-stability studies in MATLAB/Octave. That supports
an academic and educational assessment for classical models.

The available project material does not provide the same current documentation,
release, or validation evidence as newer platforms in this set. Sources:
[project page](https://faraday1.ucd.ie/psat.html) and
[repository mirror](https://github.com/Sinan81/PSAT).

- **Class:** MATLAB/Octave power-system analysis toolbox.
- **Scope:** Power flow, continuation, OPF, small-signal analysis, and transient stability.
- **Architecture:** GUI and scriptable functions around classical transmission models and benchmark cases.
- **Strengths:** Broad academic coverage in a familiar environment.
- **Cautions:** Verify current maintenance, supported versions, and license before treating it as an active
  peer.
- **Official sources:** [Project page](https://faraday1.ucd.ie/psat.html) · [Repository
  mirror](https://github.com/Sinan81/PSAT)

## Documented feature inventory

Power flow; continuation power flow; OPF; short-circuit analysis; small-signal/eigenvalue analysis; transient
  stability; synchronous machines; exciters; governors; stabilizers; FACTS; HVDC; two-area and benchmark
  systems; GUI; MATLAB/Octave scripting; plotting and reporting; data-file workflows.

## Documentation quality

**Mediocre.** A manual and project material exist, but currentness, release cadence, and coverage are less
  clear than for MATPOWER or current Python/Julia projects.

## Comparison with commercial software

**No current systematic official comparison found.** Its academic benchmark cases may overlap with commercial
  tools, but that is not evidence of commercial validation.

## Topology reduction and node-breaker handling

- **Topology reduction:** Limited. Bus/branch switching and study-specific network changes are possible; no
  dedicated reduction workflow was found.
- **Node-breaker:** No documented native node-breaker model.

## User experience valuation

- **Coding/API: Mediocre.** MATLAB scripts and data files are approachable, but the older architecture and
  unclear maintenance reduce guarantees for new applications.
- **GUI: Moderate for teaching, dated for engineering.** The GUI exposes common studies, but it is not comparable
  to modern integrated commercial study-management interfaces.

## Critical feature review

## Architecture and implementation-quality critique

PSAT’s MATLAB/Octave toolbox structure is accessible for teaching and small studies, with a GUI around classical
analysis routines. The older script/data architecture provides weaker encapsulation, result provenance, and
maintenance guarantees than current object-oriented or typed model systems. Current production suitability is
therefore limited by maintenance evidence as much as by numerical scope.
[Project page](https://faraday1.ucd.ie/psat.html)

- **PF/CPF/OPF:** Broad academic coverage; age and maintenance uncertainty reduce confidence for modern
  studies.
- **Small-signal analysis:** Useful teaching/research capability; depends on model parameter correctness and
  numerical conventions.
- **Transient stability:** Valuable classical models; not evidence of current inverter-rich or commercial
  model coverage.
- **GUI/scripts:** Accessible in MATLAB/Octave; ecosystem and release friction are higher than current Python
  tools.

## Bottom-line assessment

**Useful educational legacy toolbox, weak current production candidate.** PSAT covers many classical studies,
  but uncertain maintenance, dated UX, and limited modern topology/inverter/commercial validation reduce its
  practical ranking.

## True nonlinear AC/DC hybrid capability

- **Status:** Partial/legacy.
- **Nonlinear coupled AC/DC PF:** Classical AC and HVDC/FACTS models exist, but a modern integrated hybrid
  AC/DC PF with a documented joint Jacobian is not established.
- **Converters/DC grid:** HVDC models are not equivalent to a modern multi-terminal converter/DC-grid
  formulation.
- **Joint nonlinear AC/DC OPF:** Not documented as a complete modern hybrid capability.
- **Critique:** Treat “HVDC support” as model support, not proof of the requested real deal.

## Source-claim audit

- **Repository-described:** The repository mirror presents MATLAB/Octave scripts for classical PF, OPF, dynamics,
  and model components.
- **Source audit status:** The mirror source was not yet inspected in this pass, and the official project page
  timed out during direct retrieval.
- **Not source-confirmed:** Commercial numerical validation and a current production-grade GUI workflow.
[Repository mirror](https://github.com/Sinan81/PSAT)
