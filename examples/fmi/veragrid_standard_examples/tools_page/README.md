# VeraGrid FMI tools-page publication candidate

This vendor-maintained compatibility view is ready for CTO integration in
preparation for a future VeraGrid entry in the FMI tools list. It is **not** an
official FMI certification or an accepted tools-list entry. The
machine-readable status is `READY_FOR_CTO_INTEGRATION`; the selected public
location becomes active only after this tree is integrated into the public
default branch.

The vendor identity is confirmed as **eRoots Analytics**. The public tool URL
is `https://github.com/SanPen/VeraGrid`, and the public vendor URL is
`https://eroots.tech/`. The candidate includes the official eRoots Analytics
logo, whose display was explicitly authorized. A later pull request still
requires separate explicit authorization.

## Proposed tool entry

[`tools-list-entry.candidate.json`](tools-list-entry.candidate.json) contains
only fields accepted by the pinned upstream `tools.json` format. Its
`examplesURL` selects the durable `examples/fmi` location on the public default
branch; URL activation remains gated on CTO integration. The confirmed platform
labels are `macOS`, `Linux`, `Windows`, and `Source Code`. They declare
release/source support and are not a claim that this package contains or has
executed native FMI binaries on every platform.

The candidate references [`eroots-analytics.svg`](eroots-analytics.svg), the
official full-colour eRoots Analytics mark (SHA-256
`28d5a48d00f6b523dd7199b3d0eb90b2e0455a5cc9d054b917addfc2a86a6d60`).

The separate
[`TOOLCHAIN_PLATFORM_EVIDENCE.md`](../../TOOLCHAIN_PLATFORM_EVIDENCE.md)
documents a commit-scoped local dependency-resolution observation on Windows,
Linux, and macOS. It did not execute FMUs and therefore does not expand the
numerical interoperability evidence. It supports the release-platform labels,
not an operating-system-specific FMI compatibility claim.

## Published example binary coverage

The current 18 downloadable example FMUs contain `win64` binaries only and no
FMI `sources/` directory. `Source Code` in the proposed tool entry refers to the
maintained VeraGrid source distribution, not to C sources embedded in these
archives. Native Linux and macOS examples must be generated and executed on the
matching hosts before those binaries can be published or claimed; that work is
an explicit gate in [`submission-gates.json`](submission-gates.json).

## VeraGrid as an exporting tool

The candidate [`win64`](win64/README.md) tree contains three physical model
families—GENSAL, TGOV1, and ESDC2A—each exported as FMI 1.0, 2.0, and 3.0 for
Co-Simulation and Model Exchange, for a total of 18 FMUs. Every FMU retains
the byte identity from the canonical catalog.

The exact FMUs were imported and simulated successfully by:

- MATLAB/Simulink R2025b Update 1: 18/18 FMI 1/2/3 CS/ME cells passed.
- DIgSILENT PowerFactory 2025 SP4: 12/12 applicable FMI 2/3 CS/ME cells
  passed; FMI 1.0 is not supported by that importer lane.
- FMPy in the canonical local preflight: 18/18 cells passed.

The reproduction recipes and numerical criteria are documented in
[`SIMULINK_VALIDATION.md`](../SIMULINK_VALIDATION.md) and
[`POWERFACTORY_VALIDATION.md`](../POWERFACTORY_VALIDATION.md). PowerFactory's
bounded importer-only FMI 3 derivatives are documented there and are not
silently represented as changes to the canonical FMUs.

## VeraGrid as an importing tool

The documented OpenModelica SMIB lane covers one external exporter and one FMI
2.0 Co-Simulation model family. FMPy-backed, reference-runner, Simulink-import,
and PowerFactory-import results are not counted as additional evidence that
VeraGrid imports FMUs from other exporting tools. See the full
[`INTEROPERABILITY_STATUS.md`](../../INTEROPERABILITY_STATUS.md) table for the
exact role and boundary of every campaign.

The current fmi-standard.org tools-list guide asks an importing tool to identify
successfully tested exporting tools, versions and FMUs and to provide
reproduction information. It does not require the archived Cross-Check 3x3
matrix. Additional importer campaigns with genuinely new exporting tools are
optional hardening; no unexecuted cell is presented as evidence or as a current
listing gate.

## Provenance and reproducibility

The builder
[`prepare_tools_page_examples.py`](../prepare_tools_page_examples.py) verifies
the sealed 94-entry canonical inventory, checks exact FMU/CSV variable names,
quotes CSV headers, retains repeated event timestamps without allowing time to
decrease, preserves the canonical license, writes a truthful derived
`SOURCE.md`, and atomically publishes only to an absent destination. The
derived source notice binds the public origin, base source commit, recipe hash,
and publication condition. The canonical `published/win64` evidence and its
original `SOURCE.md` are never rewritten.