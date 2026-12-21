# SDDP implementation experiments

`sddp_benchmark.py` is the single comparison harness for SDDP experiments. It
uses the client-facing `SDDP_demo.veragrid` case by default, reloads the grid
for every repetition, fixes the random seed, and rejects differing numerical
fingerprints before reporting timings.

Run from the VeraGrid repository root:

```bash
.venv/bin/python -m trunk.sddp.sddp_benchmark --repetitions 3
```

Persist a baseline before running a candidate, then make the candidate prove its
final result remains within the harness's two-parts-per-million bound tolerance:

```bash
.venv/bin/python -m trunk.sddp.sddp_benchmark --implementation baseline --output /tmp/sddp-baseline.json
.venv/bin/python -m trunk.sddp.sddp_benchmark --implementation highs-cached --reference /tmp/sddp-baseline.json
```

The baseline is `sddp_implementation_baseline.py`, which calls the original
rebuild-on-solve driver. The shipped `SddpDriver` is now the cached native
HiGHS driver in `src/VeraGridEngine/Simulations/Sddp/sddp_driver.py`:
it keeps one model per stage/scenario and updates incoming storage rows and
appended cut rows without repeated PuLP exports. New candidates belong in a
separate `sddp_implementation_<name>.py` file and are registered only when they
are a complete, correctness-preserving implementation. Benchmark output is
written to `trunk/sddp/results/` and is not source code.

Compare candidates using identical `--iterations`, `--forward-samples`, and
`--random-seed` values. A candidate is eligible only when it matches the
baseline's iteration count, cut count, final-policy convergence fingerprint, and
terminal lower and upper bounds within the stated numerical tolerance.

`highs-cached-hm3` uses the same public m3 API but compiles every reservoir
state balance in canonical hm3. Existing users remain on the m3 formulation by
default; this variant exists solely to measure the numerical-scaling hypothesis.
