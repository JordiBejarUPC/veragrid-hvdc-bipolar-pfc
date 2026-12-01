# Linear economic dispatch benchmarks

Study **1** is a snapshot solve at the first profile point. Study **1b** runs
the complete source time series with `TimeGrouping.Hourly`. Hourly grouping
partitions the optimization; it does not resample or average the input points.
PyPSA uses the same partitions, including VeraGrid's final-group convention.

Both studies use `OptimalPowerFlowOptions()` defaults with HiGHS. Normal
generation dispatch retains the default DC network, generator bounds, load
shedding, and penalized branch overloads. Unit commitment, ramping, minimum
up/down times, reserves, contingencies, losses, and quadratic costs are disabled.
This is network-constrained economic dispatch, as represented by the default
VeraGrid options.

## Cases and preparation

Only cases already present under `Grids_and_profiles/grids` are used:

| Prepared case | Source | Profile treatment |
|---|---|---|
| ieee39 | IEEE39_1W.gridcal | Preserve all native time points and load profiles |
| ieee57 | IEEE57_withcont_withprofiles.gridcal | Preserve all native time points and load profiles |
| ieee118 | IEEE118_opf.gridcal | Apply the existing IEEE39 aggregate demand shape, normalized to mean one, to each original P/Q load |

The IEEE39 source actually contains **672 hourly points from 2018-01-01 01:00
through 2018-01-29 00:00**, despite its `1W` filename. Both IEEE39 and the derived
IEEE118 case use all 672 points. IEEE57 retains its 10 source points.

The IEEE39 battery is excluded in the prepared copy to scope these baselines
to generation dispatch. Original repository cases remain untouched. All source
generators are dispatchable in the prepared cases. Snapshot values are set to
profile point zero. No ACTIVSg raw files or external profiles are used.

### Costs

Each generator receives a transparent linear marginal-cost assumption based on
its source Pmax relative to the largest source generator. These are illustrative,
plausible merit-order costs, **not
verified fuel identities or contemporary market prices for the IEEE plants**.
The numerical prices come from the existing repository case
`pypsa-eur-great-britain-99-bus.veragrid`; no new external cost dataset is used.

| Pmax / largest generator Pmax | Proxy | Cost per MWh |
|---|---|---:|
| >= 0.8 | coal | 24.10344827586207 |
| >= 0.5, < 0.8 | CCGT | 47.2 |
| >= 0.2, < 0.5 | OCGT | 58.38461538461539 |
| < 0.2 | oil | 130.22646310432572 |

No-load and quadratic coefficients are zero. Shedding costs 10,000 per MWh.
The source branch-overload penalties are preserved. Per-generator assumptions
are recorded in `cases/<case>/generator_costs.csv` and in each native case.

## Cross-tool equivalence

PyPSA networks are constructed explicitly from each prepared VeraGrid case.
Their unit-voltage AC lines use `x = source.X / source.Sbase`, matching
VeraGrid's default DC equation. Fixed transformer tap magnitudes are absent
from that equation, so they are also absent from the benchmark translation.
The selected cases must have active branches and zero phase shifts; the
translator asserts this instead of silently discarding a phase shift.
Soft branch bounds are added to PyPSA's Linopy model with the same overload
penalties as VeraGrid. Per-load shedding generators have the same bounds and
costs. Input NetCDF files require the runner's `soften_limits` step when solved;
that customization is not serialized as a native PyPSA component.

The comparison checks solve success, independently recomputed objective rates,
nodal balance, generator and shedding bounds, and DC cycle equations. Objective
relative tolerance is 1e-6; feasibility tolerance is 1e-5 MW. Dispatch differences
are reported but are not a failure by themselves: equal marginal costs permit
multiple optimal dispatches. The selected cases use fixed topology. Native
VeraGrid voltage-angle bounds are not separately imposed in PyPSA. Reconstructed
angles relative to the source reference bus must satisfy those bounds; a failed
check aborts the benchmark. The selected cases require one explicit reference.

VeraGrid's default linear objective sums cost rates without weighting them by
time-step duration. `*_cost_rate_sum` matches that convention in both tools;
it must not be interpreted as a duration-weighted energy bill.

## Running

From the repository root, using the existing environment (no new dependencies):

```powershell
& benchmarks/linear_opf/.venv/Scripts/python.exe -u benchmarks/linear_opf/run_benchmarks.py
```

`--case ieee39`, `--case ieee57`, or `--case ieee118` runs one case. Each invocation
overwrites `results.csv` with the cases it ran. The script imports the engine
from this checkout, not the installed release. `versions.json` records the
engine path, Python, numerical/solver package versions, and machine platform.

`cases/` contains native `.veragrid` cases, PyPSA input `.nc` files for each
study, per-generator costs, and compressed `.npz` generation, shedding, and
branch-flow results from each engine. `results.csv` contains timings and
comparison metrics. Results are written after each completed study, and the
runner fails at the end if a comparison fails.

Use `--verify-only` to reopen the saved native cases, NetCDF networks, and result
arrays and repeat the artifact and feasibility checks without rerunning solves.

Timing covers driver/model construction and optimization, excluding file IO,
case preparation, translation, and independent result validation. Both tools
receive an untimed snapshot warm-up before their reported snapshot timing;
the time-series run follows that warm-up. Both HiGHS interfaces use default
solver settings, including default thread selection. PyPSA uses Linopy's direct
HiGHS API, matching VeraGrid's in-process HiGHS interface and avoiding LP file IO.
These are single-run wall timings, not statistical performance estimates.

## MATPOWER in the benchmark environment

The official MATPOWER **8.1** release is installed at
`.venv/share/matpower8.1`. MATPOWER is MATLAB/Octave code, not a Python package;
this environment uses the available MATLAB R2025b runtime. The release files
are kept inside the ignored virtual environment, while `matpower_installation.json`
records their download source and archive checksum.

From this benchmark folder in MATLAB, activate the local installation and run:

```matlab
assert(activate_matpower());
results = rundcopf('case9', mpoption('verbose', 0, 'out.all', 0));
assert(results.success);
```

`activate_matpower.m` locates the release relative to itself and calls the
official `install_matpower(1, 0, 0)` installer. This registers the bundled
MATPOWER, MIPS, MP-Opt-Model, MP-Test, and MOST paths for the current session.
It does not save MATLAB's global path or modify OS environment variables.

Run `test_matpower(0, 1)` after activation to repeat the official core test suite.
Optional solver tests are skipped when their solvers are unavailable. The
official release can be restored from the URL recorded in the installation
manifest if the virtual environment is recreated.

Installation validation on MATLAB R2025b Update 5: **16,604 passed, 5,606 skipped**
in the official test suite; standalone `case9` AC and DC OPF solves both succeeded.
