# FMI tools-list submission readiness

This is a private handoff checklist for Santiago. It does not belong under
`examples/fmi` or `doc` and must not be copied into either public repository.

## Technical state

- VeraGrid-exported standard examples passed 18/18 in Simulink R2025b Update 1.
- The applicable FMI 2/3 set passed 12/12 in PowerFactory 2025 SP4; that
  importer does not support FMI 1.
- Native generation and execution passed 18/18 on Windows, Linux, and macOS.
- VeraGrid imported and executed nine pinned FMI 2.0 CS win64 FMUs from Dymola
  2019FD01, FMI Toolbox for MATLAB 2.3, and MWorks 2021. Eight passed the
  official comparator. MWorks BouncingBall is retained as
  `COMPLETED_WITH_FINDINGS` because its FMU starts `y=10` and its official
  reference starts `y=20`; direct FMPy reproduces the mismatch.

These are engineering results, not FMI certification.

## Before opening the upstream pull request

1. Integrate the public `examples/fmi` tree into the public default branch.
2. Verify that
   `https://github.com/SanPen/VeraGrid/tree/master/examples/fmi` opens without
   authentication and that every linked FMU and reproduction page resolves.
3. Confirm that the public page is self-explanatory: it names FMUs, importing
   and exporting tools, exact versions, downloadable references, and
   reproduction commands.
4. Obtain separate authorization for the upstream pull request.

## Keep the pull request small

The upstream contribution must contain only:

- one VeraGrid object inserted into the existing
  `static/assets/tools.json` array from
  [`tools-list-entry.candidate.json`](tools-list-entry.candidate.json); and
- [`eroots-analytics.svg`](eroots-analytics.svg) copied to
  `static/assets/images/logos/eroots-analytics.svg`.

Never replace the complete upstream `tools.json` file with the candidate
fragment. Do not include this private checklist, the industrial figures, the
pipeline screenshot, VeraGrid code, or unrelated formatting.

## Evidence links after integration

- Public compatibility index:
  [`examples/fmi/README.md`](../../../../examples/fmi/README.md)
- Public result table:
  [`INTEROPERABILITY_STATUS.md`](../../../../examples/fmi/INTEROPERABILITY_STATUS.md)
- Public tools-page view:
  [`tools_page/README.md`](../../../../examples/fmi/veragrid_standard_examples/tools_page/README.md)
- Downloadable 18-FMU catalog:
  [`published/win64/README.md`](../../../../examples/fmi/veragrid_standard_examples/published/win64/README.md)

The only unresolved local gate is activation and verification of the public
`examplesURL` after integration. The upstream PR remains a separately
authorized action.
