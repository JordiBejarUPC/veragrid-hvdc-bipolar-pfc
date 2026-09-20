# FMI tools-list readiness

VeraGrid has prepared a publication-ready evidence package; it is **not**
claiming an official FMI certification or an accepted tools-list entry. No
pull request is authorized or part of this phase. The overall state is
`READY_FOR_CTO_INTEGRATION`: `examples/fmi` is the selected durable repository
location, and its public URL activates only after integration into the public
default branch. Native Linux and macOS example packages remain a separate
publication-hardening gate.

## Current tools-list process

The current official website guide is fixed here to
[`modelica/fmi-standard.org` commit `b25ad9e8`](https://github.com/modelica/fmi-standard.org/blob/b25ad9e88db1f635c52afc2829b90abbbea43db1/CONTRIBUTING.md)
(content SHA-256
`d3086ef036b2406ca9b42f81effb7fcc5c075625286ed15b9ff3e76bc7e688cd`).
The corresponding
[`tools.json`](https://github.com/modelica/fmi-standard.org/blob/b25ad9e88db1f635c52afc2829b90abbbea43db1/static/assets/tools.json)
has SHA-256
`e66f9121634c238b7e8910e4c72ea1656469a72f5f421d768c27c615ed345d0e`.
It says that the tools page is generated from `tools.json`, changes are made by
pull request, and `examplesURL` points to vendor-maintained compatibility
information. Exporters should list successful importing tools and are
encouraged to publish an FMU with `_ref.csv`, optional `_in.csv`, `_ref.opt`
and `Readme.txt`. Importers should list successfully tested exporters and
FMUs. The current guide also requires quoted CSV headers, exact
`modelDescription.xml` variable names, monotonic time, C-style numeric
literals and files below 1 MB.

| Current preparation item | State | Evidence or remaining work |
| --- | --- | --- |
| Neutral tool identity and description | `READY_FOR_CTO_INTEGRATION` | The schema-valid [candidate object](veragrid_standard_examples/tools_page/tools-list-entry.candidate.json) uses `osi` for MPL-2.0, neutral wording, the confirmed vendor `eRoots Analytics`, the public VeraGrid URL, and the authorized official logo. |
| FMI versions and import/export interfaces | `READY_FOR_PUBLICATION` | The entry declares only combinations supported by the current VeraGrid implementation and bounded evidence table. |
| Vendor-owned compatibility page (`examplesURL`) | `SELECTED_PENDING_INTEGRATION` | The self-contained [tools-page view](veragrid_standard_examples/tools_page/README.md) names exporter and importer evidence. The candidate points to the selected public `examples/fmi` path; availability must be verified after CTO integration. |
| Exporter compatibility information | `READY_AS_EVIDENCE` | Simulink has authenticated evidence for the first-order fixture plus GENSAL, TGOV1 and ESDC2A across FMI 1/2/3 CS/ME. PowerFactory has authenticated evidence for all twelve applicable GENSAL, TGOV1 and ESDC2A FMI 2/3 CS/ME cells; FMI 1 is not supported by that importer. |
| Importer compatibility information | `READY_AS_BOUNDED_EVIDENCE` | OpenModelica SMIB supplies one documented external-exporter/model-family lane. The current tools-list guide requires truthful successful examples and reproduction details, not the archived 3x3 matrix. Other rows must not be inferred from FMPy-only tests. |
| Public example FMU package | `READY_FOR_CTO_INTEGRATION` | The derived [win64 tools-page candidate](veragrid_standard_examples/tools_page/win64/README.md) contains all 18 Windows FMUs in separate folders, quoted CSV headers, `_ref.opt`, and exact-case `Readme.txt`. FMU byte identity and the canonical license are preserved. Native Linux and macOS packages do not yet exist and remain an explicit separate gate. The retained package notices are immutable provenance from before selection of `examples/fmi`. |
| Official tools-list PR | `NOT_STARTED` | Explicitly deferred until the public URL and native-platform package gate are complete and a later explicit authorization is recorded. |

## Evidence boundaries

The repository distinguishes dependency resolution, FMI execution,
release-platform support, and official certification or listing. The
[local toolchain platform evidence](TOOLCHAIN_PLATFORM_EVIDENCE.md) records a
successful local Windows, Linux, and macOS dependency-resolution observation
for one Forgejo-only commit. It did not execute FMUs and therefore does not
prove FMI runtime execution on those operating systems. The candidate's
`platforms` field declares confirmed release/source support for macOS, Linux,
Windows, and Source Code. Numerical compatibility claims remain owned by
[the master campaign inventory](INTEROPERABILITY_STATUS.md), while release and
official-admission claims remain gated here.

The current published examples are Windows binaries only and contain no
embedded source-code payload. The platform labels therefore describe VeraGrid
availability and source distribution, not the binary contents of this sample
package. Native Linux and macOS examples require host-matching generation and
execution evidence before publication.

## Review precedents from real tools-list submissions

These merged submissions show what maintainers actually requested. They are
review precedents, not additional normative requirements.

| Tool and pull request | Maintainer request | VeraGrid preparation consequence |
| --- | --- | --- |
| [FastSim #903](https://github.com/modelica/fmi-standard.org/pull/903) | Provide generated FMUs for direct download, describe import tests with FMUs from other tools, and preferably include binaries for supported platforms. | Keep the canonical FMUs downloadable, name every importing tool and version, retain third-party importer evidence, and do not claim an untested platform binary. |
| [AgentLib #847](https://github.com/modelica/fmi-standard.org/pull/847) | Make `examplesURL` self-explanatory with at least a README stating which FMUs, exporting tools and Reference FMUs were tested. | The compatibility page must be understandable without inspecting scripts or receipts and must separate VeraGrid-exporter from VeraGrid-importer evidence. |
| [Quix FMU Runner #856](https://github.com/modelica/fmi-standard.org/pull/856) | Remove an unrelated news post and document which sample FMUs were tested at `examplesURL`. | Keep the future PR limited to the tool entry and optional logo; publish the compatibility matrix before linking it. |
| [PathSim #799](https://github.com/modelica/fmi-standard.org/pull/799) and [#814](https://github.com/modelica/fmi-standard.org/pull/814) | The initial focused entry was approved; a later PR corrected its URL. | Resolve and verify every public URL before submission so the first entry is durable. |

## Prospective `tools.json` entry

The repository now contains a schema-valid
[`tools-list-entry.candidate.json`](veragrid_standard_examples/tools_page/tools-list-entry.candidate.json)
with only upstream fields. It is paired with
[`submission-gates.json`](veragrid_standard_examples/tools_page/submission-gates.json),
whose status is `READY_FOR_CTO_INTEGRATION`. The candidate can be copied only
after the selected public URL is active, the remaining native-platform gate is
closed, and a later explicit pull-request authorization is recorded.

| Field | Prospective value | Gate |
| --- | --- | --- |
| `name` | `VeraGrid` | Ready |
| `license` | `osi` | Ready: MPL-2.0 is OSI approved |
| `url` | `https://github.com/SanPen/VeraGrid` | Ready: public VeraGrid repository |
| `logo` | `eroots-analytics.svg` | Ready: official eRoots Analytics mark; display explicitly authorized; SHA-256 `28d5a48d00f6b523dd7199b3d0eb90b2e0455a5cc9d054b917addfc2a86a6d60` |
| `vendor` | `eRoots Analytics` | Confirmed by André on 2026-09-18 |
| `vendorURL` | `https://eroots.tech/` | Ready: public vendor site |
| `examplesURL` | `https://github.com/SanPen/VeraGrid/tree/master/examples/fmi` | Selected; activation and link verification wait for CTO integration into the public default branch |
| `description` | `Power-system modelling, analysis and simulation software` | Ready; neutral and does not repeat table fields |
| `features` | `[]` | Ready; reserved field |
| `platforms` | `macOS`, `Linux`, `Windows`, `Source Code` | Confirmed release/source support; local CI provisioning is not represented as per-platform FMI execution evidence |
| `interfaces` | `GUI`, `CLI`, `library` | Ready from the maintained package topology |
| `fmiVersions` | `1.0`, `2.0`, `3.0` | Ready from current import/export implementation and tests |
| `fmuExport` | `CS`, `ME` | Ready from current implementation and external importer evidence |
| `fmuImport` | `CS`, `ME` | Implementation-ready; compatibility page retains the narrower external-exporter evidence |
| `layeredStandards` | `[]` | Ready; none claimed |

## Historical cross-check readiness

The following section is a conservative gap analysis against the **archived**
Cross-Check 4.1 rules, not the current tools-list admission requirement. The
source is fixed to
[`modelica/fmi-cross-check` commit `55c6704b`](https://github.com/modelica/fmi-cross-check/blob/55c6704bbcaed3e0f4f788a02af0aba08b7faa4a/FMI-CROSS-CHECK-RULES.md)
(content SHA-256
`7debe8a74c57184f1133a38facb14466614f7fa248634d5c847a6f9a5e6f1b05`).

Those archived rules required an exporter to publish at least three FMUs for
each claimed platform and FMI variant, with another vendor successfully
importing at least three for green status. An importer needed three FMUs from
each of three other exporting vendors for one platform: a 3 vendors by 3 FMUs
matrix.

### VeraGrid as exporter: three distinct model families

Changing FMI version or CS/ME mode does not create a new model family. The six
first-order variants therefore count as one family.

| VeraGrid model family | Other-vendor importer evidence | Evidence status | Architectural disposition |
| --- | --- | --- | --- |
| Normalized first-order fixture | Simulink: FMI 1/2/3 CS/ME; PowerFactory: FMI 2 CS/ME and FMI 3 CS/ME with the documented compatibility profile | `PASS` for the exact recorded cells | `READY_AS_EVIDENCE`; binary publication still requires identity and redistribution checks |
| GENSAL | Simulink R2025b Update 1: FMI 1/2/3 CS/ME; PowerFactory 2025 SP4: FMI 2/3 CS/ME | `PASS` 6/6 Simulink and 4/4 PowerFactory | Existing standard template reused; any permanent `src`/network example location remains `DEFERRED_CTO` |
| TGOV1 | Simulink R2025b Update 1: FMI 1/2/3 CS/ME; PowerFactory 2025 SP4: FMI 2/3 CS/ME | `PASS` 6/6 Simulink and 4/4 PowerFactory | Existing standard template reused; any permanent `src`/network example location remains `DEFERRED_CTO` |
| ESDC2A | Simulink R2025b Update 1: FMI 1/2/3 CS/ME; PowerFactory 2025 SP4: FMI 2/3 CS/ME | `PASS` 6/6 Simulink and 4/4 PowerFactory | Existing standard template reused; any permanent `src`/network example location remains `DEFERRED_CTO` |

The historical exporter-family count is now four families with licensed
Simulink importer evidence. PowerFactory covers all twelve applicable FMI 2/3
cells for the three electrical families and remains reported separately;
publication in the archived cross-check structure has not been performed.
FMI versions or CS/ME variants do not multiply the family count.

### VeraGrid as importer: optional archived hardening

The current tools-list contribution guide does not require the archived 3x3
importer matrix. VeraGrid's bounded external-exporter evidence is the documented
OpenModelica SMIB FMI 2.0 Co-Simulation lane. Reference FMUs and FMPy-backed
runs remain useful internal coverage, but are not counted as additional
external exporting tools.

A future campaign may add FMUs from genuinely new exporting tools as optional
hardening. It must record exact tool versions, FMU identities, successful
simulation results, and reproduction instructions. Missing rows from the
archived matrix are not a current listing or release gate.

## Next gated work

1. Integrate the selected `examples/fmi` tree through the CTO-controlled branch
   flow, then verify the prepared `examplesURL` on the public default branch.
2. Run the separate native-platform case to generate and execute Linux and
   macOS example FMUs on matching hosts, preserving exact architecture and
   provenance receipts, and run a current FMI checker against published hashes.
3. Open no upstream tools-list PR until those checks are complete and a later
   explicit authorization is recorded.

Additional importer campaigns with genuinely new exporting tools remain
optional hardening. They are not a blocker for the current publication-ready
package and must include only exact tools, FMUs, versions, results, and
reproduction steps actually exercised.
