# Private FMI interoperability handoff

> `PRIVATE_INTERNAL_ONLY`: keep this directory out of the public
> `SanPen/VeraGrid` synchronization, the public `examples/fmi` tree, and the
> upstream `fmi-standard.org` pull request. Publishing any figure requires
> separate authorization.

## Functional result

- Simulink R2025b Update 1 imported the exact VeraGrid catalog: 18/18 PASS.
- PowerFactory 2025 SP4 imported all applicable FMI 2/3 cells: 12/12 PASS.
  FMI 1 is not supported by that importer version.
- Matching hosts generated and executed 18/18 cells on each of Windows, Linux,
  and macOS: 54/54 PASS.
- VeraGrid imported and executed nine pinned FMI 2.0 CS win64 FMUs from Dymola
  2019FD01, FMI Toolbox for MATLAB 2.3, and MWorks 2021. Eight passed the
  official comparator. MWorks BouncingBall is
  `COMPLETED_WITH_FINDINGS` because its pinned FMU starts `y=10` while its
  pinned reference starts `y=20`; direct FMPy reproduces the same mismatch.

The importer receipt SHA-256 is
`028dbc3b8f570d4d5deae341c06b39f3f60f3e109dddeb9825410df835eac94b`.
These are bounded engineering results, not FMI certification or a
cross-platform byte-identity claim.

## What Santiago needs to do

1. Keep this complete private directory out of every public sync and PR.
2. Integrate the public `examples/fmi` tree and verify its public URL and links.
3. Follow the self-contained [pull-request package](pull_request/README.md)
   only after separate authorization.

The [submission checklist](pull_request/SUBMISSION_READINESS.md), exact
`tools.json` object snapshot, and exact logo snapshot are all in
`pull_request/`.

## Simulink representative gallery

The manifest binds all twelve Simulink PNG files. These three representative
wave plots are displayed for private review:

![GENSAL CS in Simulink](figures/simulink/GENSAL_cs_waves.png)

![TGOV1 ME in Simulink](figures/simulink/TGOV1_me_waves.png)

![ESDC2A CS in Simulink](figures/simulink/ESDC2A_cs_waves.png)

## PowerFactory representative gallery

The manifest binds all six PowerFactory PNG files. These three representative
comparisons are displayed for private review:

![GENSAL CS in PowerFactory](figures/powerfactory/GENSAL_cs_comparison.png)

![TGOV1 ME in PowerFactory](figures/powerfactory/TGOV1_me_comparison.png)

![ESDC2A CS in PowerFactory](figures/powerfactory/ESDC2A_cs_comparison.png)

## Cross-platform CI corroboration

The screenshot below is user-supplied visual corroboration of pipeline 64. It
is not the authoritative execution receipt; the authenticated pipeline JSON
listed in [`manifest.json`](manifest.json) remains authoritative.

![Pipeline 64 native Windows, Linux, and macOS result](figures/multiplatform/pipeline-64-native-windows-linux-macos.png)

The manifest binds all 18 industrial figures plus this separate corroborating
screenshot with their SHA-256 values and provenance boundaries.
