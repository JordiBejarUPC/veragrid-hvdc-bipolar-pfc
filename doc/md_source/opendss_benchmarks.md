# OpenDSS harmonic and protection benchmarks

These examples compare the native VeraGrid OpenDSS importer and studies with a locally built OpenDSS-C executable. They are small controlled cases intended to make differences observable, not validation of every supported network or device model. The DSS inputs, Python runners, full CSV tables and per-case reports are in `benchmarks/opendss_comparison/data/feature_benchmarks/` in the repository.

From the repository root, run all feeder and feature benchmarks with:

```bash
.venv/bin/python benchmarks/opendss_comparison/benchmark.py --opendss /path/to/OpenDSSC
```

The default executable is the neighbouring `OpenDSS-C/OpenDSSC` build. The runner writes feeder results to `benchmarks/opendss_comparison/results.csv` and feature coverage to `benchmarks/opendss_comparison/feature_results.csv`. Each feature folder also has a `run.py` for running that example on its own using the default executable. `compared` records that both programs produced values; it is not a pass/fail verdict.

## Harmonics: three-phase load and line

The `harmonic_load` case uses a 20 kV, 50 Hz source, a 0.04 + j0.2 Ω three-phase line and a 3 MW + 0.3 MVAr wye load. Its spectrum contains orders 3, 5 and 7. Both solvers first calculate the fundamental operating point. OpenDSS is configured with `neglectloady=yes`; the comparison covers load-bus phase voltages and line terminal currents, including magnitudes and angles. The table below shows phase A magnitudes from the checked-in run; the full CSV contains all phases and angles.

| Order | OpenDSS voltage (V) | VeraGrid voltage (V) | OpenDSS current (A) | VeraGrid current (A) |
| --- | ---: | ---: | ---: | ---: |
| 3 | 1.77596 | 1.77596 | 3.48295 | 3.48295 |
| 5 | 17.4288 | 17.4288 | 17.4148 | 17.4148 |
| 7 | 10.9758 | 10.9758 | 7.83664 | 7.83664 |

![OpenDSS and VeraGrid harmonic voltage magnitudes by phase](figures/opendss_benchmarks/harmonics.png)

The third harmonic is zero sequence in this balanced example and is sensitive to earth return. The importer retains the OpenDSS `Rg`, `Xg` and `rho` values, including line-code values and defaults. VeraGrid applies their frequency correction before inverting the phase impedance matrix. A separate check with `Rg=Xg=0` disables the correction in OpenDSS. The model still does not represent every broadband frequency effect; see [Three-phase harmonics](harmonics.md).

## Coordination: primary and backup overcurrent relays

The `protection_sequence` case has a source, two feeder sections, and primary and backup relays. A three-phase fault of 0.01 Ω is applied at the load bus. VeraGrid uses a three-phase prefault power flow and phase-domain short circuit. To obtain independent reference times, OpenDSS runs the same fault twice, disabling the other relay in each run. Both solvers use 0.2 s primary and 0.6 s backup settings.

| Quantity | OpenDSS (s) | VeraGrid (s) |
| --- | ---: | ---: |
| Primary opening | 0.21 | 0.20 |
| Backup opening | 0.61 | 0.60 |
| Coordination margin | 0.40 | 0.40 |

OpenDSS runs in duty mode with 0.01 s steps; VeraGrid records continuous event times. The 0.01 s opening-time difference is retained in the output. The combined run also checks that the primary opens before the backup operates. Raw event logs are saved beside the comparison table.

![Primary and backup relay clearing times](figures/opendss_benchmarks/coordination.png)

## Sequence: fast trip, reclose and lockout

The `recloser_sequence` case applies a permanent three-phase 0.01 Ω fault to a feeder with one recloser. It has one fast shot, one delayed shot and a 0.2 s reclose interval. The OpenDSS event log and VeraGrid sequence are compared by operation and timestamp:

| Operation | OpenDSS (s) | VeraGrid (s) |
| --- | ---: | ---: |
| Open, fast shot | 0.21 | 0.20 |
| Reclose | 0.41 | 0.40 |
| Open, delayed shot | 0.81 | 0.80 |
| Lockout | 0.81 | 0.80 |

![Recloser opening and closing sequence](figures/opendss_benchmarks/recloser.png)

The sequence calculation applies each event to a numerical circuit and recalculates the operating point and fault. It does not change the source grid. The OpenDSS run again uses 0.01 s duty steps. These cases do not cover every curve, phase-selective fuse operation, source, transformer or control mode; inspect the import log and case reports before extending a comparison.
