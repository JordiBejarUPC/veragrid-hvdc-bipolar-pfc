# PyPSSE

## Evidence-based professional assessment

The gathered material does not identify one authoritative open-source PyPSSE
project with a stable documentation set. The name appears to describe tooling
around the commercial PSS/E ecosystem, so independent solver and UX claims are
not supported.

No rating beyond “unknown/delegated” is academically defensible without an
exact repository, license, version, and dependency declaration. Source starting
point: [repository search](https://github.com/search?q=PyPSSE&type=repositories).

- **Class:** Python tooling/interface around PSS®E workflows.
- **Scope:** Automation of studies performed by the commercial Siemens PSS®E simulator.
- **Open-source status:** Do not count as an independent open-source solver without verifying the exact
  repository and license.
- **Comparison status:** Keep in an interoperability/tooling appendix unless the dependency and license are
  explicitly in scope.
- **Starting point:** [Repository search](https://github.com/search?q=PyPSSE&type=repositories)

## Documentation quality

**Unknown to mediocre.** The name does not identify one authoritative open-source project with one
  documentation set.

## Comparison with commercial software

**Delegated.** Any comparison is a comparison of the underlying PSS/E engine, not of PyPSSE itself;
  PowerFactory is not its native target.

## Topology reduction and node-breaker handling

- **Complete topology processing:** Delegated to the PSS/E engine and the specific data/automation workflow;
  PyPSSE itself is not the topology engine.
- **Node-breaker:** Delegated to PSS/E version and model format; not a PyPSSE feature.

## User experience valuation

- **Coding/API: Unknown/mediocre as a standalone product.** It may improve scripting around PSS/E, but the
  underlying proprietary API and data model remain the real constraints.
- **GUI: Delegated to PSS/E.** PyPSSE does not establish an independent GUI experience.

## Critical feature review

- **Python automation:** Potentially useful convenience; value is bounded by the proprietary PSS/E API.
- **PSS/E model access:** This is delegated capability, not an open-source solver feature.
- **Data conversion:** Must be judged against exact PSS/E version and file format; no independent guarantee.
- **GUI:** PSS/E’s GUI and licensing determine the experience, not PyPSSE.

## Bottom-line assessment

**Automation accessory, not an open-source solver.** PyPSSE should be excluded from the open-source solver
  ranking unless a specific independent implementation is identified and its license and engine independence
  are
  proven.

## True nonlinear AC/DC hybrid capability

- **Status:** Delegated to PSS/E and version/model configuration.
- **Nonlinear coupled AC/DC PF:** Not a PyPSSE capability; any support belongs to the proprietary engine.
- **Converters/DC grid:** Delegated to PSS/E’s HVDC/converter models.
- **Joint nonlinear AC/DC OPF:** Not established for PyPSSE itself.
- **Critique:** Do not credit a wrapper with capabilities supplied by a proprietary dependency.

## Source-claim audit

- **Source-confirmed:** No single authoritative open-source PyPSSE implementation was identified.
- **Not source-confirmed:** Independent solver code, topology processing, commercial validation, GUI behavior,
  or any feature attributed to the proprietary PSS/E dependency.
[Repository search](https://github.com/search?q=PyPSSE&type=repositories)
