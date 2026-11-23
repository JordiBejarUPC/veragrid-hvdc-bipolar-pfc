# IEEE14 controlled live rectifier-source event

From the repository root, run:

```bash
.venv/bin/python -m benchmarks.andes_rms.IEEE14.run_live_rectifier
.venv/bin/python -m benchmarks.andes_rms.IEEE14.compare_live_rectifier
.venv/bin/python -m benchmarks.andes_rms.IEEE14.cover_live_rectifier
```

The first script loads the same original IEEE14 fixture as the benchmark, changes only generator 1's ESST3A `VE` from its initialized event parameter to a live algebraic equation, saves `../ieee14_live_rectifier.veragrid`, and runs the same 2 s event with the same power-flow and numerical settings. It writes intermediate results through the existing dynamics benchmark runner and copies them into `VeraGrid/` here. `run.log` is the archived run output. The saved `.veragrid` file was reopened and its changed VE ownership verified.

The comparison uses the original saved ANDES event and original VeraGrid event against the new VeraGrid trajectory. All 56 directly paired states remain paired. For `LAW2_y ESST3A 2`, the maximum absolute error falls from 1.169617795e-4 to 5.02899e-7; for `vf GENROU 1`, it falls from 5.11461e-5 to 1.407364e-6. The worst remaining directly paired state error across the network is 7.66627e-5. Per-state metrics and the affected state/field plot are saved.

`comparison_coverage.csv` accounts for all 66 saved ANDES state labels: 56 direct coupled states, four mapped saved algebraic values and six offline one-way frequency-meter replays driven by the new VeraGrid bus angles. No entries are unaccounted. The offline meter states are not part of the coupled simulation; their replay trajectories and plot are saved. The controlled rerun tests one exciter in one small-step scenario, not active limits, other exciter variants or full equivalence.
