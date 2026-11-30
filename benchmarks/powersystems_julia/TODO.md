# PowerSystems / VeraGrid benchmark audit

- [x] Isolate the principal WECC trajectory mismatch: the fixture freezes the
  IEEEST speed-input state instead of preserving `x_p2 = omega - 1`.
  Restoring only the ten input equations reduces RMSE from 8.13e-5 to
  9.84e-7 pu. See [equation audit and reproduction](WECC_DISCREPANCY.md).
- [x] Implement the correct time-domain IEEEST algebraic elimination in fixture
  generation, and explicitly separate its validation from the existing
  reduced-Jacobian small-signal comparison.
- [ ] Audit the remaining ~1e-6 pu gap and rerun timings with the corrected fixture.
- [x] Complete the old/corrected comparison on the current compiled backend.
  Preserve unrelated expression sharing in the exporter to avoid AD source
  bloat; retain matched cache-hit counts, successful solves and compiler profiles.

- [ ] Audit the WECC240 nonlinear cross-engine trajectory mismatch before claiming equivalent dynamic responses or an equal-accuracy speedup. Tightening tolerances and reducing internal steps leaves about 8.13e-5 pu RMS / 2.51e-4 pu maximum voltage difference. Successful within-engine refinements agree much more closely.
  - Compare component equations, parameters/base conversions, initialization and operating points, load/network conventions, controller/limiter behavior and observable definitions.
  - Audit line-trip timing and DAE event reinitialization. Three stricter Julia settings fail at t = 1 s with IDA error-test failures; retain these as failed numerical runs, without inferring physical instability.
  - Compare mapped states, algebraic residuals and device-level signals before and after the event, then rerun an accuracy-matched timing study.

Evidence and raw results: [convergence study](results/wecc_convergence/README.md).

For the current slide, use the explicitly labeled shared illustrative response. Preserve independent traces and all measured timings; do not interpret the shared curve as validation of cross-engine agreement.
