# VSC event simulation validation — 2026-11-10

## Complete two-converter export: passed

Source: `src/tests/data/grids/DGS/hvdc_vsc_v1_complete_static_dynamic.dgs` (repository root), SHA-256
`32d22863fd68d8b23bb2cad0b7300f5b281abd142d4f633aa87307014897d581`.
Its native file header identifies PowerFactory 25.0.6.0, project
HVDC VSC validation exports, Base study case (2026-08-19).
Both monopolar two-level converters remain active; no import gaps were logged.
This is a different network from the incomplete PF2024 offshore/MMC export.

- Duration: **5 seconds**.
- Target: `Slave_PWM_nl`, exact imported `Q_ref` event parameter.
- Event: +0.02 pu at 0.1 s; restore the initialized reference at 0.2 s.
- Integrator: Backward Euler; Newton tolerance 1e-9, maximum 20 iterations.
- Separate no-event and event runs at **1 ms** and **0.5 ms**.
- All four runs initialized, converged, remained finite and reached 5 s:
  5,001 samples at 1 ms; 10,001 samples at 0.5 ms.
- Runtime reference traces verify actual event application and restoration.
  The aligned sample at the event instant retains the pre-event value;
  the new value appears on the following integration sample.
- No-event AC/DC voltage and P/Q traces have zero measured drift.
- The event and baseline trajectories are identical before the event.
- Peak reactive injection: **27.03665 MVAr**. Final reactive deviation from
  baseline: about **2.4e-9 MVAr** at the configured nonlinear tolerance.
- Maximum difference between time steps: **0.09002 MVAr**, **0.01644 MW**,
  **7.07e-6 pu DC voltage**, **2.75e-5 pu AC voltage**.
- Final DC deviation from baseline is about 1.84e-9 pu.

The 1400 MVA equipment-base command corresponds to 28 MVAr. Its 100 ms
pulse ends before the response fully reaches that value. These are VeraGrid
integration/response checks, not PowerFactory trajectory parity measurements.
`comparison.json` records the quantitative comparison. Validation outputs are
numerical data and Markdown reports; image artifacts are not generated.

## Offshore/MMC export: incomplete diagnostic, not a pass

Source: `../native_vsc_measurements_pf2024/vsc_complete_measurements.dgs`.
The offshore converter remains inactive (unsupported i_acdc=0); fourteen
wind controllers still contain unsupported sapprox2 source expressions.
The compiled system has 185 states, 1744 algebraic variables and 1742
algebraic equations and uses the slower least-squares correction path.

A no-event diagnostic was interrupted and saved at **0.185 s**. It already
showed large unforced changes: onshore Pac moved from -1.5430 to +0.02088 pu,
Qac from 3.2677 to 0.8240 pu, and AC voltage from 0.87083 to 0.97081 pu.
This is not a valid stationary reference for physical event validation.

A separate Qref pulse diagnostic reached the event (0.1 s) and restoration
(0.2 s), and was interrupted and saved at **0.270 s**. The actual runtime
reference changed from 1 to 1.02 and back to 1. Both interrupted runs are
marked `interrupted_for_diagnostics`; neither completed the requested second.
They are not solver-failure certificates or successful full-run validations.
The harness records initialized=None for future interrupted runs because the
solver does not expose its initialization result through the progress callback;
these earlier interrupted artifacts predate that diagnostic correction.

BESS initialization and full offshore/MMC trajectory validation remain open.

## Reproduction

From the isolated worktree, with PYTHONPATH=src and the project Python runtime:

```bash
python trunk/power_factory_validation/dgs_contract_variants/audit_vsc_event_response.py src/tests/data/grids/DGS/hvdc_vsc_v1_complete_static_dynamic.dgs --converter Slave_PWM_nl --parameter Q_ref --duration 5 --step .001 --output /tmp/vsc-event-1ms
python trunk/power_factory_validation/dgs_contract_variants/audit_vsc_event_response.py src/tests/data/grids/DGS/hvdc_vsc_v1_complete_static_dynamic.dgs --converter Slave_PWM_nl --parameter Q_ref --duration 5 --step .0005 --output /tmp/vsc-event-0p5ms
python trunk/power_factory_validation/dgs_contract_variants/compare_vsc_event_response.py /tmp/vsc-event-1ms /tmp/vsc-event-0p5ms /tmp/vsc-event-comparison
```

Each run preserves per-case JSON diagnostics, actual reference traces,
channel trajectories and complete numerical state arrays with variable names.
Archived CSVs here are gzip-compressed; NPZ arrays can be read with NumPy
without pickle. Source DGS files and engine equations were not modified for
these simulations. All results remain uncommitted.

## Automated regression

`src/tests/RMS/test_dgs_vsc_event_response.py` repeats the five-second baseline
and pulse run at 1 ms. It checks finite converged completion, a flat baseline,
identical pre-event traces, nonzero physical response, post-event recovery, and
the actual applied/restored reference trace. Result: **1 passed in 36.18 s**.
The original one-second recovery assertion was too early for the small DC
transient; the final regression uses the complete five-second validation window.
`git diff --check` passes. No engine equations changed for this experiment.

## Validation layout

The regression tests are retained under `src/tests/FileFormats/PowerFactory`
and `src/tests/RMS`. Validation tools, export corpora, numerical trajectories
and reports remain under `trunk/power_factory_validation/dgs_contract_variants`.
Generated images and plotting code remain removed. The JSON-only comparison
reproduces the saved metrics exactly and generates only `comparison.json`.
