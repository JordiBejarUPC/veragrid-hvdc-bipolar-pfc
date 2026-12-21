# ANDES versus VeraGrid: RMS small-signal benchmark

For the exact execution order, start with [README.md](README.md).

This benchmark compares the RMS linearization calculated by VeraGrid with
saved results from ANDES. It covers the Kundur two-area system, IEEE14,
IEEE39, NPCC140 and WECC179.

Each case has one explicit runner in its own system folder. Running that file loads
the saved case, solves the VeraGrid power flow, calculates the complete small-signal
spectrum, writes the VeraGrid results and compares them with the saved ANDES
results for the same case. The `.veragrid` fixtures are stored in `src/tests/data/dynamics_andes/` and
created by the separate `generate_fixtures.py` authoring script.

## Directory layout

For every case, the result directory has the same structure:

```text
<SYSTEM>/
├── run_<SYSTEM>_small_signal.py
├── system construction files
└── results/
    ├── ANDES/       Saved reference calculation
    ├── VeraGrid/    Result produced by the case runner
    ├── comparison/  Numerical differences, report and PNG figures
    └── timing_summary.txt
```

The five runners are:

| Case | Runner |
|---|---|
| Kundur | `small_signal/Kundur/run_Kundur_small_signal.py` |
| IEEE14 | `small_signal/IEEE14/run_IEEE14_small_signal.py` |
| IEEE39 | `small_signal/IEEE39/run_IEEE39_small_signal.py` |
| NPCC140 | `small_signal/NPCC140/run_NPCC140_small_signal.py` |
| WECC179 | `small_signal/WECC179/run_WECC179_small_signal.py` |

Every runner contains one execution function with the same five numbered
stages: build the case, solve power flow, calculate the spectrum, save the
numerical files and compare against ANDES. Device declarations are stored in
the matching `<case>_benchmark_case.py` file.

Open the required runner in PyCharm and use **Run** with the repository root as
the working directory. The runner expects the matching `ANDES/` directory to exist. The reference is
created separately with `generate_andes_small_signal_results.py`. Reference
generation is separate from VeraGrid simulation and comparison.

## Comparison contract

The comparison follows four stages in order:

1. verify that both linearizations start from the same solved power-flow
   operating point;
2. align the common physical differential states and report excluded
   implementation-specific states;
3. compare the state matrices and match every eigenvalue one-to-one in the
   complex plane;
4. compare participation factors for non-repeated modes.

Repeated WECC179 modes remain in the eigenvalue comparison and spectrum. Their
individual participation vectors are excluded because a repeated eigenspace
does not have a unique eigenvector basis.

## Numerical results

Each benchmark run writes the numerical files under the corresponding
`VeraGrid/` and `comparison/` directories and writes the case's
`results/timing_summary.txt`.

| Case | Modes | Mean eigenvalue error | Maximum eigenvalue error | Relative matrix error | Relative participation error |
|---|---:|---:|---:|---:|---:|
| Kundur | 8 | 0.000036% | 0.000070% | `1.692291e-10` | `2.502877e-5` |
| IEEE14 | 56 | 0.000001% | 0.000009% | `1.835490e-9` | `0` |
| IEEE39 | 130 | 0.000012% | 0.000074% | `6.902046e-8` | `7.682958e-6` |
| NPCC140 | 334 | <0.000001% | 0.000008% | `5.657571e-8` | `2.248776e-6` |
| WECC179 | 507 | 0.000040% | 0.000559% | `6.023567e-7` | `3.075126e-5` |

The solved bus voltages are checked only as a prerequisite for the dynamic
comparison. Their detailed differences remain in each case's
`results/comparison/comparison_report.txt`; they are not small-signal results
and are therefore not included in the summary tables here.

## Timing comparison

Two timing boundaries are reported:

- **Small-signal:** the complete warm driver call. The timer starts immediately
  before ANDES `EIG.run()` or VeraGrid
  `SmallSignalStabilityRmsDriver.run()` and stops as soon as that call returns.
- **Full workflow:** engine-specific dynamic-problem preparation plus that warm
  driver call. It starts from an already solved power flow and ends when the
  driver returns.

The small-signal call includes state-matrix construction, eigensolution, left
and right eigenvectors, participation factors, modal post-processing and
result-object construction. Full workflow additionally includes problem
construction, initialization and compilation. Case loading, power flow, the
excluded warm-up calls, CSV/result export, comparison, figure generation and
script overhead are outside both timing comparisons.

Each engine executes one excluded complete workflow warm-up. Every measured
repetition then executes one excluded small-signal warm-up call followed by the
timed driver call on the same initialized problem. Ten timed calls are stored
in each engine's `timing_samples.csv`; `timing_statistics.csv` contains their
mean, sample standard deviation, median, minimum and maximum. All values are
wall-clock times.

Both `Small-signal ANDES/VG` and `Full workflow ANDES/VG` are ANDES seconds
divided by VeraGrid seconds. A value above one means VeraGrid is faster; a
value below one means ANDES is faster.

### Small-signal driver call

| Case | ANDES mean ± std (s) | VeraGrid mean ± std (s) | Small-signal ANDES/VG |
|---|---:|---:|---:|
| Kundur | 0.001110 ± 0.000563 | 0.001459 ± 0.000121 | 0.760 |
| IEEE14 | 0.002030 ± 0.000396 | 0.003105 ± 0.000388 | 0.654 |
| IEEE39 | 0.042171 ± 0.011245 | 0.020957 ± 0.010058 | 2.012 |
| NPCC140 | 0.438197 ± 0.627708 | 0.143895 ± 0.013485 | 3.045 |
| WECC179 | 0.510764 ± 0.134197 | 0.265659 ± 0.013894 | 1.923 |

### Full workflow

| Case | ANDES mean ± std (s) | VeraGrid mean ± std (s) | Full workflow ANDES/VG |
|---|---:|---:|---:|
| Kundur | 0.019241 ± 0.008424 | 0.101392 ± 0.020291 | 0.190 |
| IEEE14 | 0.023278 ± 0.004468 | 0.339926 ± 0.022119 | 0.068 |
| IEEE39 | 0.069145 ± 0.012450 | 0.526015 ± 0.136981 | 0.131 |
| NPCC140 | 0.472515 ± 0.627982 | 2.272972 ± 0.279175 | 0.208 |
| WECC179 | 0.570773 ± 0.146472 | 2.956248 ± 0.138601 | 0.193 |

The preparation part of full workflow is architecture-dependent. ANDES reuses
pregenerated numerical functions and performs `TDS.init()` plus benchmark state
folding after power flow, whereas VeraGrid constructs, initializes and compiles
its RMS problem. ANDES `system.setup()` occurs before power flow and is
excluded. Full workflow therefore compares the elapsed path of each engine,
not equivalent internal preparation operations.

VeraGrid uses the persistent RMS block-string cache enabled by default in
`RmsOptions`. The cache affects RMS-problem preparation, so it contributes to
Full workflow but not to the Small-signal driver time. Its effect is reported
separately in [small_signal_comparison_cache.md](small_signal_comparison_cache.md).

### Diagnostic preparation times

These values explain the preparation component included in Full workflow.
`Preparation ANDES/VG` compares the elapsed preparation times, although the two
engines perform different internal work during this phase.

| Case | ANDES preparation mean ± std (s) | VeraGrid preparation mean ± std (s) | Preparation ANDES/VG |
|---|---:|---:|---:|
| Kundur | 0.018131 ± 0.008102 | 0.099933 ± 0.020298 | 0.181 |
| IEEE14 | 0.021249 ± 0.004206 | 0.336821 ± 0.022047 | 0.063 |
| IEEE39 | 0.026974 ± 0.004772 | 0.505058 ± 0.135833 | 0.053 |
| NPCC140 | 0.034318 ± 0.004046 | 2.129077 ± 0.272118 | 0.016 |
| WECC179 | 0.060009 ± 0.017657 | 2.690589 ± 0.137144 | 0.022 |

## Interpretation of the measured small-signal timings

ANDES is faster in the timed driver call for Kundur and IEEE14. VeraGrid is
faster by factors of 2.012 for IEEE39, 3.045 for NPCC140 and 1.923 for
WECC179. The NPCC140 ANDES standard deviation exceeds its mean, so that ratio
has substantially greater timing variability than the other large-system
results.

Full workflow favors ANDES in all five cases. This result includes each
engine's different problem-preparation path; it excludes every CSV write and
all other result export.

## Result figures

Every `comparison/` directory contains the complete s-domain spectrum plus
state-matrix, participation-factor and timing diagnostics. Figures are saved
before any optional interactive display so that a normal run always leaves a
reviewable result.

### Kundur

![Kundur ANDES and VeraGrid eigenvalues](small_signal/Kundur/results/comparison/sdomain_eigenvalues.png)

### IEEE14

![IEEE14 ANDES and VeraGrid eigenvalues](small_signal/IEEE14/results/comparison/sdomain_eigenvalues.png)

### IEEE39

![IEEE39 ANDES and VeraGrid eigenvalues](small_signal/IEEE39/results/comparison/sdomain_eigenvalues.png)

### NPCC140

![NPCC140 ANDES and VeraGrid eigenvalues](small_signal/NPCC140/results/comparison/sdomain_eigenvalues.png)

### WECC179

![WECC179 ANDES and VeraGrid eigenvalues](small_signal/WECC179/results/comparison/sdomain_eigenvalues.png)
