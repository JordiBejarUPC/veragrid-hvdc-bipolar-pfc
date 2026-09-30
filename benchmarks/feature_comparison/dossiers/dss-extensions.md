# DSS-Extensions / AltDSS

## Evidence-based professional assessment

DSS-Extensions documents alternative OpenDSS-compatible engines and language
bindings, with AltDSS-Python providing direct Python access. That supports an
assessment as an integration and automation layer around distribution
simulation, not as an independent solver family.

The project inherits much of its model meaning from OpenDSS, so engine version,
compatibility mode, and binding behavior are evidence-critical. Sources:
[documentation](https://dss-extensions.org/) and
[organization repository](https://github.com/dss-extensions).

- **Class:** OpenDSS-compatible open-source engines and language bindings.
- **Scope:** Fast, embeddable OpenDSS-style distribution simulation.
- **Architecture:** Alternative engine builds and bindings around the OpenDSS object model; AltDSS-Python
  provides direct Python access.
- **Strengths:** Practical native/Python integration and compatibility with DSS circuits.
- **Cautions:** Benchmark engine version, compatibility mode, controls, and API overhead separately from
  OpenDSS.
- **Official docs:** [Documentation](https://dss-extensions.org/) ·
  [Organization](https://github.com/dss-extensions)

## Documentation quality

**Good.** Project documentation, API references, installation notes, and compatibility material are available,
  with OpenDSS documentation supplying much of the model semantics.

## Comparison with commercial software

**No direct systematic comparison found.** It is primarily an OpenDSS-compatible distribution engine and
  binding layer.

## Topology reduction and node-breaker handling

- **Complete topology processing:** Yes, inherited from the compatible OpenDSS engine where the documented
  reduction commands remove/merge branches, laterals, loops, and switches before solving. Confirm exact AltDSS
  engine/version behavior.
- **Node-breaker:** Partial. Switches and terminals are explicit, but the native model is not a full CIM
  ConnectivityNode-to-TopologicalNode workflow.

## User experience valuation

- **Coding/API: Moderate relative to raw OpenDSS automation.** Native/Python bindings improve embedding and batch
  control, but inherit OpenDSS’s implicit circuit and solution-state semantics.
- **GUI: None in the project.** It improves engine access, not interactive engineering design.

## Critical feature review

- **OpenDSS-compatible engine:** Valuable compatibility; inherited semantics and limitations remain.
- **Python/native bindings:** Better automation and performance access; bindings cannot fix ambiguous
  circuit-state behavior.
- **Feeder reduction/topology:** Real capability through the engine; exact results depend on version and
  save/reload discipline.
- **API breadth:** Moderate embedding surface; no integrated model validation or engineering GUI.

## Source-claim audit

- **Documentation-confirmed:** The project presents native API bindings and OpenDSS-compatible engine access.
- **Source audit status:** The repository source has not yet been inspected in this pass, so implementation
  breadth, topology behavior, and binding guarantees remain unverified here.
- **Not source-confirmed:** Commercial-software numerical validation and a standalone engineering GUI.
[Source repository pending audit](https://github.com/dss-extensions/dss_capi)

## Bottom-line assessment

**A useful engineering wrapper/engine distribution, not a new solver family.** DSS-Extensions improves OpenDSS
  automation and performance access; it inherits OpenDSS’s modeling semantics, topology limits, and lack of
  integrated GUI.

## True nonlinear AC/DC hybrid capability

- **Status:** No/partial.
- **Nonlinear coupled AC/DC PF:** The engine provides strong nonlinear AC distribution PF; a general physical
  hybrid AC/DC Newton/Jacobian solve is not documented.
- **Converters/DC grid:** OpenDSS-compatible converter/DER objects do not establish a multi-terminal DC-grid
  PF.
- **Joint nonlinear AC/DC OPF:** No documented full capability.
- **Critique:** Same strict conclusion as OpenDSS; bindings do not create missing hybrid equations.
