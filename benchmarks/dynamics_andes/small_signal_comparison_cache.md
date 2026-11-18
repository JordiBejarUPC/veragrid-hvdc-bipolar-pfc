# VeraGrid small-signal results: pre-cache versus with cache

This report compares the small-signal timing dataset without the RMS
block-string cache (**Pre-cache**) with the dataset that uses the persistent
cache (**With cache**).

The complete benchmark methodology and numerical validation are in
[small_signal.md](small_signal.md). All durations below are wall-clock means
over ten repetitions. The detailed values include the sample standard
deviation as `mean ± std`.

## Short interpretation

The cache reduces VeraGrid RMS preparation time in all five cases. Numerical
agreement remains unchanged at the reported precision.

- `VG Pre/With` = VeraGrid Pre-cache seconds / VeraGrid With cache seconds.
- A ratio above one means the denominator is faster.

| Case | VG preparation Pre/With |
|---|---:|
| Kundur | 1.600 |
| IEEE14 | 1.741 |
| IEEE39 | 1.735 |
| NPCC140 | 5.202 | 
| WECC179 | 4.294 | 

The summary's two `ANDES/VG` columns use the VeraGrid With cache dataset. Both
are calculated as ANDES seconds divided by VeraGrid seconds.
`Small-signal ANDES/VG` compares only the warm driver call. `Full workflow
ANDES/VG` compares problem preparation plus that driver call.

Full workflow starts from an already solved power flow and ends when the driver
returns. CSV construction and writing, result export, comparison and figure
generation are outside both ratios. Full workflow is an elapsed-workflow
comparison, not a comparison of equivalent internal preparation operations.
ANDES `system.setup()` is also excluded because it executes before power flow.

## What the two datasets mean

- **Pre-cache:** the ten-repetition timing results documented before the block
  cache was used by these benchmarks.
- **With cache:** the ten-repetition results using the persistent block-string
  cache enabled by default in `RmsOptions`.
- **ANDES:** the ten-repetition ANDES results associated with the **With cache**
  VeraGrid dataset.

The cache stores generated symbolic block source strings in
`~/.VeraGrid/block_cache.sqlite`. Every repetition still loads the case,
constructs a new RMS problem, initializes it and performs numerical
compilation. The cache avoids regenerating source strings that are already
known; it does not store the final RMS problem, state matrix or eigenvalues.

## Important limitation

The Pre-cache and With cache values are separate datasets rather than paired
cache-off/cache-on samples. The ANDES column corresponds to the With cache
dataset. Ratios involving VeraGrid Pre-cache are therefore descriptive
cross-dataset comparisons, not isolated cache-only speed guarantees.

## Detailed RMS problem-preparation results

This is the VeraGrid phase directly affected by the cache. ANDES preparation is
shown for completeness, but the internal work is not equivalent between
engines. The two `Preparation ANDES/VG` columns compare elapsed times against
each VeraGrid dataset; they do not imply equivalent internal operations.

| Case | ANDES preparation (s) | VG Pre-cache (s) | VG With cache (s) | Preparation ANDES/VG Pre-cache | Preparation ANDES/VG With cache | VG Pre/With |
|---|---:|---:|---:|---:|---:|---:|
| Kundur | 0.018131 ± 0.008102 | 0.159918 ± 0.005635 | 0.099933 ± 0.020298 | 0.113 | 0.181 | 1.600 |
| IEEE14 | 0.021249 ± 0.004206 | 0.586287 ± 0.118347 | 0.336821 ± 0.022047 | 0.036 | 0.063 | 1.741 |
| IEEE39 | 0.026974 ± 0.004772 | 0.876261 ± 0.096775 | 0.505058 ± 0.135833 | 0.031 | 0.053 | 1.735 |
| NPCC140 | 0.034318 ± 0.004046 | 11.076392 ± 4.742415 | 2.129077 ± 0.272118 | 0.003 | 0.016 | 5.202 |
| WECC179 | 0.060009 ± 0.017657 | 11.553987 ± 6.075203 | 2.690589 ± 0.137144 | 0.005 | 0.022 | 4.294 |

## Detailed full-workflow results

Full workflow is RMS problem preparation plus the warm small-signal driver
call. It excludes case loading, power flow, calculation warm-up, CSV/result
export, comparison and figure generation. Timing ends when the driver returns.

| Case | ANDES (s) | VG Pre-cache (s) | VG With cache (s) | Full workflow ANDES/VG Pre-cache | Full workflow ANDES/VG With cache | VG Pre/With |
|---|---:|---:|---:|---:|---:|---:|
| Kundur | 0.019241 ± 0.008424 | 0.161635 ± 0.005548 | 0.101392 ± 0.020291 | 0.119 | 0.190 | 1.594 |
| IEEE14 | 0.023278 ± 0.004468 | 0.593131 ± 0.129084 | 0.339926 ± 0.022119 | 0.039 | 0.068 | 1.745 |
| IEEE39 | 0.069145 ± 0.012450 | 0.892825 ± 0.097345 | 0.526015 ± 0.136981 | 0.077 | 0.131 | 1.697 |
| NPCC140 | 0.472515 ± 0.627982 | 11.329419 ± 4.821830 | 2.272972 ± 0.279175 | 0.042 | 0.208 | 4.984 |
| WECC179 | 0.570773 ± 0.146472 | 11.982219 ± 6.233291 | 2.956248 ± 0.138601 | 0.048 | 0.193 | 4.053 |

## Small-signal calculation: not the cache target

This stage is measured after problem preparation and one excluded calculation
warm-up. It includes state-matrix construction, eigensolution, left and right
eigenvectors, participation factors, modal post-processing and result assembly.

| Case | ANDES (s) | VG Pre-cache (s) | VG With cache (s) | Small-signal ANDES/VG Pre-cache | Small-signal ANDES/VG With cache | VG Pre/With |
|---|---:|---:|---:|---:|---:|---:|
| Kundur | 0.001110 ± 0.000563 | 0.001717 ± 0.000494 | 0.001459 ± 0.000121 | 0.646 | 0.760 | 1.177 |
| IEEE14 | 0.002030 ± 0.000396 | 0.006844 ± 0.010778 | 0.003105 ± 0.000388 | 0.297 | 0.654 | 2.204 |
| IEEE39 | 0.042171 ± 0.011245 | 0.016564 ± 0.000904 | 0.020957 ± 0.010058 | 2.546 | 2.012 | 0.790 |
| NPCC140 | 0.438197 ± 0.627708 | 0.253027 ± 0.086723 | 0.143895 ± 0.013485 | 1.732 | 3.045 | 1.758 |
| WECC179 | 0.510764 ± 0.134197 | 0.428232 ± 0.160363 | 0.265659 ± 0.013894 | 1.193 | 1.923 | 1.612 |

These values move in both directions. They should not be used to claim a cache
speedup or regression because this calculation does not consume the block
cache. Their variation reflects ordinary timing variability and other runtime
conditions between the two datasets.

## Numerical agreement

The Pre-cache and With cache modal summaries agree at the reported precision
for all five systems. The cache changes how reusable symbolic source is
obtained; it does not change the benchmark's equations or comparison contract.
No loss of eigenvalue, state-matrix or participation-factor agreement is
reported in the With cache dataset.

## Conclusion

The cache reduces VeraGrid RMS problem-preparation time in all five cases, and
the reduction propagates to Full workflow. The largest measured preparation
ratios are `5.202` for NPCC140 and `4.294` for WECC179. The Small-signal driver
call is a separate performance result and is not used to assess the cache.
