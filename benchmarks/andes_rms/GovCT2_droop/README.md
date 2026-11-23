# GovCT2 droop selection: symbolic component check

Run from the repository root using its Python environment:

```sh
.venv/bin/python benchmarks/andes_rms/GovCT2_droop/check_droop.py
```

The script builds each actual VeraGrid GovCT2 selection and evaluates its `SpeedErrorPu` algebraic residual with nominal speed, zero MW-integrator offset, `PRef=0.025`, `R=0.05`, no deadband and inactive ±0.05 error bounds. For electrical feedback it sweeps the measured electrical-power variable. For the other selections, the generated speed-error expression contains neither valve nor governor-output variable: the horizontal axis represents the value those signals would have, but no value can be supplied to the residual because it does not depend on either signal. The dotted reference is the hypothetical response if the selected signal entered with the same droop sign and coefficient; it is not an ANDES model.

At a selected signal value of 0.8 pu, the electrical-feedback result is -0.015 pu while the other two remain zero. Assertions check all three 61-point sweeps. The CSV and PNG record the results. This is an isolated symbolic component experiment, not a dynamic simulation or an ANDES comparison; there is no network or `.veragrid` case associated with it.
