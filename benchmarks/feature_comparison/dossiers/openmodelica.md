# OpenModelica

## Evidence-based professional assessment

OpenModelica is documented as a general Modelica modeling, simulation, and
code-generation environment. That supports an assessment for equation-based
multi-domain modeling, not for a dedicated transmission/distribution solver.

Power-system capabilities depend on the selected library, model, compiler, and
numerical solver. Sources: [official documentation](https://openmodelica.org/doc)
and [official repository](https://github.com/OpenModelica/OpenModelica).

- **Class:** General-purpose open-source Modelica modeling and simulation environment.
- **Power-system role:** Platform for equation-based electrical models, not a dedicated grid solver.
- **Architecture:** Compiles Modelica equations to executable simulation code; libraries provide domain
  models.
- **Strengths:** Equation-based DAE simulation, events, initialization, and linearization.
- **Cautions:** Compare with a specific power-system library and solver configuration.
- **Official docs:** [Documentation](https://openmodelica.org/doc) ·
  [Repository](https://github.com/OpenModelica/OpenModelica)

## Documented feature inventory

Modelica equation-based modeling; nonlinear algebraic systems; differential-algebraic systems; continuous and
  discrete events; initialization; symbolic transformation; code generation; interactive OMEdit/OMNotebook
  tools; scripting; parameter sweeps; optimization interfaces; linearization/eigen-analysis; FMI
  import/export;
  compiler/runtime tooling; electrical and power-system libraries through the Modelica ecosystem.

## Documentation quality

**Good.** The platform has official user, language, compiler, tool, and library documentation. Power-system
  capability is distributed across libraries, so a project-specific feature inventory is still required.

## Comparison with commercial software

**No direct platform-wide comparison found.** Specific libraries such as OpenIPSL may validate models against
  domain tools, but OpenModelica itself is a general simulation environment rather than a PSS/E/PowerFactory
  replacement.

## Topology reduction and node-breaker handling

- **Topology reduction:** Generic equation-system index reduction and model compilation exist; power-grid
  topology reduction depends on the selected library/model.
- **Node-breaker:** Not a platform-level feature. A library such as OpenIPSL must supply any
  breaker/substation representation.

## User experience valuation

- **Coding/API: Moderate for modelers, steep for grid engineers.** Equation-based models and typed connectors are
  structurally strong, but DAE initialization, events, and compiler diagnostics require specialist expertise.
- **GUI: Moderate development GUI, not a grid-operations GUI.** OMEdit/OMNotebook support model construction and
  simulation, but not commercial transmission/distribution study management.

## Critical feature review

- **Equation-based modeling:** Moderate transparency and reuse; users must understand DAEs, initialization,
  and tool-specific translation.
- **DAE/event simulation:** Powerful general mechanism; not tuned specifically for grid topology or large
  transmission workflows.
- **Code generation/FMI:** Useful interoperability; exported models can inherit tool and solver assumptions.
- **GUI/scripting:** Moderate development environment; power-system capability depends entirely on selected
  libraries.

## Source-claim audit

- **Source-confirmed:** The source contains a Modelica compiler/runtime, symbolic transformation, simulation,
  FMI, scripting, and OMEdit-related components.
- **Narrower than the inventory wording:** General language/tool support is not a power-system feature
  implementation; electrical capabilities depend on external libraries.
- **Not source-confirmed:** Complete topology processing, commercial numerical validation, or a dedicated grid
  study application.
[Audited source repository](https://github.com/OpenModelica/OpenModelica)

## Bottom-line assessment

**Good general modeling platform, wrong category for direct solver ranking.** OpenModelica is valuable when
  equation-based model transparency matters. It is not itself a ready-made transmission/distribution study
  application.

## True nonlinear AC/DC hybrid capability

- **Status:** Model-dependent, not platform-level.
- **Nonlinear coupled AC/DC PF:** Modelica can express coupled AC/DC DAEs, but OpenModelica does not provide a
  dedicated grid PF/Jacobian/ACOPF workflow by itself.
- **Converters/DC grid:** Possible through libraries and user models.
- **Joint nonlinear AC/DC OPF:** Not a native platform feature.
- **Critique:** Modeling possibility is not delivered solver capability; the library, tool, initialization,
  and optimization stack must be named.
