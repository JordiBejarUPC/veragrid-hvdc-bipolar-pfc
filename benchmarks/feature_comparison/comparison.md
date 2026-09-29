# Open-source power-system software comparison

This matrix consolidates the dossier evidence. Ratings are deliberately strict: a feature is not treated as
complete because a project uses the same name. “Yes” means the dossier found implementation evidence at the
required level; “Partial” means materially narrower; “No” means absent or not established; and “Unknown”
means
the evidence was insufficient.

The decisive reference criterion is complete integrated engineering design: explicit domain and numerical
models, complete topology processing, nonlinear equations where claimed, inspectable controls, result
ownership, coherent API/GUI workflows, and validation evidence.

## Executive comparison

This table is a navigation summary, not a replacement for the dossiers. “Yes” is reserved for the
documented and source-supported criterion defined below; delegated capabilities are identified explicitly.

| Tool | Primary role | Nonlinear AC PF | Joint nonlinear AC/DC | Complete topology / node-breaker | Compatibility | Overall position |
|---|---|---|---|---|---|---|
| [VeraGrid](https://github.com/SanPen/VeraGrid) | Integrated grid studies | Yes | Yes | Yes / Yes | Broad | Strongest integrated open candidate |
| [MATPOWER](https://github.com/MATPOWER/matpower) | Transmission PF and OPF | Yes | No | Partial / No | Moderate | Strong research reference; script-driven |
| [ANDES](https://github.com/CURENT/andes) | RMS dynamics and PF | Yes | Partial/unclear | Partial / Limited | Moderate | Promising dynamics tool |
| [pandapower](https://github.com/e2nIEE/pandapower) | Python static and distribution studies | Yes; HELM delegated | Partial | Partial / Partial | Broad | Useful, but easy to over-credit |
| [OpenDSS](https://github.com/dss-extensions/dss_capi) | Distribution circuit simulation | Yes | No/partial | Partial / Limited | Moderate | Strong distribution simulator |
| [DSS-Extensions / AltDSS](https://github.com/dss-extensions) | OpenDSS APIs and extensions | Delegated to OpenDSS | Delegated | Delegated / Limited | Broad for OpenDSS | API ecosystem, not separate solver |
| [GridLAB-D](https://github.com/gridlab-d/gridlab-d) | Distribution and co-simulation | Yes | No/partial | Partial / Limited | Moderate | Useful distribution research platform |
| [DPsim](https://github.com/sogno-platform/dpsim) | EMT and phasor simulation | Circuit-based | Partial-to-strong | Partial / Limited | Moderate | Converter and dynamics-oriented |
| [Dynaωo](https://github.com/dynawo/dynawo) | RMS and EMT dynamics | Model-dependent | Partial-to-strong | Partial / Limited | Moderate | Serious dynamics platform, file-oriented |
| [PowerModels.jl](https://github.com/lanl-ansi/PowerModels.jl) | Optimization formulations | Formulation-dependent | Partial | Partial / No | Julia model formats | Formulation library, not turnkey suite |
| [PowerModelsDistribution.jl](https://github.com/lanl-ansi/PowerModelsDistribution.jl) | Multiphase distribution optimization | Formulation-dependent | No documented full hybrid | Partial / No | Julia model formats | Specialized research library |
| [PowerSystems.jl](https://github.com/NREL-Sienna/PowerSystems.jl) | Typed power-system data | No standalone PF | No standalone capability | No common workflow / No | Julia and utility formats | Data layer for downstream solvers |
| [PowerSimulations.jl](https://github.com/Sienna-Platform/PowerSimulations.jl) | Scheduling and optimization | No core PF | No | No common workflow / No | Sienna ecosystem | Operations optimizer, not PF engine |
| [PyPSA](https://github.com/PyPSA/PyPSA) | Energy-system planning | Linearized and nonlinear options | No complete joint solve | Partial / No | Broad energy formats | Strong planning model; limited PF fidelity |
| [PYPOWER](https://github.com/rwl/PYPOWER) | MATLAB/Python PF and OPF port | Yes | No | Partial / No | MATPOWER cases | Useful legacy research base |
| [PSAT](https://github.com/Sinan81/PSAT) | MATLAB dynamics and PF | Yes | Partial | Partial / Limited | MATPOWER and MATLAB formats | Research dynamics environment |
| [lightsim2grid](https://github.com/Grid2op/lightsim2grid) | High-performance PF backend | Yes, narrow | No | No common workflow / No | pandapower/Grid2Op | Fast backend, not full application |
| [rapidPF](https://github.com/KIT-IAI/rapidPF) | High-throughput PF backend | Yes, narrow | No | No common workflow / No | Backend-specific | Performance component, not full suite |
| [InterPSS](https://github.com/InterPSS-Project/ipss-plugin) | Java grid analysis framework | Yes | Partial | Partial / Limited | Multiple Java/import formats | Broad framework; validation varies |
| [OpenIPSL](https://github.com/OpenIPSL/OpenIPSL) | Modelica dynamic models | Model-dependent | Partial model capability | No common workflow / No | Modelica formats | Model library, not standalone PF suite |
| [OpenModelica](https://github.com/OpenModelica/OpenModelica) | General Modelica environment | Model-dependent | Model-dependent | No common workflow / No | Modelica ecosystem | Simulation environment, not grid solver |
| [Calliope](https://github.com/calliope-project/calliope) | Energy planning | No | No | No / No | Energy-system inputs | Planning framework, not electrical solver |
| [oemof.solph](https://github.com/oemof/oemof-solph) | Energy optimization | No | No | No / No | Energy-system inputs | Optimization framework, not electrical solver |
| [SpineOpt](https://github.com/spine-tools/SpineOpt.jl) | Energy-system optimization | No | No | No / No | Spine ecosystem | Optimization model, not PF engine |
| [Switch](https://github.com/switch-model/Switch) | Capacity planning | No | No | No / No | Planning inputs | Planning model, not nonlinear solver |
| [EnergyModelsX](https://github.com/EnergyModelsX) | Julia energy optimization ecosystem | No common PF | No common capability | No common workflow / No | Package-specific | Ecosystem, not unified electrical solver |
| [PyPSSE](https://github.com/search?q=PyPSSE&type=repositories) | PSS/E automation wrapper | Delegated to PSS/E | Delegated to PSS/E | Delegated / Delegated | PSS/E files | Not an independent open solver |
| [OpenEMTP](https://github.com/search?q=OpenEMTP&type=repositories) | Project not uniquely identified | Unknown | Unknown | Unknown / Unknown | Unknown | Requires repository identification |

## Comparative profiles

Each profile uses the same fields, presented as readable list items with an assessment under each one.

### [VeraGrid](https://github.com/SanPen/VeraGrid)

- **Primary scope:** Integrated transmission and distribution studies
  - **Details:** This defines the comparison boundary for VeraGrid; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** The source contains multiple nonlinear PF formulations, including controls and
    convergence reporting; supported combinations still require case-level validation.
- **Power-flow methods / formulations:** Newton; fast-decoupled; linear; specialized nonlinear AC/DC methods
  - **Details:** The source and documentation identify these solver families; the exact device and control coverage
    remains method-specific.
- **True nonlinear AC/DC PF:** **Yes**
  - **Details:** The source contains coupled AC/DC equations with VSC/HVDC variables, controls,
    limits, and nonlinear solution paths; broad robustness still requires targeted tests.
- **Joint nonlinear AC/DC OPF:** **Yes**
  - **Details:** A coupled formulation is identified, but supported devices, constraints, derivatives,
    and convergence still need scope-specific testing.
- **Complete topology processing:** **Yes**
  - **Details:** The source shows reducible-branch processing, island detection, mapped island solves,
    and result reassembly in the numerical PF path.
- **Node-breaker:** **Yes**
  - **Details:** CGMES ConnectivityNode handling and PSS/E node-breaker import/export are
    source-confirmed; edge-case coverage still requires testing.
- **Dynamics / EMT:** Partial-to-broad study coverage
  - **Details:** The project includes broader dynamic and EMT-related study paths, but coverage is not
    uniform across all models and workflows.
- **Optimization / planning:** OPF, time series, planning, contingencies
  - **Details:** The reviewed implementation includes OPF, time series, planning, and contingency-related
    optimization, but support is formulation- and device-specific; it does not by itself establish a
    universal planning stack.
- **Other documented features:** time series, contingencies, short circuit, estimation, imports/exports, controls
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Broad: MATPOWER, PSS/E RAW, CIM/CGMES, UCTE, and other import/export paths
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** Integrated engineering GUI
  - **Details:** The interface participates in the engineering workflow, but GUI breadth does not
    prove solver correctness.
- **Coding/API:** Good, release-sensitive
  - **Details:** The API is productive for the stated scope, while the dossier still checks
    guarantees, reproducibility, and failure behavior.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** Indirect DIgSILENT PowerFactory DGS evidence; no complete direct matrix
  - **Details:** Related external evidence exists, but it is not direct same-case solver-result
    validation.
- **Overall position:** Strongest integrated open candidate, especially in interoperability; still needs broader
  external validation.
  - **Details:** Broad integrated scope, source-confirmed topology and hybrid AC/DC paths, and unusually broad
    interoperability make it the strongest open candidate; direct commercial validation remains incomplete.
- **Implementation quality (overall):** Strong at the central model/numerical boundary, but breadth, release churn,
  destructive utility paths, and result-merge debt prevent an unqualified perfect rating.

### [MATPOWER](https://github.com/MATPOWER/matpower)

- **Primary scope:** Transmission PF, OPF, continuation, scheduling
  - **Details:** This defines the comparison boundary for MATPOWER; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** MATPOWER owns Newton, fast-decoupled, and Gauss-Seidel-style nonlinear AC PF paths within its
    transmission-oriented solver stack.
- **Power-flow methods / formulations:** Newton; fast-decoupled; Gauss-Seidel; DC; continuation
  - **Details:** These are distinct documented PF paths; the DC and continuation paths are approximations or
    specialized analyses, not substitutes for a full nonlinear AC solve.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No native EMT/dynamics suite
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** OPF, MOST scheduling, switching
  - **Details:** MATPOWER provides AC/DC OPF and MOST scheduling, plus transmission-switching extensions; these are
    script-driven formulations, not a general planning and operations application.
- **Other documented features:** CPF, transmission switching, custom constraints/elements, benchmark cases
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** MATPOWER case format; limited general conversion surface
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None in core
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate; strong research transparency
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No verified commercial benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Strong research reference, but a weak turnkey engineering workflow
  - **Details:** Transparent and mature PF/OPF research code makes it a strong reference, but its matrix case
    model and script-driven workflow limit it as an integrated engineering application.
- **Implementation quality (overall):** Numerical implementation is moderate-to-strong; domain safety, result ownership,
  GUI support, and turnkey failure handling remain limited.

### [ANDES](https://github.com/CURENT/andes)

- **Primary scope:** Python transient-stability and steady-state studies
  - **Details:** This defines the comparison boundary for ANDES; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** Newton-family, Iwamoto Newton, BFSW, and delegated HELMpy paths are available, but they do not have
    equal ownership or element coverage.
- **Power-flow methods / formulations:** Newton-based AC PF; continuation workflows
  - **Details:** The reviewed source confirms the main AC PF and continuation paths, but does not establish a broad
    set of alternative static algorithms.
- **True nonlinear AC/DC PF:** Partial/unclear
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Limited BUS_BREAKER
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** **Yes, RMS dynamics**
  - **Details:** This is a meaningful dynamic capability, but it does not imply static nonlinear AC/DC
    PF or OPF.
- **Optimization / planning:** Limited optimization
  - **Details:** Optimization is not a central capability in the reviewed source; its main value is PF and RMS
    dynamics rather than a mature OPF or planning workflow.
- **Other documented features:** CPF, events, machines, exciters, governors, stabilizers, plotting
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** PSS/E and pandapower interfaces; migration fidelity remains user responsibility
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None as first-class GUI
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate for researchers
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No verified commercial benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Promising dynamic-analysis tool, not a general suite
  - **Details:** It is valuable for Python-based RMS dynamics and transient-stability research; topology scope,
    GUI absence, and validation depth limit broader engineering use.
- **Implementation quality (overall):** Dynamic-model implementation is promising; production guarantees, model breadth,
  and application-workflow integration remain moderate.

### [pandapower](https://github.com/e2nIEE/pandapower)

- **Primary scope:** Python static and distribution studies
  - **Details:** This defines the comparison boundary for pandapower; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Newton; Iwamoto Newton; BFSW; Gauss-Seidel; fast-decoupled; HELMpy;
  DC; three-phase
  - **Details:** Iwamoto is a native compact helper in pandapower’s PYPOWER-derived path. HELMpy is external: the
    adapter converts pandapower data into HELMpy case data and routes only voltages back through normal result
    extraction. The reviewed evidence does not show copied VeraGrid source; pandapower documented `iwamoto_nr` in
    v1.6.1, before the substantive VeraGrid implementation entered local history on 2022-03-30. The shared cubic-root
    equations are expected from the published Iwamoto/Tamura method. HELMpy ownership must not be attributed to
    pandapower.
- **True nonlinear AC/DC PF:** Partial
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** Partial, backend-dependent
  - **Details:** The feature is restricted, external, or insufficiently evidenced for the complete
    hybrid OPF criterion.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Partial
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** Limited study extensions
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** OPF, time series, controllers
  - **Details:** OPF, time-series control, and planning-related workflows are available, but depend on selected
    backends and model paths; this is not one uniform optimization formulation.
- **Other documented features:** three-phase PF, short circuit, estimation, controllers, converters, diagnostics
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Broad converters: MATPOWER/PYPOWER, PowerFactory, CGMES/CIM, UCTE,
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** No first-class engineering GUI
  - **Details:** The interface supports a narrower or indirect workflow and should not be treated as a
    full engineering GUI.
- **Coding/API:** Moderate ergonomics, weak guarantees
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** Documentation claim only; no reproducible corpus found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Useful static-study framework, materially below the complete standard
  - **Details:** It offers a productive static-study workflow with broad modules, but mutable tables, backend
    variation, and incomplete topology semantics limit its engineering reliability.
- **Implementation quality (overall):** Accessible API, but weaker type safety, state ownership, backend parity, and
  failure guarantees make the implementation uneven.

### [OpenDSS](https://github.com/dss-extensions/dss_capi)

- **Primary scope:** Detailed unbalanced distribution simulation
  - **Details:** This defines the comparison boundary for OpenDSS; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Normal iterative; Newton; snapshot and time-series solution modes
  - **Details:** Normal and Newton are solution algorithms; snapshot, daily, yearly, duty-cycle, and Monte Carlo are
    operating modes rather than separate PF algorithms.
- **True nonlinear AC/DC PF:** No/partial
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Partial
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** Limited dynamic extensions
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Limited optimization and controls
  - **Details:** Optimization is limited to controls and specialized study workflows; no general AC/DC OPF or
    integrated planning formulation was established.
- **Other documented features:** meters, monitors, controls, fault studies, feeder reduction, scripting
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Native text/object, COM/automation, circuit export, and reporting;
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None in core
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre; implicit state
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Good but fragmented
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No general verified benchmark found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Strong distribution engine, poor integrated UX
  - **Details:** It is strong for detailed unbalanced feeders and controls, but scripting state and the absence
    of an integrated GUI make it a specialized engine rather than a complete study environment.
- **Implementation quality (overall):** Electrical models are strong in the distribution domain; UX architecture,
  reproducibility, and orchestration remain mediocre.

### [DSS-Extensions / AltDSS](https://github.com/dss-extensions)

- **Primary scope:** OpenDSS-compatible embeddable engine
  - **Details:** This defines the comparison boundary for DSS-Extensions / AltDSS; capabilities
    outside this scope are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Inherited OpenDSS normal iterative and Newton methods
  - **Details:** The bindings expose the OpenDSS engine methods; they do not constitute an independent alternative PF
    implementation.
- **True nonlinear AC/DC PF:** No/partial
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial-to-yes for documented reduction
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Partial
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** Inherited/specialized OpenDSS scope
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Limited
  - **Details:** The binding layer exposes OpenDSS functionality but does not add an independent OPF or planning
    formulation.
- **Other documented features:** Python/C++ bindings, OpenDSS compatibility, batch and embedding tools
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** OpenDSS compatibility plus native Python/C++ embedding
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate embedding API
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No systematic benchmark found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Better embedding surface, not a complete study platform
  - **Details:** It improves OpenDSS access through native and Python interfaces, but remains an embedding layer
    rather than a full application with end-to-end study ownership.
- **Implementation quality (overall):** Useful automation and batch bindings; model guarantees, GUI support, and suite
  orchestration remain limited.

### [GridLAB-D](https://github.com/gridlab-d/gridlab-d)

- **Primary scope:** Unbalanced distribution and end-use simulation
  - **Details:** This defines the comparison boundary for GridLAB-D; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Three-phase unbalanced Newton-Raphson
  - **Details:** The documented method is specialized for the distribution object model and should not be read as a
    general transmission PF method catalogue.
- **True nonlinear AC/DC PF:** No/partial
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Partial
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** **Yes, time-domain distribution scope**
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Limited controls and optimization
  - **Details:** Controls and market-related optimization exist around distribution simulation, but no general
    nonlinear network OPF or planning framework was established.
- **Other documented features:** schedules, markets, appliances, protection-related objects, modules, events
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** GLM/model files, modules, schedules, and APIs; no broad utility-format
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** Poor/none in core
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Good but uneven
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No systematic benchmark found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Detailed distribution simulator, not a complete grid suite
  - **Details:** It provides detailed distribution and end-use simulation, but its module, schedule, and model-file
    workflow is not a complete transmission or engineering-suite workflow.
- **Implementation quality (overall):** Capable but operationally uneven; the expressive object model is offset by
  configuration complexity and weak standalone UX.

### [DPsim](https://github.com/sogno-platform/dpsim)

- **Primary scope:** EMT, phasor, and real-time converter simulation
  - **Details:** This defines the comparison boundary for DPsim; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes, circuit-based
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** MNA-based EMT; phasor-domain simulation; converter-oriented solving
  - **Details:** These are circuit-simulation formulations and operating modes, not a documented standalone
    transmission Newton PF and OPF stack.
- **True nonlinear AC/DC PF:** **Yes for converter-rich EMT/phasor cases**
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** No established full model
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** **Yes, core strength**
  - **Details:** This is a meaningful dynamic capability, but it does not imply static nonlinear AC/DC
    PF or OPF.
- **Optimization / planning:** No documented AC/DC OPF
  - **Details:** No integrated AC/DC OPF or planning formulation was established; optimization is outside the
    engine’s demonstrated core.
- **Other documented features:** MNA, real-time execution, EMT/phasor switching, Python bindings
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** FMI/co-simulation and C++/Python interfaces; coupling semantics remain important
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None as first-class system
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre; build burden
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Mediocre-to-good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No systematic benchmark found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Strong specialized EMT backend, not a universal solver
  - **Details:** It is a credible specialized EMT, phasor, and converter research engine, but lacks an integrated
    static PF/OPF workflow and GUI.
- **Implementation quality (overall):** Circuit-level implementation is strong for its target domain; build burden, API
  ergonomics, topology handling, and OPF coverage are limited.

### [Dynaωo](https://github.com/dynawo/dynawo)

- **Primary scope:** Dynamic simulation with IIDM and Modelica models
  - **Details:** This defines the comparison boundary for Dynaωo; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Study/model-dependent
  - **Details:** Some or delegated capability exists, but the dossier does not establish complete,
    uniform nonlinear PF coverage.
- **Power-flow methods / formulations:** Dynamic DAE integration methods; standalone static PF method not established
  - **Details:** The reviewed evidence supports dynamic simulation methods, but does not establish a complete
    independent catalogue of static PF algorithms.
- **True nonlinear AC/DC PF:** Partial-to-strong for supported models
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No general core feature
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** **Yes in IIDM workflow**
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** **Yes, core strength**
  - **Details:** This is a meaningful dynamic capability, but it does not imply static nonlinear AC/DC
    PF or OPF.
- **Optimization / planning:** Limited/static support
  - **Details:** Optimization support is limited or external to the demonstrated dynamic-simulation workflow; no
    complete integrated AC/DC OPF was established.
- **Other documented features:** IIDM, Modelica models, events, initialization, XML schemas, NRT tests
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** IIDM, DYD, PAR, JOB, and XML file ecosystem; strongly file-oriented
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Indirect
  - **Details:** The interface supports a narrower or indirect workflow and should not be treated as a
    full engineering GUI.
- **Coding/API:** Poor-to-mediocre; file/job driven
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Good for technical users
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No verified commercial benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Technically ambitious, operationally costly
  - **Details:** It has serious dynamic and node-breaker capabilities, but its file- and job-driven multi-artifact
    workflow imposes substantial operational cost on users.
- **Implementation quality (overall):** Solver and model implementation are technically ambitious; direct library use,
  user-facing architecture, and complete topology/result workflows are less mature.

### [PowerModels.jl](https://github.com/lanl-ansi/PowerModels.jl)

- **Primary scope:** Mathematical PF/OPF formulation laboratory
  - **Details:** This defines the comparison boundary for PowerModels.jl; capabilities outside this
    scope are not inferred.
- **Nonlinear AC PF:** Yes, formulation-dependent
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** AC polar; AC rectangular; DC; LPAC; IV; SDP/SOC/QC relaxations
  - **Details:** These are selectable mathematical formulations and relaxations generated through JuMP; they are not
    all exact nonlinear PF algorithms.
- **True nonlinear AC/DC PF:** Partial through extensions
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** **Yes through PowerModelsACDC**
  - **Details:** A coupled formulation is identified, but supported devices, constraints, derivatives,
    and convergence still need scope-specific testing.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** No full documented model
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No EMT suite
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong formulation and expansion research**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** AC polar/rectangular, DC, LPAC, SOC, SDP, QC, multi-network, parsers
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** MATPOWER and PSS/E v33 parsers; parsing is not model equivalence
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate for optimization researchers
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No verified commercial benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Excellent research laboratory, poor direct engineering product
  - **Details:** It is an excellent PF/OPF formulation and relaxation laboratory, but it is not a turnkey model,
    topology, result-management, or GUI application.
- **Implementation quality (overall):** Mathematical formulations are strong; data ownership, topology, workflow, and
  numerical interpretation remain largely the user’s responsibility.

### [PowerModelsDistribution.jl](https://github.com/lanl-ansi/PowerModelsDistribution.jl)

- **Primary scope:** Multiphase distribution optimization
  - **Details:** This defines the comparison boundary for PowerModelsDistribution.jl; capabilities
    outside this scope are not inferred.
- **Nonlinear AC PF:** Yes, formulation-dependent
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** AC polar; AC rectangular; branch-flow; bus-injection; linearized;
  SOC/SDP relaxations
  - **Details:** The methods target multiphase unbalanced distribution formulations; exactness and convergence depend
    on the selected formulation and solver.
- **True nonlinear AC/DC PF:** No documented full hybrid capability
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No documented full hybrid OPF
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Partial
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** No EMT suite
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong distribution OPF research**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** multiphase, branch-flow, bus-injection, relaxations, OpenDSS feeders
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** OpenDSS parsing and feeder cases; conversion fidelity requires validation
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate for formulation research
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Mediocre-to-good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** OpenDSS comparisons, not commercial-suite validation
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Strong research framework, not a utility application
  - **Details:** It provides substantial multiphase distribution-optimization research capability, but lacks an
    integrated feeder-operations layer and full hybrid AC/DC engineering workflow.
- **Implementation quality (overall):** Formulations and relaxations are substantial; engineering workflow, topology,
  GUI, and broad validation remain limited.

### [PowerSystems.jl](https://github.com/NREL-Sienna/PowerSystems.jl)

- **Primary scope:** Typed power-system data/model layer
  - **Details:** This defines the comparison boundary for PowerSystems.jl; capabilities outside this
    scope are not inferred.
- **Nonlinear AC PF:** No standalone solver
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No standalone PF method
  - **Details:** This package provides typed network data; power-flow algorithms belong to downstream analysis
    packages.
- **True nonlinear AC/DC PF:** No standalone capability
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** Delegated downstream
  - **Details:** The feature is restricted, external, or insufficiently evidenced for the complete
    hybrid OPF criterion.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Not established
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** Delegated downstream
  - **Details:** Dynamic capability depends on downstream libraries, selected models, or external
    tools.
- **Optimization / planning:** Data foundation for operations/planning
  - **Details:** This package stores data for operations and planning, but optimization is delegated to downstream
    packages such as PowerSimulations.jl.
- **Other documented features:** typed devices, topology metadata, time series, data validation, serialization
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Ecosystem data/import conversions; exact format support is package-dependent
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate typed foundation
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No systematic benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Strong infrastructure layer, not a solver
  - **Details:** It is a valuable typed Julia data foundation, but it is not a standalone PF/OPF solver; those
    responsibilities belong to downstream packages.
- **Implementation quality (overall):** Data architecture is comparatively strong; solver, GUI, topology, and result
  semantics cannot be credited to this package alone.

### [PowerSimulations.jl](https://github.com/Sienna-Platform/PowerSimulations.jl)

- **Primary scope:** Production cost, UC, dispatch, reserves
  - **Details:** This defines the comparison boundary for PowerSimulations.jl; capabilities outside
    this scope are not inferred.
- **Nonlinear AC PF:** No core nonlinear PF
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No standalone PF method
  - **Details:** The package focuses on operations optimization and simulation orchestration rather than owning a
    general nonlinear PF solver.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No core hybrid OPF
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** No primary workflow
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** Operations simulations, not EMT
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong operations/planning**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** UC, reserves, rolling horizons, scenarios, JuMP formulations, results
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** PowerSystems.jl data layer, JuMP models, and result serialization
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate architecture, steep learning curve
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No systematic benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Strong operations framework, not a nonlinear network solver
  - **Details:** It is strong for production-cost, unit-commitment, reserves, and dispatch studies, but is not a
    nonlinear network-analysis platform.
- **Implementation quality (overall):** Operations models are structured and reusable; electrical fidelity, topology,
  GUI, and direct PF/OPF capabilities are outside its core.

### [PyPSA](https://github.com/PyPSA/PyPSA)

- **Primary scope:** Energy-system planning and linear optimization
  - **Details:** This defines the comparison boundary for PyPSA; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes, separate PF path
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Newton-Raphson nonlinear PF; linearized AC/DC PF
  - **Details:** The nonlinear method is separate from the linearized network formulations; neither establishes a
    coupled nonlinear AC/DC PF.
- **True nonlinear AC/DC PF:** No for requested criterion
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No documented full hybrid OPF
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No EMT suite
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong planning, dispatch, UC, sector coupling**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** storage, hydro, renewable time series, sector coupling, clustering, Linopy, solvers
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Import/export utilities; broad workflow use, but format fidelity is
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** None in core
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate for planning; weak detailed-grid guarantees
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** Comparable-software list only; no numerical benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Excellent planning framework, routinely over-scored as a solver
  - **Details:** It is excellent for planning and multi-energy optimization, but its linear network focus and
    separate nonlinear PF path do not make it a complete electrical solver.
- **Implementation quality (overall):** Strong within its planning abstraction; nonlinear fidelity, node-breaker
  handling, controls, and application guarantees are narrower.

### [PYPOWER](https://github.com/rwl/PYPOWER)

- **Primary scope:** Legacy Python PF/OPF compatibility layer
  - **Details:** This defines the comparison boundary for PYPOWER; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Newton; fast-decoupled; DC; legacy continuation support
  - **Details:** The methods follow the MATPOWER-era case and option model; continuation support is inherited or
    weakly evidenced in the current Python project.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Limited
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Limited OPF
  - **Details:** PYPOWER retains legacy AC/DC OPF functionality, but offers no modern planning stack or integrated
    workflow.
- **Other documented features:** AC/DC OPF, continuation inherited from MATPOWER, cases, procedural tests
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** MATPOWER case-file compatibility; narrow legacy interchange surface
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre legacy API
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Mediocre
  - **Details:** Documentation exists but is fragmented, stale, or insufficiently connected to
    complete workflows.
- **Commercial validation:** No systematic benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Compatibility/research implementation, not a modern platform
  - **Details:** It remains useful as a compact legacy compatibility layer, but does not provide a modern
    integrated solver platform or engineering workflow.
- **Implementation quality (overall):** Numerical heritage is serviceable for research; maintenance, typing, topology,
  extensibility, and UX guarantees are mediocre.

### [PSAT](https://github.com/Sinan81/PSAT)

- **Primary scope:** MATLAB/Octave PF, dynamics, FACTS/HVDC
  - **Details:** This defines the comparison boundary for PSAT; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Classical AC PF; continuation; exact iterative-method set not verified
  - **Details:** The project documents classical PF and continuation studies, but the reviewed evidence does not
    establish a current, complete method catalogue.
- **True nonlinear AC/DC PF:** Partial/legacy
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No modern complete hybrid OPF established
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Limited
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** **Yes, classical dynamic studies**
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Limited OPF and placement
  - **Details:** PSAT includes limited OPF and placement studies, but not a modern integrated planning or nonlinear
    AC/DC optimization platform.
- **Other documented features:** small-signal, transient stability, FACTS, HVDC, eigenanalysis, GUI studies
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** MATLAB/Octave data files and scripts; limited modern utility-format
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Moderate teaching GUI
  - **Details:** The interface supports a narrower or indirect workflow and should not be treated as a
    full engineering GUI.
- **Coding/API:** Mediocre
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Mediocre
  - **Details:** Documentation exists but is fragmented, stale, or insufficiently connected to
    complete workflows.
- **Commercial validation:** No current systematic benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Historically useful academic tool with legacy limitations
  - **Details:** It remains useful for classical MATLAB PF, dynamics, FACTS, and HVDC studies, but its legacy
    workflow limits present-day engineering use.
- **Implementation quality (overall):** Classical algorithms are useful; maintenance, interoperability, GUI modernity,
  hybrid AC/DC coverage, and topology guarantees are limited.

### [lightsim2grid](https://github.com/Grid2op/lightsim2grid)

- **Primary scope:** High-performance PF backend
  - **Details:** This defines the comparison boundary for lightsim2grid; capabilities outside this
    scope are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** High-performance AC Newton PF; DC PF support
  - **Details:** The backend is optimized for repeated PF execution; it is not a general formulation laboratory or
    standalone study application.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** No standalone optimization
  - **Details:** No standalone optimization is provided; the project is a PF backend and can be used inside other
    optimization workflows.
- **Other documented features:** C++ sparse backend, Grid2Op integration, AC/DC modes, high-throughput PF
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Grid2Op/Python integration; no broad engineering-format layer
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate backend API, poor standalone UX
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Good for backend use
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No direct comparison found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Useful accelerator, not a study application
  - **Details:** It is a useful high-performance PF backend, but not a standalone study environment or commercial
    replacement with model, topology, and result-management ownership.
- **Implementation quality (overall):** Focused backend implementation is effective for supported cases; model coverage,
  topology, OPF, GUI, and standalone workflow are narrow.

### [rapidPF](https://github.com/KIT-IAI/rapidPF)

- **Primary scope:** Distributed/parallel PF research
  - **Details:** This defines the comparison boundary for rapidPF; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Yes, narrow
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** Distributed PF formulation; exact algorithm variants not established
  - **Details:** The project is a research implementation for distributed PF and does not provide a source-verified
    general method catalogue.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No complete implementation
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** No
  - **Details:** No optimization capability was established; the project is focused on distributed PF research.
- **Other documented features:** distributed partitioning, parallel PF, research experiments
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Research data/examples; no broad utility-format interoperability
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre research API
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Mediocre
  - **Details:** Documentation exists but is fragmented, stale, or insufficiently connected to
    complete workflows.
- **Commercial validation:** No direct comparison found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Narrow research implementation
  - **Details:** It should be evaluated as a distributed PF research implementation, not as a complete power-system
    suite or engineering application.
- **Implementation quality (overall):** Useful for its target experiments; abstraction, topology, documentation,
  validation, and user workflow remain mediocre.

### [InterPSS](https://github.com/InterPSS-Project/ipss-plugin)

- **Primary scope:** Java power-system analysis framework
  - **Details:** This defines the comparison boundary for InterPSS; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Yes
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** AC and DC PF; exact iterative-method set not verified
  - **Details:** The framework documents PF capabilities, but the reviewed evidence is insufficient to enumerate
    current algorithm implementations reliably.
- **True nonlinear AC/DC PF:** Unknown/partial
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** Not established
  - **Details:** The feature is restricted, external, or insufficiently evidenced for the complete
    hybrid OPF criterion.
- **Complete topology processing:** Partial
  - **Details:** Topology operations exist, but the complete
    connectivity-to-island-solve-to-reassembly contract is not established.
- **Node-breaker:** Partial/unclear
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** Study-dependent
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** PF/OPF and extensions
  - **Details:** PF/OPF and extensions are documented, but the reviewed evidence does not establish a complete,
    source-verified planning and optimization workflow.
- **Other documented features:** Java plugins, data import, PF, dynamics, stability, web integrations
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Import/export parsers and plugins; breadth and semantic fidelity are unclear
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Mediocre/unclear
  - **Details:** The interface supports a narrower or indirect workflow and should not be treated as a
    full engineering GUI.
- **Coding/API:** Moderate for Java developers
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Mediocre
  - **Details:** Documentation exists but is fragmented, stale, or insufficiently connected to
    complete workflows.
- **Commercial validation:** No systematic benchmark found
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Potentially broad, insufficiently evidenced
  - **Details:** The project may cover broad studies, but the reviewed evidence does not establish a complete,
    dependable engineering workflow across those claims.
- **Implementation quality (overall):** Java object and plug-in architecture is promising; documentation, topology,
  GUI, and source-verifiable feature coverage remain uncertain.

### [OpenIPSL](https://github.com/OpenIPSL/OpenIPSL)

- **Primary scope:** Modelica dynamic-model library
  - **Details:** This defines the comparison boundary for OpenIPSL; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Model-dependent
  - **Details:** Some or delegated capability exists, but the dossier does not establish complete,
    uniform nonlinear PF coverage.
- **Power-flow methods / formulations:** No standalone PF algorithm
  - **Details:** OpenIPSL supplies Modelica dynamic models; PF and initialization are performed through the
    surrounding Modelica toolchain.
- **True nonlinear AC/DC PF:** Partial model-library capability
  - **Details:** The project has some AC/DC or converter behavior, but not the complete joint static
    nonlinear criterion.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Limited/solver-dependent
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** Partial
  - **Details:** Switches or connectivity features exist, but a complete node-breaker model and
    workflow are not established.
- **Dynamics / EMT:** **Yes, dynamic models**
  - **Details:** This is a meaningful dynamic capability, but it does not imply static nonlinear AC/DC
    PF or OPF.
- **Optimization / planning:** No native OPF
  - **Details:** No native OPF was established; optimization would have to be built around the Modelica simulation
    models.
- **Other documented features:** Modelica components, initialization, events, phasor dynamics, library tests
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Modelica library/tool formats; interoperability depends on the Modelica
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Delegated to Modelica tools
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre-to-moderate
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No verified commercial benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Valuable model library, not a study application
  - **Details:** It is a valuable Modelica dynamic-model library, but not a complete grid-study application or
    nonlinear OPF platform.
- **Implementation quality (overall):** Model reuse and equation implementation are useful; solver initialization,
  topology, GUI, and workflow quality depend on external tools.

### [OpenModelica](https://github.com/OpenModelica/OpenModelica)

- **Primary scope:** General Modelica compiler and environment
  - **Details:** This defines the comparison boundary for OpenModelica; capabilities outside this
    scope are not inferred.
- **Nonlinear AC PF:** Model-dependent
  - **Details:** Some or delegated capability exists, but the dossier does not establish complete,
    uniform nonlinear PF coverage.
- **Power-flow methods / formulations:** No native power-flow algorithm
  - **Details:** OpenModelica is a general Modelica environment; grid PF methods come from external libraries and
    models.
- **True nonlinear AC/DC PF:** Model-dependent
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No native platform feature
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Generic equation reduction only
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No platform feature
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** **Yes, if external models provide it**
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** No native grid optimization
  - **Details:** No native grid optimization was established; the platform provides general modeling and simulation
    infrastructure.
- **Other documented features:** compiler, FMI, symbolic processing, simulation runtime, OMEdit
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Modelica, FMI, and generic import/export; grid semantics come from
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Moderate development GUI
  - **Details:** The interface supports a narrower or indirect workflow and should not be treated as a
    full engineering GUI.
- **Coding/API:** Moderate for modelers
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No platform-wide benchmark
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** General modeling platform, not a grid solver
  - **Details:** It is a capable general Modelica compiler and environment, but power-system capabilities depend
    on external libraries and models rather than being native to the platform.
- **Implementation quality (overall):** Compiler and equation processing are substantial; grid-specific topology,
  PF, OPF, controls, and study workflow are not native guarantees.

### [Calliope](https://github.com/calliope-project/calliope)

- **Primary scope:** Energy-system capacity planning
  - **Details:** This defines the comparison boundary for Calliope; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** No
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No power-flow algorithm
  - **Details:** Calliope is an energy-system planning framework and does not solve electrical network equations.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong capacity-expansion optimization**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** capacity expansion, dispatch, storage, time resolution, regional aggregation
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Configuration and tabular energy-model data; no electrical utility-format bridge
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate for planners
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No direct comparison
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Useful energy planner, not an electrical solver
  - **Details:** It is useful for energy-system capacity planning, but it is not a detailed nonlinear PF, topology,
    or grid-controls suite.
- **Implementation quality (overall):** Planning implementation is appropriate to its scope; nonlinear electrical
  equations, node-breaker topology, and grid UX are absent.

### [oemof](https://github.com/oemof/oemof-solph)

- **Primary scope:** Modular energy-system optimization
  - **Details:** This defines the comparison boundary for oemof; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** No
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No power-flow algorithm
  - **Details:** oemof.solph is an energy-optimization framework and does not own a nonlinear electrical PF solver.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong component/time-series optimization**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** component graphs, time series, storage, dispatch, investment, solver backends
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Python component and time-series data workflows; no broad
  - **Details:** The breadth reduces migration cost, but semantic preservation and numerical
    equivalence remain format-specific.
- **GUI:** None in core
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate modularity
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No direct comparison
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Energy optimization ecosystem, not a PF platform
  - **Details:** It is a useful modular energy-optimization ecosystem, but not a nonlinear electrical PF or
    complete topology-processing platform.
- **Implementation quality (overall):** Component and time-series composition are useful; electrical guarantees, solver
  ownership, topology, and GUI capabilities are absent.

### [SpineOpt](https://github.com/spine-tools/SpineOpt.jl)

- **Primary scope:** Temporal and stochastic energy optimization
  - **Details:** This defines the comparison boundary for SpineOpt; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** No
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No native power-flow algorithm
  - **Details:** SpineOpt provides optimization structures; electrical PF is external to the reviewed package.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong scenario and planning workflow**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** stochastic scenarios, temporal resolution, investment, dispatch, constraints
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Spine data/configuration ecosystem; no native electrical utility-format bridge
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Indirect
  - **Details:** The interface supports a narrower or indirect workflow and should not be treated as a
    full engineering GUI.
- **Coding/API:** Moderate workflow structure
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No direct comparison
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Planning model, not a network-analysis replacement
  - **Details:** It is valuable for temporal, stochastic, and planning workflows, but does not replace a nonlinear
    network-analysis application.
- **Implementation quality (overall):** Scenario and optimization structure is useful; electrical equations, topology,
  solver ownership, and GUI capabilities are indirect or absent.

### [Switch](https://github.com/switch-model/Switch)

- **Primary scope:** Long-term energy-system planning
  - **Details:** This defines the comparison boundary for Switch; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** No
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No native power-flow algorithm
  - **Details:** Switch is a planning model; it does not provide a standalone nonlinear electrical PF implementation.
- **True nonlinear AC/DC PF:** No
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** No
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** No
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** **Strong capacity expansion planning**
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** Pyomo planning, policy constraints, transmission expansion, representative periods
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Planning input files and Pyomo data; no native electrical utility-format bridge
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Moderate for planning researchers
  - **Details:** The API has useful structure, but remains materially below the complete engineering
    design standard.
- **Docs:** Good
  - **Details:** Documentation supports investigation and use, but documentation quality does not
    establish implementation correctness.
- **Commercial validation:** No direct comparison
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Planning optimizer, not a nonlinear grid solver
  - **Details:** It is a capable long-term planning model, but provides no nonlinear electrical solver or complete
    topology-processing workflow.
- **Implementation quality (overall):** Planning formulation is useful; network physics, node-breaker handling, PF/OPF
  ownership, and GUI support are absent.

### [EnergyModelsX](https://github.com/EnergyModelsX)

- **Primary scope:** Julia energy-system optimization packages
  - **Details:** This defines the comparison boundary for EnergyModelsX; capabilities outside this
    scope are not inferred.
- **Nonlinear AC PF:** No common standalone solver
  - **Details:** No qualifying nonlinear grid PF was established in the reviewed implementation and
    evidence.
- **Power-flow methods / formulations:** No unified power-flow algorithm
  - **Details:** The ecosystem provides energy-optimization packages, not one source-owned electrical PF
    implementation.
- **True nonlinear AC/DC PF:** No common capability
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** Not established
  - **Details:** The feature is restricted, external, or insufficiently evidenced for the complete
    hybrid OPF criterion.
- **Complete topology processing:** No common implementation
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** No
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** No
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Strong package-specific optimization
  - **Details:** This is a strength within the stated planning or optimization formulation, not proof
    of nonlinear network fidelity.
- **Other documented features:** JuMP packages, carriers, storage, investment, time series, package composition
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Package-specific Julia data models; no unified utility-format interface
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** None
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Mediocre for newcomers
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Mediocre
  - **Details:** Documentation exists but is fragmented, stale, or insufficiently connected to
    complete workflows.
- **Commercial validation:** No direct comparison
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Package ecosystem, not a unified electrical solver
  - **Details:** It is an ecosystem for energy optimization, not one unified electrical solver or integrated
    engineering application.
- **Implementation quality (overall):** Composition is useful for Julia modelers; feature ownership, documentation,
  topology, solver guarantees, and GUI support are fragmented.

### [PyPSSE](https://github.com/search?q=PyPSSE&type=repositories)

- **Primary scope:** Ambiguous automation/integration name
  - **Details:** This defines the comparison boundary for PyPSSE; capabilities outside this scope are
    not inferred.
- **Nonlinear AC PF:** Delegated to PSS/E
  - **Details:** Some or delegated capability exists, but the dossier does not establish complete,
    uniform nonlinear PF coverage.
- **Power-flow methods / formulations:** Delegated to proprietary PSS/E
  - **Details:** The wrapper cannot be credited with an independent method catalogue; the available algorithms depend
    on the PSS/E installation.
- **True nonlinear AC/DC PF:** Delegated to PSS/E
  - **Details:** Any qualifying capability belongs to another engine and is not an independent feature
    of this project.
- **Joint nonlinear AC/DC OPF:** Delegated to PSS/E
  - **Details:** The feature is restricted, external, or insufficiently evidenced for the complete
    hybrid OPF criterion.
- **Complete topology processing:** Delegated to PSS/E
  - **Details:** Topology processing is supplied by an external engine rather than by this project.
- **Node-breaker:** Delegated to PSS/E
  - **Details:** Node-breaker behavior belongs to an external engine or format-specific dependency.
- **Dynamics / EMT:** Delegated to PSS/E
  - **Details:** Dynamic capability depends on downstream libraries, selected models, or external
    tools.
- **Optimization / planning:** Delegated to PSS/E
  - **Details:** Optimization is delegated to proprietary PSS/E; no independent open implementation can be assessed.
- **Other documented features:** automation wrappers and file workflows only; independent features unverified
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** PSS/E file workflows delegated to the proprietary dependency
  - **Details:** The listed interfaces are useful, but parser presence alone does not prove lossless
    semantic conversion.
- **GUI:** Delegated to PSS/E
  - **Details:** Users must assemble important parts of the workflow through scripts, files, or
    external applications.
- **Coding/API:** Unknown as independent product
  - **Details:** The main burden falls on users to manage state, conversions, indices, builds, or
    failure interpretation.
- **Docs:** Unknown
  - **Details:** The evidence base is too weak for reliable feature or implementation claims.
- **Commercial validation:** Cannot assess independently
  - **Details:** No reproducible commercial-software numerical comparison was established in the
    reviewed evidence.
- **Overall position:** Must not be ranked as an independent open solver
  - **Details:** The capability belongs to the proprietary PSS/E dependency; no authoritative open implementation
    was identified that can be evaluated independently.
- **Implementation quality (overall):** Independent quality is unknown; solver, topology, GUI, and validation credit
  would belong to PSS/E rather than to this wrapper.

### [OpenEMTP](https://github.com/search?q=OpenEMTP&type=repositories)

- **Primary scope:** Ambiguous project name
  - **Details:** This defines the comparison boundary for OpenEMTP; capabilities outside this scope
    are not inferred.
- **Nonlinear AC PF:** Unknown
  - **Details:** Some or delegated capability exists, but the dossier does not establish complete,
    uniform nonlinear PF coverage.
- **Power-flow methods / formulations:** Unknown
  - **Details:** The exact project and repository are not identified, so no power-flow method can be safely
    enumerated.
- **True nonlinear AC/DC PF:** Unknown
  - **Details:** No complete joint nonlinear AC/DC static solve was established.
- **Joint nonlinear AC/DC OPF:** Unknown
  - **Details:** No single nonlinear AC/DC OPF formulation was established.
- **Complete topology processing:** Unknown
  - **Details:** No complete topology-processing workflow was established.
- **Node-breaker:** Unknown
  - **Details:** No native node-breaker capability was established.
- **Dynamics / EMT:** Unknown
  - **Details:** Dynamics or EMT is not a primary capability of this project.
- **Optimization / planning:** Unknown
  - **Details:** Optimization cannot be assessed until the exact project and repository are identified.
- **Other documented features:** unverified until exact project is identified
  - **Details:** These are additional documented features; their presence does not automatically
    establish uniform model coverage or numerical quality.
- **Compatibility / interoperability:** Unknown until the exact project and repository are identified
  - **Details:** No compatibility claim can be checked until the exact project and repository are identified.
- **GUI:** Unknown
  - **Details:** No GUI claim can be checked until the exact project and repository are identified.
- **Coding/API:** Unknown
  - **Details:** No API claim can be checked until the exact project and repository are identified.
- **Docs:** Nonexistent as a uniquely identified project
  - **Details:** No documentation set can be assessed until the exact project and repository are identified.
- **Commercial validation:** Unknown
  - **Details:** No commercial-validation claim can be checked until the exact project and repository are identified.
- **Overall position:** Requires exact repository identification before comparison
  - **Details:** The project name is not sufficient to identify an authoritative repository, solver implementation,
    or documentation set.
- **Implementation quality (overall):** Unknown rather than poor; a stronger judgement would invent evidence until the
  exact project and source are identified.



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
