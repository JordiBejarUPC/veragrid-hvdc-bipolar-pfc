# Dynaωo

## Evidence-based professional assessment

Dynaωo documentation identifies DynaFlow, DySym, DynaWaltz, DynaSwing,
DynaWave, C++/Modelica models, validated examples, job files, and node-breaker
API concepts. That supports a high technical-scope assessment for stability and
converter research.

The documented installation and model workflow spans multiple tools and
artifacts, so the UX burden is evidence-based rather than speculative. The
documented public execution path is job-file driven: a simulation is launched
from a `.jobs` file referencing IIDM, DYD, PAR, and output files. Sources:
[project documentation](https://dynawo.github.io/docs/),
[repository](https://github.com/dynawo/dynawo), and
[functional
  documentation](https://github.com/dynawo/dynawo/blob/master/documentation/functionalDoc/functionalDoc.tex).

- **Class:** C++/Modelica open-source power-system simulation suite.
- **Scope:** Steady state, short circuit, long-term stability, short-term stability, and quasi-EMT studies.
- **Architecture:** Model/solver separation with C++ and Modelica models; DynaFlow, DySym, DynaWaltz,
  DynaSwing, and DynaWave.
- **Strengths:** Broad dynamic coverage, validated models, and explicit hybrid architecture.
- **Cautions:** Build and model preparation are heavier than basic Python PF packages; the supported user
  workflow is file/job driven rather than a direct in-process library API.
- **Official docs:** [Repository](https://github.com/dynawo/dynawo) · [Modelica
  guide](https://build.openmodelica.org/Documentation/Dynawo.UsersGuide.html)

## Documented feature inventory

DynaFlow steady state; DySym short circuit; DynaWaltz long-term stability; DynaSwing short-term stability;
  DynaWave quasi-EMT; Modelica and C++ models; algebraic-differential equation simulation; events and
  automata;
  generators, machines, controls, transformers, HVDC, renewables, loads, network equations; contingency,
  voltage-margin, and critical-clearing-time algorithms; XML/job interfaces; validated examples; Linux/Windows
  distributions; OpenModelica integration.

## Documentation quality

**Good for technical users, mediocre for turnkey users.** The repository, generated Modelica docs, functional
  documentation, examples, and build guides are substantial, but installation and data preparation are
  complex.

## Comparison with commercial software

**No verified commercial benchmark found.** Dynaωo’s models target industry-relevant stability studies, but
  the reviewed official docs do not provide simulation or test-result agreement against PSS/E or PowerFactory.

## Topology reduction and node-breaker handling

- **Complete topology processing:** Partial. IIDM topology processing calculates buses from switches and
  supports topology changes/islands, but the reviewed docs do not establish all five strict stages, especially
  generic result reassembly.
- **Node-breaker:** Yes. The official API exposes node-breaker topology views and switch state handling at
  voltage levels, alongside calculated bus topology.

## User experience valuation

- **Coding/API: Poor to mediocre.** The C++/Modelica split and explicit job layer may isolate implementation
  concerns, but impose multiple languages, build systems, model formats, and configuration surfaces on users.
  The official run instructions invoke a command with a `.jobs` file; the reviewed public documentation does
  not establish a supported in-process library workflow. That is a maintenance architecture, not a good
  end-user API.
- **GUI: Mediocre/indirect.** OpenModelica tools can inspect Modelica models, but Dynaωo is primarily a
  batch/job-driven suite rather than an integrated engineering GUI.

## Critical feature review

## Architecture and implementation-quality critique

Dynaωo has a technically deliberate model/simulation architecture, with explicit jobs, Modelica components,
and C++ numerical services. That separation is valuable for maintainers but costly for users: multiple schemas,
languages, build systems, and process boundaries increase integration and debugging friction. It is a serious
simulation platform, but the documented public interface is a file/job contract rather than a direct library
contract. Internal C++ classes should not be treated as a supported application API without explicit evidence.
Sources: [input-file specification][dynawo-input] and [run instructions][dynawo-run].

[dynawo-input]: https://github.com/dynawo/dynawo/blob/master/documentation/configuringDynawo/DynawoInputFiles.tex
[dynawo-run]: https://github.com/dynawo/dynawo/blob/master/README.md

## Source-claim audit

- **Source-confirmed:** DynaFlow, DySym, DynaWaltz, DynaSwing, DynaWave, Modelica/C++ model libraries, XML
  schemas, `.jobs` examples, and non-regression tests are present in the source tree.
- **Narrower than the inventory wording:** The public execution path is job/file driven. Internal C++ classes
  and libraries exist, but the audited documentation and examples do not establish a supported in-process user
  API.
- **Not source-confirmed:** Commercial-software numerical validation, a unified GUI, and a complete topology
  processing pipeline with general result reassembly.
[Audited source repository](https://github.com/dynawo/dynawo)

- **DynaFlow steady state:** Useful dedicated static engine; less familiar to users than MATPOWER/PSS/E
  workflows.
- **DynaWaltz/DynaSwing:** Serious dynamic-study scope; setup, model validation, and solver configuration are
  demanding.
- **DynaWave quasi-EMT:** Important for converter-heavy research; quasi-EMT is not interchangeable with full
  EMT.
- **C++/Modelica separation:** Architectural benefit for maintainers, but a user-experience liability: users
  cross C++, Modelica, generated artifacts, job files, and tool-specific configuration. The split increases
  setup, debugging, and model-porting cost.
- **Node-breaker/IIDM:** Genuine topology capability; verify exact data conversion and result reconstruction
  in the target release.
- **Contingency/margin/CCT tools:** Valuable higher-level algorithms; official roadmap/status makes release
  pinning essential.

## Bottom-line assessment

**Technically ambitious but user-hostile.** Dynaωo has serious dynamic and node-breaker ambitions, yet its
  multi-language, multi-artifact workflow imposes a high operational cost. It is a specialist
  research/industry-engineering platform, not an easy replacement for commercial tools.

Dynaωo’s converter and HVDC controls are model/tool dependent; the control assessment is recorded in this
  dossier’s power-flow feature review.

## True nonlinear AC/DC hybrid capability

- **Status:** Partial to strong for supported Dynaωo models; exact static/Jacobian coverage must be verified
  per release.
- **Nonlinear coupled AC/DC PF:** DynaFlow and the model library document HVDC/converter models and physical
  DC lines; the complete coupled static solver/Jacobian contract is not summarized in one public feature
  matrix.
- **Converters/DC grid:** VSC/LCC and AC/DC voltage/active-power controls are documented, including physical
  DC-line models.
- **Joint nonlinear AC/DC OPF:** Not established as a general Dynaωo core feature; do not infer it from
  dynamic converter models.
- **Critique:** Technically credible hybrid models, but separate static, dynamic, and control paths make “full
  AC/DC” a release/model-specific claim.
