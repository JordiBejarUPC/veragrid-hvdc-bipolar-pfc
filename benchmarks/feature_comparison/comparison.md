# Open-source power-system software comparison

This matrix consolidates the dossier evidence. Ratings are deliberately strict: a feature is not treated as
complete because a project uses the same name. “Yes” means the dossier found implementation evidence at the
required level; “Partial” means materially narrower; “No” means absent or not established; and “Unknown”
means
the evidence was insufficient.

The decisive reference criterion is complete integrated engineering design: explicit domain and numerical
models, complete topology processing, nonlinear equations where claimed, inspectable controls, result
ownership, coherent API/GUI workflows, and validation evidence.

## Master comparison matrix

| Tool | Primary scope | Nonlinear AC PF | True nonlinear AC/DC PF | Joint nonlinear AC/DC OPF | Complete topology processing | Node-breaker | Dynamics / EMT | Optimization / planning | Other documented features | Compatibility / interoperability | GUI | Coding/API | Docs | Commercial validation | Overall position |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|---|
| **VeraGrid** | Integrated transmission and distribution studies | Yes | **Yes** | **Yes** | **Yes** | **Yes** | Partial-to-broad study coverage | OPF, time series, planning, contingencies | time series, contingencies, short circuit, estimation, imports/exports, controls | Broad: MATPOWER, PSS/E RAW, CIM/CGMES, UCTE, and other import/export paths | Integrated engineering GUI | Good, release-sensitive | Good | Indirect DIgSILENT PowerFactory DGS evidence; no complete direct matrix | Strongest integrated open candidate, especially in interoperability; still needs broad external validation |
| **MATPOWER** | Transmission PF, OPF, continuation, scheduling | Yes | No | No | Partial | No | No native EMT/dynamics suite | OPF, MOST scheduling, switching | CPF, transmission switching, custom constraints/elements, benchmark cases | MATPOWER case format; limited general conversion surface | None in core | Moderate; strong research transparency | Good | No verified commercial benchmark | Strong research reference, weak turnkey engineering workflow |
| **ANDES** | Python transient-stability and steady-state studies | Yes | Partial/unclear | No | Partial | Limited BUS_BREAKER | **Yes, RMS dynamics** | Limited optimization | CPF, events, machines, exciters, governors, stabilizers, plotting | PSS/E and pandapower interfaces; migration fidelity remains user responsibility | None as first-class GUI | Moderate for researchers | Good | No verified commercial benchmark | Promising dynamic-analysis tool, not a general suite |
| **pandapower** | Python static and distribution studies | Yes | Partial | Partial, backend-dependent | Partial | Partial | Limited study extensions | OPF, time series, controllers | three-phase PF, short circuit, estimation, controllers, converters, diagnostics | Broad converters: MATPOWER/PYPOWER, PowerFactory, CGMES/CIM, UCTE, OpenDSS, and others | No first-class engineering GUI | Moderate ergonomics, weak guarantees | Good | Documentation claim only; no reproducible corpus found | Useful static-study framework, materially below the complete standard |
| **OpenDSS** | Detailed unbalanced distribution simulation | Yes | No/partial | No | Partial | Partial | Limited dynamic extensions | Limited optimization and controls | meters, monitors, controls, fault studies, feeder reduction, scripting | Native text/object, COM/automation, circuit export, and reporting; semantics need checking | None in core | Mediocre; implicit state | Good but fragmented | No general verified benchmark found | Strong distribution engine, poor integrated UX |
| **DSS-Extensions / AltDSS** | OpenDSS-compatible embeddable engine | Yes | No/partial | No | Partial-to-yes for documented reduction | Partial | Inherited/specialized OpenDSS scope | Limited | Python/C++ bindings, OpenDSS compatibility, batch and embedding tools | OpenDSS compatibility plus native Python/C++ embedding | None | Moderate embedding API | Good | No systematic benchmark found | Better embedding surface, not a complete study platform |
| **GridLAB-D** | Unbalanced distribution and end-use simulation | Yes | No/partial | No | Partial | Partial | **Yes, time-domain distribution scope** | Limited controls and optimization | schedules, markets, appliances, protection-related objects, modules, events | GLM/model files, modules, schedules, and APIs; no broad utility-format bridge established | Poor/none in core | Mediocre | Good but uneven | No systematic benchmark found | Detailed distribution simulator, not a complete grid suite |
| **DPsim** | EMT, phasor, and real-time converter simulation | Yes, circuit-based | **Yes for converter-rich EMT/phasor cases** | No | Partial | No established full model | **Yes, core strength** | No documented AC/DC OPF | MNA, real-time execution, EMT/phasor switching, Python bindings | FMI/co-simulation and C++/Python interfaces; coupling semantics remain important | None as first-class system | Mediocre; build burden | Mediocre-to-good | No systematic benchmark found | Strong specialized EMT backend, not a universal solver |
| **Dynaωo** | Dynamic simulation with IIDM and Modelica models | Study/model-dependent | Partial-to-strong for supported models | No general core feature | Partial | **Yes in IIDM workflow** | **Yes, core strength** | Limited/static support | IIDM, Modelica models, events, initialization, XML schemas, NRT tests | IIDM, DYD, PAR, JOB, and XML file ecosystem; strongly file-oriented | Indirect | Poor-to-mediocre; file/job driven | Good for technical users | No verified commercial benchmark | Technically ambitious, operationally costly |
| **PowerModels.jl** | Mathematical PF/OPF formulation laboratory | Yes, formulation-dependent | Partial through extensions | **Yes through PowerModelsACDC** | Partial | No full documented model | No EMT suite | **Strong formulation and expansion research** | AC polar/rectangular, DC, LPAC, SOC, SDP, QC, multi-network, parsers | MATPOWER and PSS/E v33 parsers; parsing is not model equivalence | None | Moderate for optimization researchers | Good | No verified commercial benchmark | Excellent research laboratory, poor direct engineering product |
| **PowerModelsDistribution.jl** | Multiphase distribution optimization | Yes, formulation-dependent | No documented full hybrid capability | No documented full hybrid OPF | Partial | Partial | No EMT suite | **Strong distribution OPF research** | multiphase, branch-flow, bus-injection, relaxations, OpenDSS feeders | OpenDSS parsing and feeder cases; conversion fidelity requires validation | None | Moderate for formulation research | Mediocre-to-good | OpenDSS comparisons, not commercial-suite validation | Strong research framework, not a utility application |
| **PowerSystems.jl** | Typed power-system data/model layer | No standalone solver | No standalone capability | Delegated downstream | Partial | Not established | Delegated downstream | Data foundation for operations/planning | typed devices, topology metadata, time series, data validation, serialization | Ecosystem data/import conversions; exact format support is package-dependent | None | Moderate typed foundation | Good | No systematic benchmark | Strong infrastructure layer, not a solver |
| **PowerSimulations.jl** | Production cost, UC, dispatch, reserves | No core nonlinear PF | No | No core hybrid OPF | Partial | No primary workflow | Operations simulations, not EMT | **Strong operations/planning** | UC, reserves, rolling horizons, scenarios, JuMP formulations, results | PowerSystems.jl data layer, JuMP models, and result serialization | None | Moderate architecture, steep learning curve | Good | No systematic benchmark | Strong operations framework, not a nonlinear network solver |
| **PyPSA** | Energy-system planning and linear optimization | Yes, separate PF path | No for requested criterion | No documented full hybrid OPF | No | No | No EMT suite | **Strong planning, dispatch, UC, sector coupling** | storage, hydro, renewable time series, sector coupling, clustering, Linopy, solvers | Import/export utilities; broad workflow use, but format fidelity is schema-dependent | None in core | Moderate for planning; weak detailed-grid guarantees | Good | Comparable-software list only; no numerical benchmark | Excellent planning framework, routinely over-scored as a solver |
| **PYPOWER** | Legacy Python PF/OPF compatibility layer | Yes | No | No | Limited | No | No | Limited OPF | AC/DC OPF, continuation inherited from MATPOWER, cases, procedural tests | MATPOWER case-file compatibility; narrow legacy interchange surface | None | Mediocre legacy API | Mediocre | No systematic benchmark | Compatibility/research implementation, not a modern platform |
| **PSAT** | MATLAB/Octave PF, dynamics, FACTS/HVDC | Yes | Partial/legacy | No modern complete hybrid OPF established | Limited | No | **Yes, classical dynamic studies** | Limited OPF and placement | small-signal, transient stability, FACTS, HVDC, eigenanalysis, GUI studies | MATLAB/Octave data files and scripts; limited modern utility-format interoperability | Moderate teaching GUI | Mediocre | Mediocre | No current systematic benchmark | Historically useful academic tool with legacy limitations |
| **lightsim2grid** | High-performance PF backend | Yes | No | No | No | No | No | No standalone optimization | C++ sparse backend, Grid2Op integration, AC/DC modes, high-throughput PF | Grid2Op/Python integration; no broad engineering-format layer | None | Moderate backend API, poor standalone UX | Good for backend use | No direct comparison found | Useful accelerator, not a study application |
| **rapidPF** | Distributed/parallel PF research | Yes, narrow | No | No | No complete implementation | No | No | No | distributed partitioning, parallel PF, research experiments | Research data/examples; no broad utility-format interoperability | None | Mediocre research API | Mediocre | No direct comparison found | Narrow research implementation |
| **InterPSS** | Java power-system analysis framework | Yes | Unknown/partial | Not established | Partial | Partial/unclear | Study-dependent | PF/OPF and extensions | Java plugins, data import, PF, dynamics, stability, web integrations | Import/export parsers and plugins; breadth and semantic fidelity are unclear | Mediocre/unclear | Moderate for Java developers | Mediocre | No systematic benchmark found | Potentially broad, insufficiently evidenced |
| **OpenIPSL** | Modelica dynamic-model library | Model-dependent | Partial model-library capability | No | Limited/solver-dependent | Partial | **Yes, dynamic models** | No native OPF | Modelica components, initialization, events, phasor dynamics, library tests | Modelica library/tool formats; interoperability depends on the Modelica toolchain | Delegated to Modelica tools | Mediocre-to-moderate | Good | No verified commercial benchmark | Valuable model library, not a study application |
| **OpenModelica** | General Modelica compiler and environment | Model-dependent | Model-dependent | No native platform feature | Generic equation reduction only | No platform feature | **Yes, if external models provide it** | No native grid optimization | compiler, FMI, symbolic processing, simulation runtime, OMEdit | Modelica, FMI, and generic import/export; grid semantics come from external libraries | Moderate development GUI | Moderate for modelers | Good | No platform-wide benchmark | General modeling platform, not a grid solver |
| **Calliope** | Energy-system capacity planning | No | No | No | No | No | No | **Strong capacity-expansion optimization** | capacity expansion, dispatch, storage, time resolution, regional aggregation | Configuration and tabular energy-model data; no electrical utility-format bridge | None | Moderate for planners | Good | No direct comparison | Useful energy planner, not an electrical solver |
| **oemof** | Modular energy-system optimization | No | No | No | No | No | No | **Strong component/time-series optimization** | component graphs, time series, storage, dispatch, investment, solver backends | Python component and time-series data workflows; no broad electrical-format bridge | None in core | Moderate modularity | Good | No direct comparison | Energy optimization ecosystem, not a PF platform |
| **SpineOpt** | Temporal and stochastic energy optimization | No | No | No | No | No | No | **Strong scenario and planning workflow** | stochastic scenarios, temporal resolution, investment, dispatch, constraints | Spine data/configuration ecosystem; no native electrical utility-format bridge | Indirect | Moderate workflow structure | Good | No direct comparison | Planning model, not a network-analysis replacement |
| **Switch** | Long-term energy-system planning | No | No | No | No | No | No | **Strong capacity expansion planning** | Pyomo planning, policy constraints, transmission expansion, representative periods | Planning input files and Pyomo data; no native electrical utility-format bridge | None | Moderate for planning researchers | Good | No direct comparison | Planning optimizer, not a nonlinear grid solver |
| **EnergyModelsX** | Julia energy-system optimization packages | No common standalone solver | No common capability | Not established | No common implementation | No | No | Strong package-specific optimization | JuMP packages, carriers, storage, investment, time series, package composition | Package-specific Julia data models; no unified utility-format interface | None | Mediocre for newcomers | Mediocre | No direct comparison | Package ecosystem, not a unified electrical solver |
| **PyPSSE** | Ambiguous automation/integration name | Delegated to PSS/E | Delegated to PSS/E | Delegated to PSS/E | Delegated to PSS/E | Delegated to PSS/E | Delegated to PSS/E | Delegated to PSS/E | automation wrappers and file workflows only; independent features unverified | PSS/E file workflows delegated to the proprietary dependency | Delegated to PSS/E | Unknown as independent product | Unknown | Cannot assess independently | Must not be ranked as an independent open solver |
| **OpenEMTP** | Ambiguous project name | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown | unverified until exact project is identified | Unknown until the exact project and repository are identified | Unknown | Unknown | Nonexistent as a uniquely identified project | Unknown | Requires exact repository identification before comparison |

+## Meaning of the table columns and assessments

This chapter explains how to interpret the master matrix. The table is not a popularity ranking and it is not a
count of advertised features. It is an evidence-weighted comparison of engineering capability, implementation
quality, interoperability, and user experience.

### Tool

This is the project or software family being assessed. A project is only treated as an independent solver when
it contains, or clearly owns, the relevant numerical capability. Wrappers, data libraries, model libraries,
and ambiguous project names are kept in the matrix for completeness but are not given credit for capabilities
that belong to another product.

If the actual power-flow or optimization engine is external, the capability is marked as delegated rather than
attributed to the wrapper or library.

### Primary scope

This describes what the project is fundamentally designed to do. It prevents comparisons between tools that
operate at different abstraction levels.

Examples include integrated electrical analysis, transmission PF/OPF research, unbalanced distribution
simulation, EMT or transient-stability simulation, energy-system planning, and mathematical formulation
research.

A project is not penalized for specializing. It is penalized only when a specialized capability is presented
as evidence that the project is a general replacement for an integrated engineering suite.

### Nonlinear AC PF

This column asks whether the project has a real nonlinear alternating-current power-flow implementation.
The assessment expects nonlinear active and reactive power balance, voltage magnitude and angle variables,
device controls, operational limits where supported, and an explicit convergence or failure result.

The following do not automatically earn “Yes”:

- A linearized or DC approximation described broadly as AC/DC analysis.
- A separate post-processing PF disconnected from the main optimization model.
- A generic circuit or DAE engine without a documented grid PF workflow.
- A feature name without source evidence or a reproducible test path.

“Yes” means the dossier found a meaningful implementation. It does not mean every device, control combination,
initialization, or difficult case is commercially robust.

### True nonlinear AC/DC PF

This is the strict hybrid-network criterion. “AC/DC” means a joint nonlinear electrical model containing AC
network equations, DC network equations, and converter coupling in the same solve.

Credit requires evidence of several of the following, depending on the project’s scope:

- AC and DC voltage or current variables.
- Converter active and reactive controls.
- Converter loss equations.
- Droop or voltage-control equations.
- Current, voltage, or power limits.
- Coupled residual and Jacobian contributions.
- A solver path that assembles and solves the coupled problem.

The following are insufficient by themselves:

- AC buses plus an ideal link to a DC bus.
- A linear AC/DC PTDF or sensitivity calculation.
- A DC OPF followed by an independent AC PF.
- An EMT model that can connect AC and DC circuits but has no static PF contract.

“Partial” means the project has some converter, HVDC, or AC/DC behavior but not the complete requested static
nonlinear hybrid workflow. “Delegated” means the capability belongs to an external dependency.

### Joint nonlinear AC/DC OPF

This column asks whether AC and DC variables participate in one nonlinear optimal-power-flow formulation.
The OPF must contain the coupled electrical equations and decision variables, rather than optimize a linear
approximation and validate it afterward with a separate PF.

Credit requires source evidence for a coupled formulation, such as DC-bus variables, converter equalities,
converter inequalities, AC nodal balances, HVDC dispatch variables, and compatible derivatives or solver
residuals. “Partial” covers extensions, restricted converter models, or selected formulations.

### Complete topology processing

This column evaluates whether the project can move from detailed connectivity to a solver-ready topology while
preserving references and results. The complete workflow includes:

1. Detailed connectivity or node-breaker interpretation.
2. Reduction of reducible branches or zero-impedance connectivity.
3. Detection of electrically separated islands.
4. Creation of mapped island or subcircuit problems.
5. Independent solution of supported islands.
6. Reassembly of results into the original model and indexing.

The exact internal sequence may differ, but all responsibilities must be addressed for “Yes.” Bus clustering,
temporal aggregation, graph utilities, switch flags, branch status, or line aggregation alone are not complete
topology processing.

“Partial” means some topology operations exist but the complete reduction/island/result workflow is not
established. “No” means the project is fundamentally bus/branch, planning-region, or component-graph based.

### Node-breaker

This column asks whether the project represents connectivity at breaker and connectivity-node level, rather
than only as an already-collapsed bus/branch network.

A “Yes” normally requires explicit switch or breaker semantics, connectivity-node or equivalent objects,
topology derivation into buses, and preservation of equipment relationships. Importing or exporting a
node-breaker format without using its topology semantics is not enough.

“Partial” covers switch flags, breaker-like objects, or format-specific handling that does not establish a
complete node-breaker model. “Delegated” means the feature belongs to an external engine or another library.

### Dynamics / EMT

This column records whether dynamic simulation is a primary capability and identifies its class:

- **RMS dynamics:** transient stability, machines, exciters, governors, stabilizers, and events.
- **EMT:** electromagnetic-transient or circuit-level time-domain simulation.
- **Time-domain distribution:** dynamic distribution or end-use simulation without necessarily being an EMT
  transmission engine.
- **Model-library capability:** dynamic equations exist, but the project is not a complete study application.

Dynamic capability does not imply static nonlinear AC/DC PF or AC/DC OPF. A static solver is not penalized for
lacking EMT when EMT is outside its stated scope; the distinction prevents unlike tools being mistaken for
substitutes.

### Optimization / planning

This column summarizes optimization beyond a single PF solve. It can include AC or DC OPF, unit commitment,
economic dispatch, capacity expansion, investment decisions, transmission switching, reserves, production-cost
simulation, storage, and multi-period or stochastic planning.

The assessment is formulation-sensitive. Linear planning optimization is useful, but it is not equivalent to
nonlinear AC or nonlinear hybrid AC/DC optimization. A broad optimization feature list also does not prove that
all device models can participate in every formulation.

“Strong” in this column means strong within the stated planning or formulation scope. It does not mean that the
project meets the complete integrated engineering standard.

### Other documented features

This column collects important capabilities that would make the main matrix unreadably wide. It can include:

- Continuation PF and voltage-collapse analysis.
- Three-phase or unbalanced PF.
- Short-circuit calculation.
- State estimation.
- Contingency analysis.
- Controllers, protection, or events.
- Storage, hydro, renewable, heat, gas, and transport models.
- Solver backends, formulation relaxations, clustering, statistics, or plotting.
- Co-simulation, FMI, real-time execution, or specialized research workflows.

These entries are descriptive, not automatic quality awards. Each feature still requires the detailed critique
and source audit in its project dossier.

### Compatibility / interoperability

This column measures the ability to exchange usable models with other tools and data ecosystems. Compatibility
counts as an engineering feature because it reduces migration cost, enables round trips, supports independent
validation, and allows organizations to reuse existing cases.

The assessment considers:

- Number and importance of supported formats.
- Import and export direction.
- Preservation of topology, devices, controls, units, and identifiers.
- Round-trip behavior.
- Conversion into and out of the native model.
- Reproducible fixtures and tests.

“Broad” means multiple significant formats are supported and the workflow is practically useful. “Moderate”
means useful but narrower or more conversion-sensitive. “Limited” means a native case format or a small parser
surface. A format name, parser, or website compatibility list does not prove semantic fidelity or numerical
equivalence.

VeraGrid receives additional credit because its repository contains runnable round-trip benchmarks for
CIM/OpenDSS, PSS/E RAW/RAWX, MATPOWER, UCTE, CGMES, pandapower, and powsybl workflows. These tests verify
format-specific structural or electrical preservation criteria, but do not establish agreement with every solver.

### GUI

This column evaluates the user-facing engineering application, not merely plotting or notebook support. It
considers network editing, schematic or topology visualization, study configuration, switch-state visibility,
result navigation, scenario management, and import/export feedback.

“Integrated engineering GUI” means the interface participates in the same model and study workflow as the
solver. “Moderate” may describe a teaching or model-development interface. “None” means users assemble the
workflow through scripts, files, notebooks, or external applications.

### Coding/API

This column evaluates programming experience and architectural safety. It considers:

- Explicit domain objects and relationships.
- Separation between source models and numerical representations.
- Clear input and result ownership.
- Type, unit, and state guarantees.
- Study configuration and failure contracts.
- Reproducibility of repeated, parallel, and time-series runs.
- Extension points for devices, formulations, solvers, and result types.
- Discoverability and error messages.

“Good” is reserved for an implementation that meets the complete engineering standard for its relevant scope.
“Moderate” means useful and structurally sound in a narrower workflow but materially below that standard.
“Mediocre” means useful algorithms exist but state, guarantees, composability, or validation are weak.
“Poor” means the user must manually coordinate files, indices, state, conversions, or failure interpretation.

### Docs

This column evaluates documentation quality independently from software quality. It considers installation,
conceptual explanations, API and model references, solver descriptions, examples, limitations, developer
documentation, and release information.

“Good” documentation means the project explains intended behavior well enough for users to investigate and
operate it. It does not imply a good solver. “Mediocre” means information exists but is fragmented, stale,
incomplete, or difficult to connect to actual workflows. “Nonexistent” means no stable authoritative
documentation was identified.

### Commercial validation

This column is stricter than compatibility. It asks whether reproducible numerical tests or simulations
compare the project with commercial software such as PSS/E or DIgSILENT PowerFactory.

The strongest evidence includes identical or explicitly equivalent cases, specified model conversion, both tools
solving the case or authoritative result files from both, compared voltages/flows/controls/objectives/residuals,
and published tolerances with reproducible scripts or fixtures.

The following are not commercial validation:

- A website listing commercial tools as comparable.
- Reading or writing a commercial file format.
- Using common IEEE or public benchmark cases.
- Naming a proprietary solver as a dependency.
- A manual comparison without reproducible cases and numerical results.

“No verified benchmark found” means the reviewed evidence did not justify a positive claim. It does not prove
numerical incorrectness. “Indirect evidence” means a related validation exists, such as reconstructing a model
from a commercial export, but the two solvers were not directly compared.

### Overall position

This is a concise professional judgement derived from the preceding columns and the full dossier. It is not an
arithmetic average. A project can be excellent for EMT, planning, formulation research, or distribution feeders
while still being a poor replacement for an integrated nonlinear electrical analysis platform.

The overall position considers:

- Whether the actual scope matches the intended use.
- Whether strongest features are implemented or merely documented.
- Whether topology, controls, results, and failures are handled coherently.
- Whether interoperability is practical and tested.
- Whether coding and GUI experience support reproducible engineering work.
- Whether independent or commercial numerical validation exists.

The reference-standard candidate is rated highest only where source and benchmark evidence justify it. Even that
rating is not a claim of universal correctness or commercial equivalence; known source debt, unsupported
combinations, and missing direct commercial benchmark matrices remain recorded in its dossier.


## Feature interpretation

| Feature | Complete-standard interpretation | Frequent false positive rejected by this comparison |
|---|---|---|
| Nonlinear AC PF | Nonlinear voltage, angle, active/reactive balance, controls, limits, and explicit convergence behavior | Calling a linearized or decoupled approximation “AC” without qualification |
| True nonlinear AC/DC PF | Joint nonlinear AC and DC network equations with converter variables, controls, losses/limits, and coupled solution | Merely having AC buses plus DC links, or a linear AC/DC PTDF |
| Joint nonlinear AC/DC OPF | AC/DC variables and equations participate in the same nonlinear optimization formulation | Running a linear DC OPF and a separate AC PF afterward |
| Complete topology processing | Node-breaker or equivalent connectivity processing, reducible-branch reduction, island detection, island solving,<br>stable mappings, and result reassembly | Bus clustering, graph utilities, switch flags, or line aggregation alone |
| Node-breaker | Explicit connectivity/switch semantics that can derive bus-breaker topology without losing references | A branch status flag in a bus/branch model |
| Compatibility / interoperability | Multiple documented import/export formats with explicit topology, device, unit, and result mappings | A parser, file reader, or name in a compatibility list without semantic-fidelity evidence |
| Commercial validation | Reproducible numerical simulations or tests against commercial software with cases and result evidence | A website listing PSS/E or PowerFactory as comparable software |
| Good implementation quality | The complete engineering standard across architecture, feature behavior, failure handling, and validation | A broad feature list, many algorithms, or good documentation alone |

## Evidence and limitations

Every row is a synthesis of the corresponding dossier, which contains the project documentation links, source
audit status, implementation critique, topology assessment, control discussion, user-experience valuation, and
commercial-validation judgment. “Source-confirmed” means the audited repository contains the relevant code path;
it does not mean that every model combination is numerically correct.

Compatibility is counted as an engineering feature because it reduces migration cost, enables round trips, and
allows comparison with established data ecosystems. It is scored separately from numerical fidelity: a broad
format list is valuable, but only round-trip tests and study-result comparisons establish semantic equivalence.

The matrix therefore separates three claims that are often incorrectly conflated:

- **Documented:** the project claims or describes the capability.
- **Source-confirmed:** the audited source contains an implementation path matching the claim.
- **Validated:** reproducible numerical evidence supports the implementation, including against commercial
  software when that comparison is claimed.

The absence of commercial validation in this table is not a claim that a project is numerically wrong. It means
that the reviewed evidence did not justify claiming commercial-equivalent results.
