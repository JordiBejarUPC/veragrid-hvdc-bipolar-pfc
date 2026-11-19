# IEEE14 event with all ESST3A sources live

Run from the repository root:

```bash
.venv/bin/python -m benchmarks.andes_rms.IEEE14.run_all_live_rectifiers
.venv/bin/python -m benchmarks.andes_rms.IEEE14.compare_all_live_rectifiers
.venv/bin/python -m benchmarks.andes_rms.IEEE14.cover_all_live_rectifiers
```

The runner starts with the saved IEEE14 benchmark grid and changes only the four ESST3A `VE` sources from initialized event parameters to live algebraic equations. The modified fixture is `../ieee14_all_live_rectifiers.veragrid`; it was reopened and all four changes verified. The event, power-flow options, integrator and sample grid match the saved baseline. The runner uses the existing benchmark output tree for intermediates and copies the results here.

Against the saved ANDES event, the worst maximum error of the 56 directly matched states decreases from 1.16962e-4 to 3.27221e-7. For the four affected ESST3A LAW2 states, baseline maximum errors of 4.47e-5–1.17e-4 fall to 7.93e-9–2.93e-8. The per-exciter field-voltage errors fall from 1.79e-5–5.12e-5 to 2.91e-8–9.74e-8. `all_exciters_summary.csv`, `per_state_comparison.csv`, the ESST3A 2 plot, metadata and raw VeraGrid trajectories preserve these results.

`comparison_coverage.csv` accounts for all 66 saved ANDES state labels: 56 directly paired coupled states, four saved algebraics and six offline frequency-meter replays driven by the new VeraGrid bus-angle traces. No entries remain unaccounted; the offline replay quantities are not coupled states. The experiment is limited to this one small-disturbance network case and does not check active exciter limits, other ESST3A realizations or conformance.
