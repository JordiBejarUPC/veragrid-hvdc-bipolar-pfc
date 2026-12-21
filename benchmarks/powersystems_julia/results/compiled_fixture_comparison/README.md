# Current compiled backend: old and corrected WECC fixtures

Both fixtures completed the five-second line-trip simulation on the same
current backend. The long delay was **first-time compilation of changed
generated code**, amplified by avoidable expression rebuilding in the
initial corrected-fixture exporter. It was not a failed integration.

## Matched controls

Runs were sequential, in independent Python processes, with one BLAS
thread and identical solver settings: BDF1–5, sparse LU, atol=1e-10,
rtol=1e-7, maximum internal step=0.001 s, projection tolerance=1e-10,
five-second duration, 0.01 s output and the same line trip at 1 s.
Every completed run initialized, converged, and produced 501 finite samples.

Construction was instrumented with cProfile and Numba's compiler-event
API. Integration was not profiled. **Construction times include profiling
overhead** and are diagnostic measurements, not replacements for the
published performance benchmark. Each warm result is one run, not a
statistical timing distribution.

The existing content-addressed caches were preserved. The first corrected
run reused some kernels from the earlier interrupted attempt, so it is
not a fully cold-cache measurement. The explicit warm repeats confirm
eleven category AD cache hits and zero category AD misses per fixture.

## What made the earlier corrected export slow

1. Changing the equations changes generated-source hashes. The old fixture
   already had compatible cached kernels; the changed fixture needed new
   specializations. Initial event/AD setup was 8.54 s for the old fixture
   and 493.02 s for the initial corrected export.
2. The exporter called `Block.update_equations()` on every generator
   equation, including unrelated machine expressions. Rebuilding those
   shared graphs changed common-subexpression generation and roughly
   doubled the three stabilizer category AD kernels.
3. In Numba 0.63.1, native lowering repeatedly scans a block's assignments
   for each candidate variable. The initial corrected build spent
   **352.3 s** in `_find_singly_assigned_variable`, with about **512 million**
   calls to the assignment iterator. One new category AD specialization
   took **339.6 s**.
4. The residual coordinator embeds renamed copies of all category bodies
   in one generated module. Changing one category changes that module's
   hash and recompiles its embedded functions too. This added **118.1 s**
   in the initial corrected run; its duration includes the nested category
   compilations and must not be added to them again.

The old and corrected warm repeats before the export improvement already
showed that the multi-minute delay disappears once those specializations
are cached:

| Initial exporter, warm cache | Old fixture | Corrected fixture |
|---|---:|---:|
| Constructor, profiled | 103.08 s | 104.47 s |
| Event/AD setup, profiled | 8.58 s | 10.11 s |
| Integration | 15.80 s | 16.43 s |

See the individual summary, generated compilation durations and category inventory in
`old_warm/` and `corrected_warm/`.

## Exporter correction and validation

`generate_wecc_time_domain.py` now substitutes `x_p2 = omega - 1` only in
the state/algebraic expressions containing `x_p2`. It leaves unrelated
machine expression graphs intact. The ten redundant states are still
eliminated; no engine or third-party compiler code was changed.

A separate control replaced `x_p2` with itself in the original generator
`1333_G`. Its mathematical equation strings stayed identical, but scalar
AD source grew from **32,711 to 70,909 bytes**. The selective corrected
export generates **34,102 bytes**. This isolates graph rebuilding from
the physical stabilizer correction.

The full-backend generated category sizes confirm the same effect:

| Equivalent devices | Old AD source | Initial corrected export | Selective corrected export |
|---:|---:|---:|---:|
| 6 | 52,176 bytes | 111,977 bytes | 54,472 bytes |
| 3 | 52,611 bytes | 112,789 bytes | 54,907 bytes |
| 1 | 51,380 bytes | 111,181 bytes | 53,676 bytes |

The one-device category's compilation fell from **339.6 to 89.8 s** under
the same instrumentation. All three selective-export category AD kernels
were new cache misses in its first run, whereas only one was a miss in
the initial corrected run. Therefore their total first-build times are
not a controlled cold-cache speed ratio.

The selectively regenerated fixture completed compiled integration in
13.02 s in that first run. Its complete sampled voltage trajectory is
**exactly identical** to the initial corrected export. Against tightened
Julia, RMSE is **9.83554e-7 pu** and maximum error **2.69390e-6 pu**.

The final delivered fixture also passed a fresh-process warm-cache solve:

| Final matched warm-cache comparison | Old fixture | Final corrected fixture |
|---|---:|---:|
| Constructor, profiled | 103.08 s | 101.77 s |
| Event/AD setup, profiled | 8.58 s | 8.66 s |
| Total profiled construction | 111.66 s | 110.42 s |
| Integration | 15.80 s | 14.77 s |
| Category AD cache hits / misses | 11 / 0 | 11 / 0 |

All six compiled solves completed successfully. The final warm trajectory
also matches the expanded corrected export exactly. The small differences
between individual warm timings do not establish a statistically significant
speedup. [Comparison CSV](comparison.csv), [final settings and status](corrected_compact_warm/summary.json),
and [final category inventory](corrected_compact_warm/categories.csv) retain
the measured results. The three `probe_*.json` files retain the no-op
control and its unchanged equation fingerprints.

## Sources and reproduction

Python 3.12.3, Numba 0.63.1, NumPy 2.3.0 and SciPy 1.17.0 were used.
The engine source fingerprint remained unchanged throughout the matched
comparison (`source_before.json` / `source_after.json`). Raw trajectories,
settings, generated compilation durations and readable build profiles are kept
per run. The runner emits full compiler traces when reproducing the audit.

```bash
.venv/bin/python benchmarks/powersystems_julia/generate_wecc_time_domain.py
.venv/bin/python benchmarks/powersystems_julia/compare_compiled_fixtures.py old --output /tmp/compiled_compare/old
.venv/bin/python benchmarks/powersystems_julia/compare_compiled_fixtures.py corrected --output /tmp/compiled_compare/corrected
# Repeat sequentially in fresh processes to inspect matching warm-cache conditions.
.venv/bin/python benchmarks/powersystems_julia/compare_compiled_fixtures.py old --output /tmp/compiled_compare/old_warm
.venv/bin/python benchmarks/powersystems_julia/compare_compiled_fixtures.py corrected --output /tmp/compiled_compare/corrected_warm
.venv/bin/python benchmarks/powersystems_julia/inspect_wecc_codegen.py old --output /tmp/compiled_compare/probe_old.json
.venv/bin/python benchmarks/powersystems_julia/inspect_wecc_codegen.py noop --output /tmp/compiled_compare/probe_noop.json
.venv/bin/python benchmarks/powersystems_julia/inspect_wecc_codegen.py corrected --output /tmp/compiled_compare/probe_corrected.json
```

The current reproduction commands use the selective exporter. Historical
`corrected/` and `corrected_warm/` results refer to the superseded expanded
export, identified by its fixture hash in each summary. Cache contents
are not reset by these commands. No new Julia timing comparison or
equal-accuracy speedup is inferred from these diagnostics.
