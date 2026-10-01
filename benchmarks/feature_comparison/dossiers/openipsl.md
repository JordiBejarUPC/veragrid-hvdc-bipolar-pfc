# OpenIPSL

## Evidence-based professional assessment

OpenIPSL is documented as a Modelica library of power-system component models,
test networks, examples, and tests for phasor-domain dynamic analysis. That
supports an assessment for inspectable model-library work.

The documentation also makes clear that simulation uses a Modelica-compliant
tool. Solver, GUI, initialization, and topology-processing credit must
therefore be assigned to the complete tool/library workflow. Sources:
[official documentation](https://doc.openipsl.org/) and
[repository](https://github.com/OpenIPSL/OpenIPSL).

- **Class:** Open-source Modelica power-system model library; BSD-3-Clause.
- **Scope:** Phasor-domain dynamic models, test networks, linearization, and time-domain simulation through
  Modelica tools.
- **Architecture:** Electrical, control, machine, network, data, examples, and test packages.
- **Strengths:** Inspectable equation-based models and reusable benchmark networks.
- **Cautions:** Results depend on the Modelica tool and numerical solver used.
- **Official docs:** [Generated docs](https://build.openmodelica.org/Documentation/OpenIPSL.html) ·
  [Repository](https://github.com/OpenIPSL/OpenIPSL)

## Documented feature inventory

Phasor-domain electrical networks; buses and lines; synchronous machines; exciters; governors; power-system
  stabilizers; transformers; loads; events; controls; renewable and inverter models; WECC-oriented models;
  HVDC-related components; parameter data; examples; PSAT systems; tests; linearization and time-domain
  simulation through a Modelica tool.

## Documentation quality

**Good.** Generated class documentation, user guides, examples, tests, release notes, and continuous-library
  documentation are available.

## Comparison with commercial software

**No verified commercial benchmark found.** Official OpenIPSL material documents models based on standards and
  tools including PSS/E, and its test ecosystem includes PowerFactory-named cases. The reviewed sources do not
  establish simulation or test-result agreement with either commercial product.

## Topology reduction and node-breaker handling

- **Topology reduction:** Limited/solver-dependent. Modelica tools perform equation-system simplification,
  while electrical switching and network topology are represented by the models.
- **Node-breaker:** Partial. Breakers, switches, and event models can be represented, but a complete CIM
  node-breaker topology-processing pipeline is not the library’s primary documented feature.

## User experience valuation

- **Coding/API: Mediocre to good for Modelica users.** Component reuse and equations are explicit;
  power-system users unfamiliar with Modelica face a steep modeling and initialization burden.
- **GUI: Delegated.** OpenModelica/Dymola-style tools provide model GUIs, but OpenIPSL itself is a library and
  has no standalone grid GUI.

## Critical feature review

- **Phasor-domain component library:** Valuable open models; phasor-domain assumptions exclude EMT behavior.
- **Machines/exciters/governors/PSS:** Moderate classical dynamic coverage; parameter and initialization
  compatibility with commercial tools must be checked model by model.
- **Renewable/WECC models:** Important modern scope; standards-based naming does not guarantee identical
  equations or limiter behavior to PSS/E.
- **Tests/examples:** Useful reproducibility; small test systems do not prove large-system operational
  equivalence.
- **Modelica portability:** Moderate reuse; result quality depends on the Modelica tool and solver.

## Source-claim audit

- **Source-confirmed:** The repository contains Modelica electrical components, dynamic models, examples, and
  package tests/checks.
- **Narrower than the inventory wording:** Component and model presence does not prove initialization robustness,
  tool-independent numerical equivalence, or complete converter/network integration.
- **Not source-confirmed:** Complete topology processing, commercial numerical validation, or a standalone GUI.
[Audited source repository](https://github.com/OpenIPSL/OpenIPSL)

## Bottom-line assessment

**Useful open dynamic-model library, not a solver or GUI product.** OpenIPSL deserves credit for model
  transparency and standards-oriented coverage, but users must supply the simulation environment,
  initialization
  workflow, topology handling, and validation process.

## True nonlinear AC/DC hybrid capability

- **Status:** Model-library partial.
- **Nonlinear coupled AC/DC PF:** OpenIPSL can represent phasor-domain AC/DC/converter dynamics through
  Modelica, but does not itself provide a dedicated static joint AC/DC PF or joint Jacobian API.
- **Converters/DC grid:** Converter and HVDC-related models may be assembled.
- **Joint nonlinear AC/DC OPF:** Not a library feature.
- **Critique:** Do not score model expressiveness as solver availability.
