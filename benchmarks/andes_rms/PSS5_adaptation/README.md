# PSS5 post-limit adaptation: symbolic component check

Run from the repository root:

```sh
.venv/bin/python benchmarks/andes_rms/PSS5_adaptation/check_adaptation.py
```

The script evaluates the actual constructed PSS5 output residual over prescribed phase-output values. Measured electrical power is held at 0.5 pu, above the 0.25 pu adaptation threshold; gain is 1, pre-adaptation limits are ±0.1 pu and output deadband is zero. Both the enabled and disabled construction branches are evaluated. With adaptation enabled, zero phase output produces +0.05 pu and a positively saturated request produces +0.15 pu. Without adaptation those results are 0 and +0.1 pu. Assertions check these values; the CSV and figure include the full sweep.

This is a static residual evaluation, not a simulation or comparison with ANDES. It does not establish the intended PSS5 diagram, host initialization or reachable operating conditions. There is no network or `.veragrid` case for this isolated experiment.
