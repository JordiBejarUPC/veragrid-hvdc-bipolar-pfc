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

- [x] Audit the original WECC240 nonlinear mismatch. Restoring the ten
  stabilizer inputs reduced bus 1101 voltage RMSE from 8.13e-5 to 9.84e-7 pu.
- [ ] Validate additional WECC signals and compare runtimes at matched accuracy.
  Investigate the stricter Julia settings that fail to restart at the line trip.

Evidence and raw results: [convergence study](results/wecc_convergence/README.md).

For the current slide, use the explicitly labeled shared illustrative response. Preserve independent traces and all measured timings; do not interpret the shared curve as validation of cross-engine agreement.
