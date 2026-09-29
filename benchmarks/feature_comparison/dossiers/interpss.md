# InterPSS

## Evidence-based professional assessment

InterPSS documentation and publications describe Java domain objects, plugins,
parsers, power flow, short circuit, and transient stability. That supports an
assessment as an embeddable Java framework.

The reviewed public material does not make current model coverage, topology
semantics, or commercial validation as auditable as the strongest dossiers.
Sources: [project documentation](https://sites.google.com/site/interpss/),
[repository](https://github.com/InterPSS-Project/ipss-plugin), and
[architecture publication](https://arxiv.org/abs/1711.10875).

- **Class:** Java power-system simulation framework.
- **Scope:** Power flow, short circuit, transient stability, and related transmission studies.
- **Architecture:** Java domain objects, parsers, numerical engines, examples, and application integrations.
- **Strengths:** Java-native embeddability and domain APIs.
- **Cautions:** Validate current activity, licensing of modules, and model/solver coverage.
- **Official sources:** [Documentation](https://sites.google.com/site/interpss/) ·
  [Repository](https://github.com/InterPSS-Project/ipss-plugin)

## Documented feature inventory

AC/DC power flow; short circuit; transient stability; dynamic models; network topology; transformer,
  generator, load, line, and control models; import/export parsers; Java object model; plugin architecture;
  GUI/web integrations; scripting and application embedding; examples and test systems.

## Documentation quality

**Mediocre.** User and developer material exists, but the documentation is less centralized and less
  consistently current than the strongest projects in this set.

## Comparison with commercial software

**No systematic official comparison found.** InterPSS has the scope to reproduce common studies and parse
  common data, but the reviewed official material does not demonstrate broad commercial-software validation.

## Topology reduction and node-breaker handling

- **Topology reduction:** Partial. Network topology objects, islanding, branch status, and reduction utilities
  are available in the framework, but documentation evidence is less centralized.
- **Node-breaker:** Partial/unclear. Switch and substation objects may be represented through plugins, but a
  complete official node-breaker workflow was not confirmed.

## User experience valuation

- **Coding/API: Moderate for Java developers, mediocre for power engineers.** An object model and plugins are
  better foundations than raw arrays, but Java/build/plugin complexity is substantial.
- **GUI: Mediocre/unclear.** GUI/web integrations exist, but the reviewed documentation does not establish a
  polished, current, end-to-end engineering GUI.

## Critical feature review

- **PF/short circuit:** Broad Java engine scope; documentation centralization and currentness need
  verification.
- **Transient stability:** Useful domain coverage; model and event validation evidence is less visible than in
  leading projects.
- **Java object model:** Moderate for embedded applications; Java ecosystem/build complexity may limit casual use.
- **Plugins/parsers:** Valuable integration surface; parser support is not numerical equivalence to source
  tools.

## Source-claim audit

- **Documentation-confirmed:** The official plugin repository is presented as containing Java network models,
  analysis plugins, parsers, examples, and test material.
- **Source audit status:** The repository source was not yet inspected module by module, so feature wiring and
  test coverage remain unverified here.
- **Not source-confirmed:** A complete topology-processing pipeline, commercial numerical validation, or one
  unified GUI workflow.
[Source repository pending audit](https://github.com/InterPSS-Project/ipss-plugin)

## Bottom-line assessment

**Potentially capable Java framework with insufficiently demonstrated current maturity.** InterPSS should not
  receive high marks merely for listing many studies; current documentation, regression evidence, topology
  semantics, and commercial comparisons need direct verification.

## True nonlinear AC/DC hybrid capability

- **Status:** Unknown/partial.
- **Nonlinear coupled AC/DC PF:** AC PF and some HVDC/converter study capability are plausible, but the
  reviewed documentation does not show a joint AC/DC Jacobian contract.
- **Converters/DC grid:** Must be verified in the exact plugin/model version.
- **Joint nonlinear AC/DC OPF:** Not established by the reviewed documentation.
- **Critique:** No full credit without executable evidence for coupled residuals, converter controls, and OPF.
