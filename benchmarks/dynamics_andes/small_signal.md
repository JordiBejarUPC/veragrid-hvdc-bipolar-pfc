# ANDES versus VeraGrid: RMS small-signal benchmark

For the exact execution order, start with [README.md](README.md).

This benchmark compares the RMS linearization calculated by VeraGrid with
saved results from ANDES. It covers the Kundur two-area system, IEEE14,
IEEE39, NPCC140 and WECC179.

Each case has one explicit runner in its own system folder. Running that file builds
the case, solves the VeraGrid power flow, calculates the complete small-signal
spectrum, writes the VeraGrid results and compares them with the saved ANDES
results for the same case. The cases are constructed by the runners, so only
numerical results and figures are stored; no `.veragrid` fixture is used.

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
| Kundur | 8 | 0.000036% | 0.000070% | `1.692e-10` | `2.503e-5` |
| IEEE14 | 56 | 0.000001% | 0.000009% | `1.835e-9` | `0` |
| IEEE39 | 130 | 0.000012% | 0.000074% | `6.902e-8` | `7.683e-6` |
| NPCC140 | 334 | <0.000001% | 0.000008% | `5.658e-8` | `2.249e-6` |
| WECC179 | 507 | 0.000040% | 0.000559% | `6.024e-7` | `3.075e-5` |

The solved bus voltages are checked only as a prerequisite for the dynamic
comparison. Their detailed differences remain in each case's
`results/comparison/comparison_report.txt`; they are not small-signal results
and are therefore not included in the summary tables here.

## Timing interpretation

`ANDES/VG` is ANDES seconds divided by VeraGrid seconds. A value above one is
the factor by which VeraGrid was faster; a value below one means ANDES was
faster.

The timing boundary starts when the steady-state operating point is already
available and the dynamic problem is prepared. Two totals are reported:

- **Dynamic simulation total** = dynamic problem preparation + small-signal
  calculation.
- **Dynamic simulation + export total** = dynamic simulation total + writing
  the numerical result files.

Case/model construction and power flow are prerequisites and are outside both
totals. Script overhead, warm-up calls, ANDES–VeraGrid comparison and PNG
generation are also excluded. Consequently, the principal total measures the
dynamic-analysis work rather than a mixed network-loading, power-flow and
small-signal workflow. All values are wall-clock times, not CPU times.

Each engine executes ten complete repetitions. The reported duration is the
arithmetic mean and its uncertainty is the sample standard deviation. Raw
observations are stored in each engine's `timing_samples.csv`; sample count,
mean, sample standard deviation, median, minimum and maximum are stored in
`timing_statistics.csv`. The values characterize the measured environment and
are not general performance guarantees. The installed ANDES version is saved
with the generated results.

The numerical timing tables in this Markdown report are curated report
artifacts and are not edited by the runners. After regenerating the benchmark,
refresh them from the new comparison CSV files; only those generated artifacts
contain the current ten-repetition statistics.

### Dynamic simulation totals

| Case | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Kundur | 0.031373 | 0.232070 | 0.135 |
| IEEE14 | 0.047187 | 0.603657 | 0.078 |
| IEEE39 | 0.274482 | 1.158449 | 0.237 |
| NPCC140 | 1.046797 | 4.569931 | 0.229 |
| WECC179 | 1.115819 | 5.765639 | 0.194 |

### Dynamic simulation + export totals

| Case | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Kundur | 0.072891 | 0.241151 | 0.302 |
| IEEE14 | 0.081656 | 0.616288 | 0.132 |
| IEEE39 | 0.360664 | 1.190990 | 0.303 |
| NPCC140 | 1.553588 | 4.815270 | 0.323 |
| WECC179 | 1.966348 | 6.441060 | 0.305 |

The exact phase boundaries are:

1. **Case/model preparation (excluded prerequisite):** ANDES loads the case and
   creates model objects; VeraGrid builds the `MultiCircuit` and attaches the
   RMS models.
2. **Warm power flow (excluded prerequisite):** both engines execute one
   excluded solve and use the second solve to produce the operating point.
3. **Dynamic problem preparation:** ANDES `system.setup()`, `TDS.init()` and
   benchmark state folding; VeraGrid `RmsProblemDae` construction, explicit
   dynamic initialization and numerical RHS/Jacobian compilation.
4. **Small-signal calculation:** the second complete call after warm-up,
   including state matrix, eigensolution, participation factors and result
   assembly.
5. **Result export:** writing the numerical files read by the comparator; this
   is included only in the secondary total.
6. **Workflow overhead (excluded diagnostic):** script time between explicit
   phase timers.

Rows marked **subcomponent** are already included in dynamic problem
preparation and must not be added again. Rows marked **excluded diagnostic**
are warm profiling repeats and are outside both totals. A dash means that the
phase belongs to only one engine. Power-flow time is omitted from the tables
below because it is outside the dynamic benchmark. The raw timing artifact
records the second, warm solve separately.

Both engines execute one complete small-signal call as an excluded warm-up and
then measure a second complete call on the same initialized problem. The
**small-signal calculation** row therefore compares warm ANDES `EIG.run()` with
warm VeraGrid `SmallSignalStabilityRmsDriver.run()` under the same cache
condition. The warm-up duration is recorded separately and belongs to neither
total.

The measured call includes state-matrix construction, the complete
eigensolution, left and right eigenvectors, participation factors, modal
post-processing and result-object construction. It excludes RMS-problem
preparation, file export, the ANDES–VeraGrid comparison and figure generation.
It is therefore a full calculation-stage measurement, not an isolated matrix-A
or eigensolver microbenchmark.

### Kundur timing phases

| Phase | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Case/model preparation (excluded) | 0.567589 | 0.093655 | 6.060440 |
| Dynamic problem preparation | 0.030354 | 0.229739 | 0.132124 |
| ↳ ANDES system setup | 0.021894 | -- | -- |
| ↳ ANDES TDS initialization | 0.008440 | -- | -- |
| ↳ ANDES benchmark state folding | 0.000020 | -- | -- |
| ↳ VeraGrid RMS problem preparation | -- | 0.229739 | -- |
| Small-signal calculation | 0.001019 | 0.002331 | 0.437071 |
| Result export | 0.041518 | 0.009081 | 4.571845 |
| Workflow overhead (excluded) | 0.000773 | 0.000891 | 0.868096 |
| **Dynamic simulation total** | **0.031373** | **0.232070** | **0.135188** |
| **Dynamic simulation + export total** | **0.072891** | **0.241151** | **0.302263** |
| Excluded first calculation (warm-up) | 0.001133 | 0.039725 | 0.028531 |

### IEEE14 timing phases

| Phase | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Case/model preparation (excluded) | 0.476354 | 0.192955 | 2.468735 |
| Dynamic problem preparation | 0.043668 | 0.599898 | 0.072792 |
| ↳ ANDES system setup | 0.021423 | -- | -- |
| ↳ ANDES TDS initialization | 0.022159 | -- | -- |
| ↳ ANDES benchmark state folding | 0.000086 | -- | -- |
| ↳ VeraGrid RMS problem preparation | -- | 0.599898 | -- |
| Small-signal calculation | 0.003519 | 0.003759 | 0.936132 |
| Result export | 0.034469 | 0.012631 | 2.728945 |
| Workflow overhead (excluded) | 0.001917 | 0.000465 | 4.119682 |
| **Dynamic simulation total** | **0.047187** | **0.603657** | **0.078169** |
| **Dynamic simulation + export total** | **0.081656** | **0.616288** | **0.132496** |
| Excluded first calculation (warm-up) | 0.003334 | 0.033108 | 0.100701 |

### IEEE39 timing phases

| Phase | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Case/model preparation (excluded) | 0.364198 | 0.141509 | 2.573674 |
| Dynamic problem preparation | 0.062284 | 1.135523 | 0.054851 |
| ↳ ANDES system setup | 0.024145 | -- | -- |
| ↳ ANDES TDS initialization | 0.037246 | -- | -- |
| ↳ ANDES benchmark state folding | 0.000893 | -- | -- |
| ↳ VeraGrid RMS problem preparation | -- | 1.135523 | -- |
| Small-signal calculation | 0.212198 | 0.022926 | 9.255914 |
| Result export | 0.086182 | 0.032541 | 2.648386 |
| Workflow overhead (excluded) | 0.001017 | 0.000830 | 1.225072 |
| **Dynamic simulation total** | **0.274482** | **1.158449** | **0.236939** |
| **Dynamic simulation + export total** | **0.360664** | **1.190990** | **0.302827** |
| Excluded first calculation (warm-up) | 0.263796 | 0.051249 | 5.147336 |

### NPCC140 timing phases

| Phase | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Case/model preparation (excluded) | 0.411062 | 0.612694 | 0.670909 |
| Dynamic problem preparation | 0.075248 | 4.417878 | 0.017033 |
| ↳ ANDES system setup | 0.033949 | -- | -- |
| ↳ ANDES TDS initialization | 0.041240 | -- | -- |
| ↳ ANDES benchmark state folding | 0.000058 | -- | -- |
| ↳ VeraGrid RMS problem preparation | -- | 4.417878 | -- |
| Small-signal calculation | 0.971549 | 0.152053 | 6.389539 |
| Result export | 0.506791 | 0.245339 | 2.065679 |
| Workflow overhead (excluded) | 0.001810 | 0.000802 | 2.258608 |
| **Dynamic simulation total** | **1.046797** | **4.569931** | **0.229062** |
| **Dynamic simulation + export total** | **1.553588** | **4.815270** | **0.322638** |
| Excluded first calculation (warm-up) | 0.832049 | 0.172395 | 4.826418 |

### WECC179 timing phases

| Phase | ANDES (s) | VeraGrid (s) | ANDES/VG |
|---|---:|---:|---:|
| Case/model preparation (excluded) | 0.494980 | 0.838431 | 0.590364 |
| Dynamic problem preparation | 0.130095 | 5.472895 | 0.023771 |
| ↳ ANDES system setup | 0.062111 | -- | -- |
| ↳ ANDES TDS initialization | 0.066056 | -- | -- |
| ↳ ANDES benchmark state folding | 0.001928 | -- | -- |
| ↳ VeraGrid RMS problem preparation | -- | 5.472895 | -- |
| Small-signal calculation | 0.985724 | 0.292744 | 3.367189 |
| Result export | 0.850529 | 0.675421 | 1.259257 |
| Workflow overhead (excluded) | 0.002918 | 0.000708 | 4.119283 |
| **Dynamic simulation total** | **1.115819** | **5.765639** | **0.193529** |
| **Dynamic simulation + export total** | **1.966348** | **6.441060** | **0.305283** |
| Excluded first calculation (warm-up) | 0.821035 | 0.314939 | 2.606969 |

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
