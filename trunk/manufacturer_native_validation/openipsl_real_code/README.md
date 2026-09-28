# OpenIPSL real-code manufacturer-native benchmark

This private evidence package exercises the pinned GFM/GFL controller from
OpenIPSL pull request 362 through VeraGrid's unchanged IEEE/CIGRE 1.1 isolated
runtime. It is validation material, not an OpenIPSL release certification or a
claim of cross-tool numerical agreement.

## Pinned source and compatibility derivative

- Upstream commit: `3c15968f248b155a2fb4e9a47727980816967aa4`
- `GFM_GFL_IBR.c` SHA-256: `39ed9abb87004d983856bf844e20cab75a5506c14b4f7ec5a0c293804080ee61`
- License: BSD-3-Clause
- Interface: IEEE/CIGRE 1.1, EMT, native sample period `10 µs`

The published DLL is PE32/x86 and cannot run in VeraGrid's Windows x64 worker.
An exact x64 rebuild of the upstream source is also rejected because the source
leaves `EMT_RMS_Mode` unset and omits the mandatory `Model_FirstCall` and
`Model_Iterate` exports. The retained patch makes only these three compatibility
changes:

1. declare `EMT_RMS_Mode = 1`;
2. add a no-op `Model_FirstCall`;
3. add a no-op `Model_Iterate` for the EMT-only model.

The patch does not change controller equations, parameters, state initialization,
state updates, or outputs. Third-party source and binaries are deliberately not
stored in this repository.

## Functional result

The compatibility derivative compiled as PE32+ x64 and passed VeraGrid's
unchanged inspection, lifecycle, and instance-isolation qualification. Four
event scenarios each execute two isolated controller instances for 6,001
retained samples on the exact `10 µs` lattice. The complete dataset contains
24,004 primary samples, and the maximum sample-by-sample difference between
paired instances is `0.0`.

A `20 ms` interval first settles the zero-initialized controller states. This
preconditioning is not plotted or counted in the retained sample total. The
visible evidence then runs from `0 ms` to `60 ms`:

- balanced voltage sag from `1.0 pu` to `0.8 pu` at `20 ms`, restored at `40 ms`;
- external balanced-source frequency step from `60 Hz` to `59 Hz` at
  `20 ms`, with continuous electrical phase;
- electrical-power ramp from `5 MW` to `7 MW` between `20 ms` and
  `40 ms`, while the controller power reference remains `5 MW`;
- three-phase fault surrogate from `1.0 pu` to `0.1 pu` at `20 ms`,
  cleared at `30 ms`.

Voltage and current inputs are balanced physical waveforms. The power event is
imposed through the three-phase current amplitude, so the controller's measured
power follows the electrical disturbance and its output frequency shows the
droop response. The frequency event is an external-grid disturbance: because
this controller is grid-forming, its output frequency remains droop-governed
instead of copying the external `59 Hz` source. The accompanying controller
voltage trace proves that the disturbance reached the controller.

The runner checks both the applied-event span and a post-event controller
response. Observed response spans are `0.365557 Hz` for the power ramp,
`0.032837 pu` for the external-frequency disturbance, `1.041954 pu` for
the fault, and `0.231747 pu` for the voltage sag.

The CSV is the numerical authority. PNG and SVG files are derived review
figures. Cross-tool agreement remains `UNKNOWN`: the pinned upstream
contribution does not publish a machine-readable PSCAD reference trajectory.
The evidence proves deterministic execution of the real controller code in
VeraGrid; it does not claim PSCAD numerical equivalence.

## Reproduction

Provide the pinned upstream source, the exact patched derivative source, and the
compiled Windows x64 DLL to the runner:

```powershell
./.venv/Scripts/python.exe trunk/manufacturer_native_validation/openipsl_real_code/run_openipsl_real_code.py `
  --upstream-root C:/path/to/OpenIPSL `
  --upstream-source C:/path/to/GFM_GFL_IBR.c `
  --derivative-source C:/path/to/patched/GFM_GFL_IBR.c `
  --binary C:/path/to/GFM_GFL_IBR_x64.dll `
  --replace

./.venv/Scripts/python.exe -m trunk.manufacturer_native_validation.openipsl_real_code.plot_openipsl_real_code --replace
```

The runner verifies the Git revision and source identity, verifies the exact
three-element patch, runs strict qualification, executes deterministic replay,
checks finite values and event-specific dynamics, and rewrites CSV and manifest
only when `--replace` is explicit. The plotter verifies the CSV identity and
time lattice before rendering; it never reruns the simulation.

## Retained artifacts

- `openipsl-pr362-compatibility.patch`: exact external compatibility patch.
- `evidence/openipsl_gfm_gfl_events.csv`: retained four-scenario trajectories.
- `evidence/openipsl_gfm_gfl_events.manifest.json`: identities, event
  definitions, result, and artifact hashes.
- `figures/openipsl_gfm_gfl_event_responses.png`: 300 dpi review raster.
- `figures/openipsl_gfm_gfl_event_responses.svg`: vector master.