# ANDES versus VeraGrid dynamics benchmarks

This benchmark suite compares VeraGrid and ANDES on the Kundur, IEEE14,
IEEE39, NPCC140 and WECC179 systems. It covers RMS time-domain simulation and
RMS small-signal stability, including numerical agreement and computation
times.

Use the Python environment where VeraGrid and ANDES are installed and keep the
VeraGrid repository root as the working directory.

There are always two steps:

1. Generate the saved ANDES reference.
2. Run the matching VeraGrid file. That same file saves the VeraGrid result,
   compares it with ANDES and creates the comparison PNG files.

The comparison scripts do **not** need to be run separately.

## Files to run, in order

### Small signal

First open `small_signal/generate_andes_small_signal_results.py`. The system
is selected near the top of the file with one line:

```python
SYSTEM = "all"
```

`"all"` generates all five systems. Use `SYSTEM = "IEEE14"` to generate only
IEEE14. Run that file. Then run these five files, from top to bottom. Each file
builds its system, runs VeraGrid, saves the numerical result and creates the
comparison figures:

1. `small_signal/Kundur/run_Kundur_small_signal.py`
2. `small_signal/IEEE14/run_IEEE14_small_signal.py`
3. `small_signal/IEEE39/run_IEEE39_small_signal.py`
4. `small_signal/NPCC140/run_NPCC140_small_signal.py`
5. `small_signal/WECC179/run_WECC179_small_signal.py`

### RMS time domain

First open `RMS/generate_andes_rms_results.py`. The system and scenario are
selected near the top of the file:

```python
SYSTEM = "all"
SCENARIO = "all"
```

With both values at `"all"`, the file generates every system and both the
`base` and `event` scenarios. Run that file.

Then run the five VeraGrid benchmarks. Each file runs both the `base` and
`event` scenarios and compares both results:

1. `RMS/Kundur/run_Kundur_rms.py`
2. `RMS/IEEE14/run_IEEE14_rms.py`
3. `RMS/IEEE39/run_IEEE39_rms.py`
4. `RMS/NPCC140/run_NPCC140_rms.py`
5. `RMS/WECC179/run_WECC179_rms.py`

## Run only one system

For IEEE14 small signal:

1. Set `SYSTEM = "IEEE14"` near the top of
   `generate_andes_small_signal_results.py` and run that file.
2. Run `small_signal/IEEE14/run_IEEE14_small_signal.py`.

For IEEE14 RMS:

1. Set `SYSTEM = "IEEE14"` near the top of
   `generate_andes_rms_results.py`. Leave `SCENARIO = "all"` to
   generate both scenarios, and run the file.
2. Run `RMS/IEEE14/run_IEEE14_rms.py`.

Choose the matching system name and `run_<SYSTEM>_*.py` file for the other systems.

The ANDES generator is required only when the corresponding reference artifacts
are absent or are intentionally being recomputed. Otherwise, run only the
VeraGrid file.

In PyCharm, open the corresponding `.py` file and use **Run**. Set the
repository root as the working directory. None of the generator or `run_*`
files needs script parameters.

## Result locations

Small signal writes:

```text
small_signal/<SYSTEM>/
├── run_<SYSTEM>_small_signal.py
└── results/
    ├── ANDES/       Reference generated once
    ├── VeraGrid/    VeraGrid benchmark calculation
    ├── comparison/  Error tables, report and PNG figures
    └── timing_summary.txt
```

RMS writes:

```text
RMS/<SYSTEM>/
├── run_<SYSTEM>_rms.py
└── results/
    ├── ANDES/base/ and ANDES/event/
    ├── VeraGrid/base/ and VeraGrid/event/
    ├── comparison/base/ and comparison/event/
    └── timing_summary.txt
```

A benchmark run writes numerical CSV/JSON results into these folders. Every
system also gets a `results/timing_summary.txt`: small signal contains its
complete phase breakdown, while RMS consolidates both the base and event
breakdowns in one file. Each timing summary distinguishes the dynamic
simulation total from the optional simulation-plus-export total and states
exactly which operations belong to every phase. Subcomponent rows are
diagnostic detail already included in a parent phase, not extra time to add.
The output artifacts include
representative PNG figures and the summary tables presented in the two
Markdown reports. The benchmark does not create or require `.veragrid`
snapshots.

In these reports, **dynamic simulation total** means dynamic-problem
preparation plus RMS integration or small-signal calculation. Case/model
construction and power flow are prerequisites and are excluded. Result-file
export is added only to the secondary total; script overhead, warm-ups,
comparison and figure generation remain outside both totals. All reported
durations are wall-clock times, not CPU times.

For methodology and benchmark results, see [small_signal.md](small_signal.md)
and [rms.md](rms.md).
