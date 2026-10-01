# PowerModels.jl

## Evidence-based professional assessment

PowerModels.jl documents a JuMP framework that separates problem specifications
from network formulations, including AC, DC, LPAC, SOC, SDP, and QC families.
That supports a high assessment for formulation research and a low assessment
for turnkey engineering UX.

The design makes formulation and solver selection user-visible, so results
require mathematical and backend expertise. Sources: [official
  documentation](https://lanl-ansi.github.io/PowerModels.jl/stable/),
[repository](https://github.com/lanl-ansi/PowerModels.jl), and
[PowerModelsACDC documentation](https://electa-git.github.io/PowerModelsACDC.jl/stable/specifications/).

- **Class:** Julia/JuMP framework for power-network optimization formulations.
- **Scope:** AC/DC OPF, power flow, relaxations, and formulation research.
- **Architecture:** Model-agnostic network data transformed into alternative mathematical formulations.
- **Strengths:** Moderate formulation comparison and research extensibility.
- **Cautions:** Solver license/backend and formulation must be recorded; it is not a GUI or dynamic simulator.
- **Official docs:** [Documentation](https://lanl-ansi.github.io/PowerModels.jl/stable/) ·
  [Repository](https://github.com/lanl-ansi/PowerModels.jl)

## Documented feature inventory

Power flow; OPF; optimal transmission switching; transmission network expansion planning; AC polar and
  rectangular formulations; DC; LPAC; SDP, SOC, and QC relaxations; IV formulation; JuMP model generation;
  MATPOWER `.m` input; PSS(R)E v33 `.raw` input; baseline results; custom formulations and components; solver
  backend selection; multi-network and extension packages.

## Feature-by-feature implementation critique

- **Power flow — Useful formulation capability.** The framework exposes equations through JuMP, but users must
  choose and validate the formulation rather than call one universally defined solver.
- **AC OPF — Moderate research formulation.** It supports explicit nonlinear models, while convergence and local
  solution behavior remain solver-dependent.
- **DC OPF — Moderate approximation.** Transparent and scalable, but it omits nonlinear voltage and reactive limits.
- **Optimal transmission switching — Valuable research feature.** Its combinatorial nature makes scalability and
  solver configuration central risks.
- **Network expansion planning — Moderate mathematical framework.** It supports planning formulations, not a full
  engineering project or study-management workflow.
- **AC polar and rectangular formulations — Moderate comparative design.** Multiple formulations aid research, but
  increase the burden of choosing compatible constraints and interpreting results.
- **LPAC, SDP, SOC, QC, and IV formulations — Moderate methodological breadth.** These are valuable relaxations
  or alternatives, not interchangeable evidence of exact nonlinear network fidelity.
- **JuMP model generation — Moderate extensibility.** Explicit mathematical models are inspectable, but users can
  construct physically invalid or incomplete formulations.
- **MATPOWER and PSS/E import — Moderate interoperability.** Parsing is useful; it does not establish semantic or
  numerical equivalence with the source tools.
- **Baseline results — Moderate reproducibility aid.** Reference outputs help regression, but coverage is limited to
  the documented cases and formulations.
- **Custom formulations/components — Moderate research extension point.** Flexibility is high, while validation,
  units, and result ownership remain user responsibilities.
- **Solver selection, multi-network, and extensions — Moderate infrastructure.** The architecture is composable, but
  package and solver combinations increase reproducibility burden.

Sources: [official documentation](https://lanl-ansi.github.io/PowerModels.jl/stable/) and
[official repository](https://github.com/lanl-ansi/PowerModels.jl).

## Source-claim audit

- **Source-confirmed:** PF/OPF tests, AC polar and rectangular formulations, DC/LPAC/SOC/SDP/QC/IV model code,
  JuMP generation, MATPOWER and PSS/E parsing, multi-network support, and extension hooks are present in `src/`
  and `test/`.
- **Narrower than the inventory wording:** Relaxations and alternative formulations are separate mathematical
  models; their presence does not establish exact nonlinear feasibility or one uniform solver behavior.
- **Not source-confirmed:** Commercial-software numerical validation, complete topology processing, a GUI, and
  a complete nonlinear hybrid AC/DC OPF in the core package.
[Audited source repository](https://github.com/lanl-ansi/PowerModels.jl)

## Documentation quality

**Good.** Official docs include quick start, network model specification, formulation references, developer
  guidance, examples, and baseline results.

## Comparison with commercial software

**No verified commercial benchmark found.** It supports PSS(R)E v33 data import and common benchmark
  formulations. That is interoperability, not proof that numerical results match PSS/E or DIgSILENT PowerFactory.
  No systematic commercial validation was found in the reviewed official material.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Network switching and expansion formulations exist; formulation-level
  reduction or relaxation is supported, but no general node-reduction pipeline is the core documented feature.
- **Node-breaker:** No full documented substation node-breaker model; PSS/E input is primarily interpreted
  into the framework’s bus/branch network model.

## User experience valuation

- **Coding/API: Moderate for optimization researchers, poor for casual engineering users.** JuMP and formulation
  separation are clean and powerful, but users must understand Julia, mathematical programming, formulations,
  and solver diagnostics.
- **GUI: None.** It is a programmable modeling framework with no first-class engineering GUI.

## Critical feature review

## Architecture and implementation-quality critique

PowerModels.jl has a strong mathematical architecture: data, formulations, transformations, and solvers are
explicitly separated through JuMP. That is excellent for formulation research, but it is not a complete
engineering data model or study workflow. Users must manage formulation validity, transformations, results,
and scenario isolation themselves.
[Official documentation](https://lanl-ansi.github.io/PowerModels.jl/stable/)

- **PF/OPF specifications:** Clean research abstraction; users still need to understand formulation and solver
  behavior.
- **AC/DC/LPAC formulations:** Moderate comparison laboratory; formulations are not interchangeable in
  accuracy or feasibility.
- **SDP/SOC/QC relaxations:** Valuable bounds and scalable approximations; a relaxed optimum is not
  automatically AC-feasible.
- **OTS/TNEP:** Useful optimization research models; discrete decisions and solver complexity can dominate
  practical value.
- **MATPOWER/PSS/E input:** Moderate interoperability; parsing a PSS/E file is not equivalence to PSS/E’s model
  library.

## Bottom-line assessment

**Excellent formulation laboratory; poor direct engineering application.** PowerModels.jl is valuable when the
  question is “which mathematical formulation or relaxation solves this problem?” It is the wrong tool to
  judge
  by GUI, turnkey data management, node-breaker operations, or commercial study workflow.

## True nonlinear AC/DC hybrid capability

- **Status:** No in core; partial with the separate PowerModelsACDC ecosystem.
- **Nonlinear coupled AC/DC PF:** Core PowerModels is primarily AC/DC formulation research. PowerModelsACDC
  documents nonlinear DC-grid formulations and AC/DC converters in coupled PF models.
- **Converters/DC grid:** Available through the dedicated extension, including VSC/LCC converter
  representations and DC-network formulations.
- **Joint nonlinear AC/DC OPF:** Yes through PowerModelsACDC for supported formulations, but this is an
  extension/package-specific capability, not a default core PowerModels promise.
- **Critique:** Moderate mathematical candidate if the extension, formulation, solver, and converter equations
  are pinned. Do not score every PowerModels installation as hybrid AC/DC capable.
  [PowerModelsACDC](https://electa-git.github.io/PowerModelsACDC.jl/stable/specifications/)

PowerModels controls are formulation- and extension-dependent rather than one fixed PF solver contract; the
  control assessment is recorded in this dossier’s power-flow feature review.
