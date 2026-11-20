# IEEE14 ESST3A LAW2 upper-limit event

Run from the repository root:

```bash
.venv/bin/python -m benchmarks.andes_rms.IEEE14.run_andes_esst3a_limit
.venv/bin/python -m benchmarks.andes_rms.IEEE14.run_veragrid_esst3a_limit
.venv/bin/python benchmarks/andes_rms/IEEE14/resample_andes_esst3a_limit.py
.venv/bin/python -m benchmarks.andes_rms.IEEE14.compare_esst3a_limit
.venv/bin/python -m benchmarks.andes_rms.IEEE14.cover_esst3a_limit
```

Both models use the IEEE14 event setup with ESST3A 2 / generator 1 VMMAX changed to 0.43595 pu, above its approximately 0.435846 pu initial LAW2 state. The ANDES workbook is `../ieee14_esst3a_limit.xlsx`; the VeraGrid fixture is `../ieee14_esst3a_limit.veragrid`, reopened to confirm the configured value. All four VeraGrid ESST3A VE sources are live, as in the separately archived all-live baseline, isolating this limit difference. The user-specified limit in the connected VeraGrid template is registered but is not used by its LAW2 derivative.

Both runs report convergence to 2 s. The actual ANDES LAW2 values reach but do not exceed 0.43595; the fixed-grid VeraGrid trajectory reaches 0.4362372383, exceeding the bound by 0.0002872383. Its 56-state output is identical at saved precision to the unrestricted all-live VeraGrid run. The script plots the raw ANDES and VeraGrid samples directly.

ANDES stores 2,006 strictly increasing samples with a minimum step of approximately 0.0003164 s, while VeraGrid stores 2,001 samples at 1 ms. The raw ANDES files retain its actual grid; `state_trajectory.csv` and `algebraic_trajectory.csv` in `ANDES/` are explicitly linearly interpolated onto the VeraGrid grid for the numerical comparisons. The imposed speed-step sample at 0.2 s is replaced with the post-step ANDES value before interpolation. Therefore comparison metrics include interpolation effects, especially around the limiter transition; they are not fixed-grid solver-to-solver residuals.

The coverage ledger accounts for all 66 ANDES state labels: 56 compared coupled states, four saved algebraic mappings and six offline frequency-meter replays. Every method is labelled as involving interpolated ANDES data, and the replays are not coupled states. The per-state and per-exciter metric tables, raw and interpolated trajectories, logs and plots are archived. This demonstrates the configured limit difference in one scenario, not the governing-standard requirements or all limit cases.
