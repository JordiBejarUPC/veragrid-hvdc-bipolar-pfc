# Open-source power-system software comparison

This matrix consolidates the dossier evidence. Ratings are deliberately strict: a feature is not treated as
complete because a project uses the same name. “Yes” means the dossier found implementation evidence at the
required level; “Partial” means materially narrower; “No” means absent or not established; and “Unknown”
means
the evidence was insufficient.

The decisive reference criterion is complete integrated engineering design: explicit domain and numerical
models, complete topology processing, nonlinear equations where claimed, inspectable controls, result
ownership, coherent API/GUI workflows, and validation evidence.

## Comparative profiles

Each profile uses the same columns as the original matrix, but presents them as readable list items.

### VeraGrid

- **Primary scope:** Integrated transmission and distribution studies
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** **Yes**
- **Joint nonlinear AC/DC OPF:** **Yes**
- **Complete topology processing:** **Yes**
- **Node-breaker:** **Yes**
- **Dynamics / EMT:** Partial-to-broad study coverage
- **Optimization / planning:** OPF, time series, planning, contingencies
- **Other documented features:** time series, contingencies, short circuit, estimation, imports/exports, controls
- **Compatibility / interoperability:** Broad: MATPOWER, PSS/E RAW, CIM/CGMES, UCTE, and other import/export paths
- **GUI:** Integrated engineering GUI
- **Coding/API:** Good, release-sensitive
- **Docs:** Good
- **Commercial validation:** Indirect DIgSILENT PowerFactory DGS evidence; no complete direct matrix
- **Overall position:** Strongest integrated open candidate, especially in interoperability; still needs broad external
  validation

### MATPOWER

- **Primary scope:** Transmission PF, OPF, continuation, scheduling
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Partial
- **Node-breaker:** No
- **Dynamics / EMT:** No native EMT/dynamics suite
- **Optimization / planning:** OPF, MOST scheduling, switching
- **Other documented features:** CPF, transmission switching, custom constraints/elements, benchmark cases
- **Compatibility / interoperability:** MATPOWER case format; limited general conversion surface
- **GUI:** None in core
- **Coding/API:** Moderate; strong research transparency
- **Docs:** Good
- **Commercial validation:** No verified commercial benchmark
- **Overall position:** Strong research reference, weak turnkey engineering workflow

### ANDES

- **Primary scope:** Python transient-stability and steady-state studies
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** Partial/unclear
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Partial
- **Node-breaker:** Limited BUS_BREAKER
- **Dynamics / EMT:** **Yes, RMS dynamics**
- **Optimization / planning:** Limited optimization
- **Other documented features:** CPF, events, machines, exciters, governors, stabilizers, plotting
- **Compatibility / interoperability:** PSS/E and pandapower interfaces; migration fidelity remains user responsibility
- **GUI:** None as first-class GUI
- **Coding/API:** Moderate for researchers
- **Docs:** Good
- **Commercial validation:** No verified commercial benchmark
- **Overall position:** Promising dynamic-analysis tool, not a general suite

### pandapower

- **Primary scope:** Python static and distribution studies
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** Partial
- **Joint nonlinear AC/DC OPF:** Partial, backend-dependent
- **Complete topology processing:** Partial
- **Node-breaker:** Partial
- **Dynamics / EMT:** Limited study extensions
- **Optimization / planning:** OPF, time series, controllers
- **Other documented features:** three-phase PF, short circuit, estimation, controllers, converters, diagnostics
- **Compatibility / interoperability:** Broad converters: MATPOWER/PYPOWER, PowerFactory, CGMES/CIM, UCTE,
  OpenDSS, and others
- **GUI:** No first-class engineering GUI
- **Coding/API:** Moderate ergonomics, weak guarantees
- **Docs:** Good
- **Commercial validation:** Documentation claim only; no reproducible corpus found
- **Overall position:** Useful static-study framework, materially below the complete standard

### OpenDSS

- **Primary scope:** Detailed unbalanced distribution simulation
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** No/partial
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Partial
- **Node-breaker:** Partial
- **Dynamics / EMT:** Limited dynamic extensions
- **Optimization / planning:** Limited optimization and controls
- **Other documented features:** meters, monitors, controls, fault studies, feeder reduction, scripting
- **Compatibility / interoperability:** Native text/object, COM/automation, circuit export, and reporting;
  semantics need checking
- **GUI:** None in core
- **Coding/API:** Mediocre; implicit state
- **Docs:** Good but fragmented
- **Commercial validation:** No general verified benchmark found
- **Overall position:** Strong distribution engine, poor integrated UX

### DSS-Extensions / AltDSS

- **Primary scope:** OpenDSS-compatible embeddable engine
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** No/partial
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Partial-to-yes for documented reduction
- **Node-breaker:** Partial
- **Dynamics / EMT:** Inherited/specialized OpenDSS scope
- **Optimization / planning:** Limited
- **Other documented features:** Python/C++ bindings, OpenDSS compatibility, batch and embedding tools
- **Compatibility / interoperability:** OpenDSS compatibility plus native Python/C++ embedding
- **GUI:** None
- **Coding/API:** Moderate embedding API
- **Docs:** Good
- **Commercial validation:** No systematic benchmark found
- **Overall position:** Better embedding surface, not a complete study platform

### GridLAB-D

- **Primary scope:** Unbalanced distribution and end-use simulation
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** No/partial
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Partial
- **Node-breaker:** Partial
- **Dynamics / EMT:** **Yes, time-domain distribution scope**
- **Optimization / planning:** Limited controls and optimization
- **Other documented features:** schedules, markets, appliances, protection-related objects, modules, events
- **Compatibility / interoperability:** GLM/model files, modules, schedules, and APIs; no broad utility-format
  bridge established
- **GUI:** Poor/none in core
- **Coding/API:** Mediocre
- **Docs:** Good but uneven
- **Commercial validation:** No systematic benchmark found
- **Overall position:** Detailed distribution simulator, not a complete grid suite

### DPsim

- **Primary scope:** EMT, phasor, and real-time converter simulation
- **Nonlinear AC PF:** Yes, circuit-based
- **True nonlinear AC/DC PF:** **Yes for converter-rich EMT/phasor cases**
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Partial
- **Node-breaker:** No established full model
- **Dynamics / EMT:** **Yes, core strength**
- **Optimization / planning:** No documented AC/DC OPF
- **Other documented features:** MNA, real-time execution, EMT/phasor switching, Python bindings
- **Compatibility / interoperability:** FMI/co-simulation and C++/Python interfaces; coupling semantics remain important
- **GUI:** None as first-class system
- **Coding/API:** Mediocre; build burden
- **Docs:** Mediocre-to-good
- **Commercial validation:** No systematic benchmark found
- **Overall position:** Strong specialized EMT backend, not a universal solver

### Dynaωo

- **Primary scope:** Dynamic simulation with IIDM and Modelica models
- **Nonlinear AC PF:** Study/model-dependent
- **True nonlinear AC/DC PF:** Partial-to-strong for supported models
- **Joint nonlinear AC/DC OPF:** No general core feature
- **Complete topology processing:** Partial
- **Node-breaker:** **Yes in IIDM workflow**
- **Dynamics / EMT:** **Yes, core strength**
- **Optimization / planning:** Limited/static support
- **Other documented features:** IIDM, Modelica models, events, initialization, XML schemas, NRT tests
- **Compatibility / interoperability:** IIDM, DYD, PAR, JOB, and XML file ecosystem; strongly file-oriented
- **GUI:** Indirect
- **Coding/API:** Poor-to-mediocre; file/job driven
- **Docs:** Good for technical users
- **Commercial validation:** No verified commercial benchmark
- **Overall position:** Technically ambitious, operationally costly

### PowerModels.jl

- **Primary scope:** Mathematical PF/OPF formulation laboratory
- **Nonlinear AC PF:** Yes, formulation-dependent
- **True nonlinear AC/DC PF:** Partial through extensions
- **Joint nonlinear AC/DC OPF:** **Yes through PowerModelsACDC**
- **Complete topology processing:** Partial
- **Node-breaker:** No full documented model
- **Dynamics / EMT:** No EMT suite
- **Optimization / planning:** **Strong formulation and expansion research**
- **Other documented features:** AC polar/rectangular, DC, LPAC, SOC, SDP, QC, multi-network, parsers
- **Compatibility / interoperability:** MATPOWER and PSS/E v33 parsers; parsing is not model equivalence
- **GUI:** None
- **Coding/API:** Moderate for optimization researchers
- **Docs:** Good
- **Commercial validation:** No verified commercial benchmark
- **Overall position:** Excellent research laboratory, poor direct engineering product

### PowerModelsDistribution.jl

- **Primary scope:** Multiphase distribution optimization
- **Nonlinear AC PF:** Yes, formulation-dependent
- **True nonlinear AC/DC PF:** No documented full hybrid capability
- **Joint nonlinear AC/DC OPF:** No documented full hybrid OPF
- **Complete topology processing:** Partial
- **Node-breaker:** Partial
- **Dynamics / EMT:** No EMT suite
- **Optimization / planning:** **Strong distribution OPF research**
- **Other documented features:** multiphase, branch-flow, bus-injection, relaxations, OpenDSS feeders
- **Compatibility / interoperability:** OpenDSS parsing and feeder cases; conversion fidelity requires validation
- **GUI:** None
- **Coding/API:** Moderate for formulation research
- **Docs:** Mediocre-to-good
- **Commercial validation:** OpenDSS comparisons, not commercial-suite validation
- **Overall position:** Strong research framework, not a utility application

### PowerSystems.jl

- **Primary scope:** Typed power-system data/model layer
- **Nonlinear AC PF:** No standalone solver
- **True nonlinear AC/DC PF:** No standalone capability
- **Joint nonlinear AC/DC OPF:** Delegated downstream
- **Complete topology processing:** Partial
- **Node-breaker:** Not established
- **Dynamics / EMT:** Delegated downstream
- **Optimization / planning:** Data foundation for operations/planning
- **Other documented features:** typed devices, topology metadata, time series, data validation, serialization
- **Compatibility / interoperability:** Ecosystem data/import conversions; exact format support is package-dependent
- **GUI:** None
- **Coding/API:** Moderate typed foundation
- **Docs:** Good
- **Commercial validation:** No systematic benchmark
- **Overall position:** Strong infrastructure layer, not a solver

### PowerSimulations.jl

- **Primary scope:** Production cost, UC, dispatch, reserves
- **Nonlinear AC PF:** No core nonlinear PF
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No core hybrid OPF
- **Complete topology processing:** Partial
- **Node-breaker:** No primary workflow
- **Dynamics / EMT:** Operations simulations, not EMT
- **Optimization / planning:** **Strong operations/planning**
- **Other documented features:** UC, reserves, rolling horizons, scenarios, JuMP formulations, results
- **Compatibility / interoperability:** PowerSystems.jl data layer, JuMP models, and result serialization
- **GUI:** None
- **Coding/API:** Moderate architecture, steep learning curve
- **Docs:** Good
- **Commercial validation:** No systematic benchmark
- **Overall position:** Strong operations framework, not a nonlinear network solver

### PyPSA

- **Primary scope:** Energy-system planning and linear optimization
- **Nonlinear AC PF:** Yes, separate PF path
- **True nonlinear AC/DC PF:** No for requested criterion
- **Joint nonlinear AC/DC OPF:** No documented full hybrid OPF
- **Complete topology processing:** No
- **Node-breaker:** No
- **Dynamics / EMT:** No EMT suite
- **Optimization / planning:** **Strong planning, dispatch, UC, sector coupling**
- **Other documented features:** storage, hydro, renewable time series, sector coupling, clustering, Linopy, solvers
- **Compatibility / interoperability:** Import/export utilities; broad workflow use, but format fidelity is
  schema-dependent
- **GUI:** None in core
- **Coding/API:** Moderate for planning; weak detailed-grid guarantees
- **Docs:** Good
- **Commercial validation:** Comparable-software list only; no numerical benchmark
- **Overall position:** Excellent planning framework, routinely over-scored as a solver

### PYPOWER

- **Primary scope:** Legacy Python PF/OPF compatibility layer
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Limited
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** Limited OPF
- **Other documented features:** AC/DC OPF, continuation inherited from MATPOWER, cases, procedural tests
- **Compatibility / interoperability:** MATPOWER case-file compatibility; narrow legacy interchange surface
- **GUI:** None
- **Coding/API:** Mediocre legacy API
- **Docs:** Mediocre
- **Commercial validation:** No systematic benchmark
- **Overall position:** Compatibility/research implementation, not a modern platform

### PSAT

- **Primary scope:** MATLAB/Octave PF, dynamics, FACTS/HVDC
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** Partial/legacy
- **Joint nonlinear AC/DC OPF:** No modern complete hybrid OPF established
- **Complete topology processing:** Limited
- **Node-breaker:** No
- **Dynamics / EMT:** **Yes, classical dynamic studies**
- **Optimization / planning:** Limited OPF and placement
- **Other documented features:** small-signal, transient stability, FACTS, HVDC, eigenanalysis, GUI studies
- **Compatibility / interoperability:** MATLAB/Octave data files and scripts; limited modern utility-format
  interoperability
- **GUI:** Moderate teaching GUI
- **Coding/API:** Mediocre
- **Docs:** Mediocre
- **Commercial validation:** No current systematic benchmark
- **Overall position:** Historically useful academic tool with legacy limitations

### lightsim2grid

- **Primary scope:** High-performance PF backend
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** No
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** No standalone optimization
- **Other documented features:** C++ sparse backend, Grid2Op integration, AC/DC modes, high-throughput PF
- **Compatibility / interoperability:** Grid2Op/Python integration; no broad engineering-format layer
- **GUI:** None
- **Coding/API:** Moderate backend API, poor standalone UX
- **Docs:** Good for backend use
- **Commercial validation:** No direct comparison found
- **Overall position:** Useful accelerator, not a study application

### rapidPF

- **Primary scope:** Distributed/parallel PF research
- **Nonlinear AC PF:** Yes, narrow
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** No complete implementation
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** No
- **Other documented features:** distributed partitioning, parallel PF, research experiments
- **Compatibility / interoperability:** Research data/examples; no broad utility-format interoperability
- **GUI:** None
- **Coding/API:** Mediocre research API
- **Docs:** Mediocre
- **Commercial validation:** No direct comparison found
- **Overall position:** Narrow research implementation

### InterPSS

- **Primary scope:** Java power-system analysis framework
- **Nonlinear AC PF:** Yes
- **True nonlinear AC/DC PF:** Unknown/partial
- **Joint nonlinear AC/DC OPF:** Not established
- **Complete topology processing:** Partial
- **Node-breaker:** Partial/unclear
- **Dynamics / EMT:** Study-dependent
- **Optimization / planning:** PF/OPF and extensions
- **Other documented features:** Java plugins, data import, PF, dynamics, stability, web integrations
- **Compatibility / interoperability:** Import/export parsers and plugins; breadth and semantic fidelity are unclear
- **GUI:** Mediocre/unclear
- **Coding/API:** Moderate for Java developers
- **Docs:** Mediocre
- **Commercial validation:** No systematic benchmark found
- **Overall position:** Potentially broad, insufficiently evidenced

### OpenIPSL

- **Primary scope:** Modelica dynamic-model library
- **Nonlinear AC PF:** Model-dependent
- **True nonlinear AC/DC PF:** Partial model-library capability
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** Limited/solver-dependent
- **Node-breaker:** Partial
- **Dynamics / EMT:** **Yes, dynamic models**
- **Optimization / planning:** No native OPF
- **Other documented features:** Modelica components, initialization, events, phasor dynamics, library tests
- **Compatibility / interoperability:** Modelica library/tool formats; interoperability depends on the Modelica
  toolchain
- **GUI:** Delegated to Modelica tools
- **Coding/API:** Mediocre-to-moderate
- **Docs:** Good
- **Commercial validation:** No verified commercial benchmark
- **Overall position:** Valuable model library, not a study application

### OpenModelica

- **Primary scope:** General Modelica compiler and environment
- **Nonlinear AC PF:** Model-dependent
- **True nonlinear AC/DC PF:** Model-dependent
- **Joint nonlinear AC/DC OPF:** No native platform feature
- **Complete topology processing:** Generic equation reduction only
- **Node-breaker:** No platform feature
- **Dynamics / EMT:** **Yes, if external models provide it**
- **Optimization / planning:** No native grid optimization
- **Other documented features:** compiler, FMI, symbolic processing, simulation runtime, OMEdit
- **Compatibility / interoperability:** Modelica, FMI, and generic import/export; grid semantics come from
  external libraries
- **GUI:** Moderate development GUI
- **Coding/API:** Moderate for modelers
- **Docs:** Good
- **Commercial validation:** No platform-wide benchmark
- **Overall position:** General modeling platform, not a grid solver

### Calliope

- **Primary scope:** Energy-system capacity planning
- **Nonlinear AC PF:** No
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** No
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** **Strong capacity-expansion optimization**
- **Other documented features:** capacity expansion, dispatch, storage, time resolution, regional aggregation
- **Compatibility / interoperability:** Configuration and tabular energy-model data; no electrical utility-format bridge
- **GUI:** None
- **Coding/API:** Moderate for planners
- **Docs:** Good
- **Commercial validation:** No direct comparison
- **Overall position:** Useful energy planner, not an electrical solver

### oemof

- **Primary scope:** Modular energy-system optimization
- **Nonlinear AC PF:** No
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** No
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** **Strong component/time-series optimization**
- **Other documented features:** component graphs, time series, storage, dispatch, investment, solver backends
- **Compatibility / interoperability:** Python component and time-series data workflows; no broad
  electrical-format bridge
- **GUI:** None in core
- **Coding/API:** Moderate modularity
- **Docs:** Good
- **Commercial validation:** No direct comparison
- **Overall position:** Energy optimization ecosystem, not a PF platform

### SpineOpt

- **Primary scope:** Temporal and stochastic energy optimization
- **Nonlinear AC PF:** No
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** No
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** **Strong scenario and planning workflow**
- **Other documented features:** stochastic scenarios, temporal resolution, investment, dispatch, constraints
- **Compatibility / interoperability:** Spine data/configuration ecosystem; no native electrical utility-format bridge
- **GUI:** Indirect
- **Coding/API:** Moderate workflow structure
- **Docs:** Good
- **Commercial validation:** No direct comparison
- **Overall position:** Planning model, not a network-analysis replacement

### Switch

- **Primary scope:** Long-term energy-system planning
- **Nonlinear AC PF:** No
- **True nonlinear AC/DC PF:** No
- **Joint nonlinear AC/DC OPF:** No
- **Complete topology processing:** No
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** **Strong capacity expansion planning**
- **Other documented features:** Pyomo planning, policy constraints, transmission expansion, representative periods
- **Compatibility / interoperability:** Planning input files and Pyomo data; no native electrical utility-format bridge
- **GUI:** None
- **Coding/API:** Moderate for planning researchers
- **Docs:** Good
- **Commercial validation:** No direct comparison
- **Overall position:** Planning optimizer, not a nonlinear grid solver

### EnergyModelsX

- **Primary scope:** Julia energy-system optimization packages
- **Nonlinear AC PF:** No common standalone solver
- **True nonlinear AC/DC PF:** No common capability
- **Joint nonlinear AC/DC OPF:** Not established
- **Complete topology processing:** No common implementation
- **Node-breaker:** No
- **Dynamics / EMT:** No
- **Optimization / planning:** Strong package-specific optimization
- **Other documented features:** JuMP packages, carriers, storage, investment, time series, package composition
- **Compatibility / interoperability:** Package-specific Julia data models; no unified utility-format interface
- **GUI:** None
- **Coding/API:** Mediocre for newcomers
- **Docs:** Mediocre
- **Commercial validation:** No direct comparison
- **Overall position:** Package ecosystem, not a unified electrical solver

### PyPSSE

- **Primary scope:** Ambiguous automation/integration name
- **Nonlinear AC PF:** Delegated to PSS/E
- **True nonlinear AC/DC PF:** Delegated to PSS/E
- **Joint nonlinear AC/DC OPF:** Delegated to PSS/E
- **Complete topology processing:** Delegated to PSS/E
- **Node-breaker:** Delegated to PSS/E
- **Dynamics / EMT:** Delegated to PSS/E
- **Optimization / planning:** Delegated to PSS/E
- **Other documented features:** automation wrappers and file workflows only; independent features unverified
- **Compatibility / interoperability:** PSS/E file workflows delegated to the proprietary dependency
- **GUI:** Delegated to PSS/E
- **Coding/API:** Unknown as independent product
- **Docs:** Unknown
- **Commercial validation:** Cannot assess independently
- **Overall position:** Must not be ranked as an independent open solver

### OpenEMTP

- **Primary scope:** Ambiguous project name
- **Nonlinear AC PF:** Unknown
- **True nonlinear AC/DC PF:** Unknown
- **Joint nonlinear AC/DC OPF:** Unknown
- **Complete topology processing:** Unknown
- **Node-breaker:** Unknown
- **Dynamics / EMT:** Unknown
- **Optimization / planning:** Unknown
- **Other documented features:** unverified until exact project is identified
- **Compatibility / interoperability:** Unknown until the exact project and repository are identified
- **GUI:** Unknown
- **Coding/API:** Unknown
- **Docs:** Nonexistent as a uniquely identified project
- **Commercial validation:** Unknown
- **Overall position:** Requires exact repository identification before comparison


## Meaning of the profile fields and assessments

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
