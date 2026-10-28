# ANDES versus VeraGrid: RMS time-domain benchmark

For the exact execution order, start with [README.md](README.md).

This benchmark compares fixed-step RMS trajectories calculated by VeraGrid
with saved ANDES trajectories for Kundur, IEEE14, IEEE39, NPCC140 and WECC179.
The cases are constructed by the runners, so the benchmark stores numerical
results and figures rather than duplicated `.veragrid` snapshots.

Each case has one runner in its own system folder under `RMS/`. The runner
executes two separate scenarios and compares each one immediately
after the VeraGrid simulation:

- **base:** 1 ms step, 1 s horizon and a `1e-4` pu initial rotor-speed
  perturbation;
- **event:** 1 ms step, 2 s horizon and an additive `1e-4` pu rotor-speed state
  step at `t = 0.2 s`.

Both use fixed-step Backward Euler and a nonlinear tolerance of `1e-6`.

## Directory layout

Each runner writes only inside its own case directory:

```text
<SYSTEM>/
├── run_<SYSTEM>_rms.py
└── results/
    ├── ANDES/
    │   ├── base/
    │   └── event/
    ├── VeraGrid/
    │   ├── base/
    │   └── event/
    ├── comparison/
        ├── base/
        └── event/
    └── timing_summary.txt
```

The five runners are:

| Case | Runner |
|---|---|
| Kundur | `RMS/Kundur/run_Kundur_rms.py` |
| IEEE14 | `RMS/IEEE14/run_IEEE14_rms.py` |
| IEEE39 | `RMS/IEEE39/run_IEEE39_rms.py` |
| NPCC140 | `RMS/NPCC140/run_NPCC140_rms.py` |
| WECC179 | `RMS/WECC179/run_WECC179_rms.py` |

Open the required runner in PyCharm and use **Run** with the repository root as
the working directory. The saved ANDES trajectories must already exist. Generate them with
`RMS/generate_andes_rms_results.py`. Reference generation is separate from
VeraGrid simulation and comparison.

## Comparison contract

For each scenario, the runner:

1. constructs the network and dynamic models;
2. performs the authoritative power flow used to initialize RMS;
3. initializes and integrates the VeraGrid RMS problem;
4. verifies convergence and the complete requested time grid;
5. aligns every common physical state with its ANDES counterpart;
6. removes only the common rotor-angle reference offset;
7. reports total, per-segment and per-state errors; and
8. saves representative trajectories and timing figures.

ANDES-only `BusFreq`, zero-time-constant and limiter auxiliary states are
reported as unmatched instead of being paired with unrelated VeraGrid states.

## Trajectory agreement results

The values below are **absolute errors**, not relative errors or percentages.
For every scenario, the difference is calculated as
`VeraGrid state value - ANDES state value` after aligning the common physical
states and removing the single common rotor-angle reference offset.

- **Maximum absolute error:** largest `abs(VeraGrid - ANDES)` value across all
  matched states and all stored time samples.
- **Absolute RMSE:** `sqrt(mean((VeraGrid - ANDES)^2))`, calculated jointly
  across all matched states and all stored time samples.

The values retain the native units of the compared state variables (mainly per
unit, with rotor angles in radians). Because the global metrics combine several
state types, they do not have one common physical unit. Per-state absolute and
normalized errors are available in each scenario's
`results/comparison/<SCENARIO>/per_state_error_metrics.csv` file. The table
below does not use the normalized RMSE column.

| Case | Base maximum absolute error | Base absolute RMSE | Event maximum absolute error | Event absolute RMSE |
|---|---:|---:|---:|---:|
| Kundur | `4.614090e-7` | `1.634131e-7` | `4.614090e-7` | `1.622532e-7` |
| IEEE14 | `1.169621e-4` | `1.189528e-5` | `1.169621e-4` | `8.522151e-6` |
| IEEE39 | `5.694527e-6` | `7.339261e-7` | `5.694640e-6` | `7.339084e-7` |
| NPCC140 | `4.780440e-7` | `6.554596e-8` | `4.780440e-7` | `6.554454e-8` |
| WECC179 | `1.535531e-3` | `4.515396e-5` | `1.535531e-3` | `3.827806e-5` |

The largest IEEE14 differences are localized in zero-time-constant ESST3A
`LAW2` states. The largest WECC179 differences occur in ESST3A and the IEEEG1
limiter chain; VeraGrid represents the normal interior-limiter branch, while
ANDES includes additional valve-rate and anti-windup behavior.


## Timing results

The tables contain single wall-clock observations, not averages. Each benchmark
run writes the raw observations to each engine's `timings.csv`, the phase
comparison to `results/comparison/<SCENARIO>/timing_comparison.csv` and a
human-readable consolidation of both scenarios to
`results/timing_summary.txt`.

The reported timing sample uses ANDES 2.0.0.

For a publishable performance comparison, run one system at a time in a
separate process for each engine, repeat each measurement several times on the same
machine and report a robust statistic such as the median. Running all ANDES
systems in one generator process can retain process-level caches between cases,
whereas the five VeraGrid runners are normally started as separate processes.
The timing values should therefore be treated as diagnostic evidence, not as
definitive speed rankings.

`ANDES/VG` is calculated as `ANDES seconds / VeraGrid seconds`. A value above
one is the factor by which VeraGrid was faster; a value below one means ANDES
was faster.

The timing boundary starts when the steady-state operating point is already
available and the RMS problem is prepared. Two totals are reported:

- **Dynamic simulation total** = dynamic problem preparation + RMS integration.
- **Dynamic simulation + export total** = dynamic simulation total + writing
  the numerical trajectory files.

Case/model construction and power flow are prerequisites and are outside both
totals. Script overhead, ANDES–VeraGrid comparison and PNG generation are also
excluded. The power-flow diagnostic always uses the second solve in both
engines; the first solve is excluded. All values are wall-clock times, not CPU
times.

### Dynamic simulation totals

| Case | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Kundur | 4.491269 | 2.050519 | 2.190 | 12.355847 | 6.836576 | 1.807 |
| IEEE14 | 20.440764 | 5.377134 | 3.801 | 33.331045 | 11.940376 | 2.791 |
| IEEE39 | 14.313494 | 13.458754 | 1.064 | 14.984358 | 34.721529 | 0.432 |
| NPCC140 | 7.467472 | 62.977226 | 0.119 | 12.896535 | 126.192631 | 0.102 |
| WECC179 | 23.158062 | 33.962196 | 0.682 | 34.579167 | 165.091167 | 0.209 |

### Dynamic simulation + export totals

| Case | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Kundur | 4.814987 | 2.270157 | 2.121 | 12.888546 | 7.504271 | 1.717 |
| IEEE14 | 21.312153 | 5.911847 | 3.605 | 35.227642 | 13.280106 | 2.653 |
| IEEE39 | 17.216873 | 14.852241 | 1.159 | 17.275924 | 39.773325 | 0.434 |
| NPCC140 | 10.334903 | 67.171192 | 0.154 | 20.240119 | 144.131457 | 0.140 |
| WECC179 | 30.205162 | 42.583559 | 0.709 | 42.240879 | 185.101787 | 0.228 |

The base scenario simulates 1 s using 1,000 fixed steps. The event scenario
simulates 2 s using 2,000 fixed steps and splits the integration at `t = 0.2 s`
to apply the state discontinuity. Event and base totals therefore do not
represent the same amount of work and should not be compared as if the event
were only an additional callback.

### Phase-level timing comparison

The phase boundaries are the same for both engines:

1. **Case/model preparation (excluded prerequisite):** ANDES loads the case and
   creates model objects; VeraGrid builds the `MultiCircuit` and attaches the
   RMS models.
2. **Warm power flow (excluded prerequisite):** the second converged solve in
   each engine supplies the operating point used by the RMS equations.
3. **Dynamic problem preparation:** ANDES `system.setup()` plus `TDS.init()`;
   VeraGrid `RmsProblemDae` construction, dynamic initialization,
   symbolic-to-numeric compilation, and solver/time-grid allocation.
4. **RMS integration:** all fixed Backward Euler steps over the requested
   horizon, including the event split when applicable.
5. **Result export:** writing the trajectory files read by the comparator; this
   is included only in the secondary total.
6. **Workflow overhead (excluded diagnostic):** script time between explicit
   phase timers.

Rows marked **subcomponent** are already inside dynamic preparation or RMS
integration. They explain where time is spent but must not be added again.
ANDES does not expose timers equivalent to VeraGrid's RHS, Jacobian and linear
solver breakdown, so those cells are dashes.

#### Kundur

| Phase | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Case/model preparation (excluded) | 1.191991 | 0.079201 | 15.050217 | 0.300868 | 0.013837 | 21.743088 |
| Warm power flow (excluded) | 0.012314 | 0.005236 | 2.351725 | 0.016092 | 0.008136 | 1.977730 |
| Dynamic problem preparation | 0.103305 | 0.165919 | 0.622627 | 0.107590 | 0.189929 | 0.566475 |
| ↳ ANDES system setup (subcomponent) | 0.082397 | -- | -- | 0.086100 | -- | -- |
| ↳ ANDES TDS initialization (subcomponent) | 0.020908 | -- | -- | 0.021490 | -- | -- |
| ↳ VeraGrid RMS problem build and initialization (subcomponent) | -- | 0.165875 | -- | -- | 0.189777 | -- |
| ↳ VeraGrid solver and time-grid allocation (subcomponent) | -- | 0.000044 | -- | -- | 0.000153 | -- |
| RMS integration | 4.387964 | 1.884600 | 2.328326 | 12.248257 | 6.646647 | 1.842772 |
| ↳ VeraGrid RHS evaluation (subcomponent) | -- | 0.604399 | -- | -- | 2.126993 | -- |
| ↳ VeraGrid Jacobian assembly (subcomponent) | -- | 1.030538 | -- | -- | 3.653773 | -- |
| ↳ VeraGrid linear solver (subcomponent) | -- | 0.167078 | -- | -- | 0.523851 | -- |
| Result export | 0.323718 | 0.219638 | 1.473872 | 0.532699 | 0.667695 | 0.797817 |
| Workflow overhead (excluded) | 0.037597 | 0.000730 | 51.531523 | 0.042245 | 0.001002 | 42.147560 |
| **Dynamic simulation total** | **4.491269** | **2.050519** | **2.190308** | **12.355847** | **6.836576** | **1.807315** |
| **Dynamic simulation + export total** | **4.814987** | **2.270157** | **2.120993** | **12.888546** | **7.504271** | **1.717495** |

#### IEEE14

| Phase | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Case/model preparation (excluded) | 1.182010 | 0.219673 | 5.380772 | 0.922569 | 0.092641 | 9.958545 |
| Warm power flow (excluded) | 0.014300 | 0.013896 | 1.029146 | 0.015532 | 0.020610 | 0.753643 |
| Dynamic problem preparation | 0.139470 | 0.981751 | 0.142062 | 0.116803 | 1.421360 | 0.082177 |
| ↳ ANDES system setup (subcomponent) | 0.065983 | -- | -- | 0.066438 | -- | -- |
| ↳ ANDES TDS initialization (subcomponent) | 0.073486 | -- | -- | 0.050366 | -- | -- |
| ↳ VeraGrid RMS problem build and initialization (subcomponent) | -- | 0.981684 | -- | -- | 1.421223 | -- |
| ↳ VeraGrid solver and time-grid allocation (subcomponent) | -- | 0.000067 | -- | -- | 0.000136 | -- |
| RMS integration | 20.301294 | 4.395383 | 4.618777 | 33.214242 | 10.519016 | 3.157543 |
| ↳ VeraGrid RHS evaluation (subcomponent) | -- | 1.592398 | -- | -- | 3.895771 | -- |
| ↳ VeraGrid Jacobian assembly (subcomponent) | -- | 2.093455 | -- | -- | 5.065997 | -- |
| ↳ VeraGrid linear solver (subcomponent) | -- | 0.493138 | -- | -- | 1.006682 | -- |
| Result export | 0.871389 | 0.534713 | 1.629639 | 1.896597 | 1.339730 | 1.415656 |
| Workflow overhead (excluded) | 0.020576 | 0.001276 | 16.131870 | 0.050085 | 0.001796 | 27.883811 |
| **Dynamic simulation total** | **20.440764** | **5.377134** | **3.801424** | **33.331045** | **11.940376** | **2.791457** |
| **Dynamic simulation + export total** | **21.312153** | **5.911847** | **3.604991** | **35.227642** | **13.280106** | **2.652663** |

#### IEEE39

| Phase | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Case/model preparation (excluded) | 0.847563 | 0.136498 | 6.209336 | 0.350223 | 0.184454 | 1.898703 |
| Warm power flow (excluded) | 0.020000 | 0.011177 | 1.789327 | 0.010097 | 0.023075 | 0.437561 |
| Dynamic problem preparation | 0.136729 | 1.399409 | 0.097705 | 0.058163 | 3.013873 | 0.019298 |
| ↳ ANDES system setup (subcomponent) | 0.078854 | -- | -- | 0.028484 | -- | -- |
| ↳ ANDES TDS initialization (subcomponent) | 0.057875 | -- | -- | 0.029679 | -- | -- |
| ↳ VeraGrid RMS problem build and initialization (subcomponent) | -- | 1.399354 | -- | -- | 3.013729 | -- |
| ↳ VeraGrid solver and time-grid allocation (subcomponent) | -- | 0.000054 | -- | -- | 0.000144 | -- |
| RMS integration | 14.176765 | 12.059345 | 1.175583 | 14.926195 | 31.707656 | 0.470744 |
| ↳ VeraGrid RHS evaluation (subcomponent) | -- | 4.428397 | -- | -- | 12.249220 | -- |
| ↳ VeraGrid Jacobian assembly (subcomponent) | -- | 6.107447 | -- | -- | 15.855960 | -- |
| ↳ VeraGrid linear solver (subcomponent) | -- | 1.146920 | -- | -- | 2.481728 | -- |
| Result export | 2.903379 | 1.393487 | 2.083534 | 2.291566 | 5.051796 | 0.453614 |
| Workflow overhead (excluded) | 0.009144 | 0.001167 | 7.838162 | 0.027938 | 0.002434 | 11.476175 |
| **Dynamic simulation total** | **14.313494** | **13.458754** | **1.063508** | **14.984358** | **34.721529** | **0.431558** |
| **Dynamic simulation + export total** | **17.216873** | **14.852241** | **1.159210** | **17.275924** | **39.773325** | **0.434360** |

#### NPCC140

| Phase | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Case/model preparation (excluded) | 0.360479 | 0.529896 | 0.680282 | 0.484733 | 1.138671 | 0.425700 |
| Warm power flow (excluded) | 0.021351 | 0.050014 | 0.426904 | 0.022216 | 0.044088 | 0.503896 |
| Dynamic problem preparation | 0.086723 | 11.891390 | 0.007293 | 0.088774 | 12.518396 | 0.007092 |
| ↳ ANDES system setup (subcomponent) | 0.046472 | -- | -- | 0.049898 | -- | -- |
| ↳ ANDES TDS initialization (subcomponent) | 0.040250 | -- | -- | 0.038876 | -- | -- |
| ↳ VeraGrid RMS problem build and initialization (subcomponent) | -- | 11.891287 | -- | -- | 12.518293 | -- |
| ↳ VeraGrid solver and time-grid allocation (subcomponent) | -- | 0.000103 | -- | -- | 0.000103 | -- |
| RMS integration | 7.380749 | 51.085836 | 0.144477 | 12.807761 | 113.674235 | 0.112671 |
| ↳ VeraGrid RHS evaluation (subcomponent) | -- | 18.004383 | -- | -- | 42.802566 | -- |
| ↳ VeraGrid Jacobian assembly (subcomponent) | -- | 27.217042 | -- | -- | 60.819051 | -- |
| ↳ VeraGrid linear solver (subcomponent) | -- | 5.124582 | -- | -- | 8.493346 | -- |
| Result export | 2.867431 | 4.193966 | 0.683704 | 7.343584 | 17.938826 | 0.409368 |
| Workflow overhead (excluded) | 0.020290 | 0.064647 | 0.313852 | 0.053442 | 0.106809 | 0.500352 |
| **Dynamic simulation total** | **7.467472** | **62.977226** | **0.118574** | **12.896535** | **126.192631** | **0.102197** |
| **Dynamic simulation + export total** | **10.334903** | **67.171192** | **0.153859** | **20.240119** | **144.131457** | **0.140428** |

#### WECC179

| Phase | Base ANDES (s) | Base VG (s) | Base ANDES/VG | Event ANDES (s) | Event VG (s) | Event ANDES/VG |
|---|---:|---:|---:|---:|---:|---:|
| Case/model preparation (excluded) | 0.567632 | 0.393561 | 1.442296 | 0.461937 | 1.148352 | 0.402261 |
| Warm power flow (excluded) | 0.005636 | 0.013540 | 0.416250 | 0.004719 | 0.054272 | 0.086944 |
| Dynamic problem preparation | 0.122990 | 4.615855 | 0.026645 | 0.139247 | 17.579319 | 0.007921 |
| ↳ ANDES system setup (subcomponent) | 0.067904 | -- | -- | 0.057045 | -- | -- |
| ↳ ANDES TDS initialization (subcomponent) | 0.055086 | -- | -- | 0.082202 | -- | -- |
| ↳ VeraGrid RMS problem build and initialization (subcomponent) | -- | 4.615800 | -- | -- | 17.579173 | -- |
| ↳ VeraGrid solver and time-grid allocation (subcomponent) | -- | 0.000055 | -- | -- | 0.000146 | -- |
| RMS integration | 23.035072 | 29.346341 | 0.784938 | 34.439920 | 147.511848 | 0.233472 |
| ↳ VeraGrid RHS evaluation (subcomponent) | -- | 10.875849 | -- | -- | 56.436134 | -- |
| ↳ VeraGrid Jacobian assembly (subcomponent) | -- | 15.267247 | -- | -- | 78.616826 | -- |
| ↳ VeraGrid linear solver (subcomponent) | -- | 2.693920 | -- | -- | 10.272553 | -- |
| Result export | 7.047100 | 8.621363 | 0.817400 | 7.661712 | 20.010620 | 0.382882 |
| Workflow overhead (excluded) | 0.020748 | 0.038457 | 0.539524 | 0.026405 | 0.151292 | 0.174529 |
| **Dynamic simulation total** | **23.158062** | **33.962196** | **0.681878** | **34.579167** | **165.091167** | **0.209455** |
| **Dynamic simulation + export total** | **30.205162** | **42.583559** | **0.709315** | **42.240879** | **185.101787** | **0.228204** |


## Result figures

Each scenario's `comparison/` directory contains the trajectory error envelope,
segment comparison, timing comparison and a representative-state trajectory
figure. The selected states are those that make the largest or most informative
physical differences visible.

### Kundur

![Kundur representative RMS states](RMS/Kundur/results/comparison/base/representative_state_trajectories.png)

![Kundur representative RMS event states](RMS/Kundur/results/comparison/event/representative_state_trajectories.png)

### IEEE14

![IEEE14 representative RMS states](RMS/IEEE14/results/comparison/base/representative_state_trajectories.png)

![IEEE14 representative RMS event states](RMS/IEEE14/results/comparison/event/representative_state_trajectories.png)

### IEEE39

![IEEE39 representative RMS states](RMS/IEEE39/results/comparison/base/representative_state_trajectories.png)

![IEEE39 representative RMS event states](RMS/IEEE39/results/comparison/event/representative_state_trajectories.png)

### NPCC140

![NPCC140 representative RMS states](RMS/NPCC140/results/comparison/base/representative_state_trajectories.png)

![NPCC140 representative RMS event states](RMS/NPCC140/results/comparison/event/representative_state_trajectories.png)

### WECC179

![WECC179 representative RMS states](RMS/WECC179/results/comparison/base/representative_state_trajectories.png)

![WECC179 representative RMS event states](RMS/WECC179/results/comparison/event/representative_state_trajectories.png)
