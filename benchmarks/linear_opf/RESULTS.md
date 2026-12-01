# Snapshot and hourly grouped economic dispatch

All six comparisons passed: both tools solved successfully, objective rates
matched within tolerance, and independent nodal balance, DC flow, generator
limits, shedding bounds, and source voltage-angle checks passed.

| Grid | Study | Points | VeraGrid (s) | PyPSA (s) |
|---|---|---:|---:|---:|
| IEEE39 | 1: snapshot | 1 | 0.0106 | 0.8669 |
| IEEE39 | 1b: hourly grouping | 672 | 8.9549 | 438.8410 |
| IEEE57 | 1: snapshot | 1 | 0.0142 | 0.9486 |
| IEEE57 | 1b: hourly grouping | 10 | 0.1794 | 10.3160 |
| IEEE118 | 1: snapshot | 1 | 0.0354 | 1.2768 |
| IEEE118 | 1b: hourly grouping | 672 | 21.8575 | 1839.1309 |

These are single warm wall timings, including model construction and
optimization. They are not statistical estimates or solver-only comparisons.
Both tools use HiGHS through an in-process API with default solver settings.
Imports, file IO, case preparation, translation, validation, and the untimed
snapshot warm-up are excluded. See [README.md](README.md) for exact scope,
translation, cost assumptions, and reproduction commands; [results.csv](results.csv)
contains unrounded metrics.

## Numerical agreement and interpretation

- Largest relative objective-rate difference: approximately **7.0e-13**.
- Largest independent feasibility residual: below **1.6e-9 MW**.
- No load shedding in either tool for any of the six runs.
- Equal-cost generators permit different optimal allocations: the maximum
  individual generator difference is 900 MW in IEEE39. Matching costs and
  independently feasible dispatches establish agreement; identical allocations
  are not required.
- Default thermal constraints are soft. Both tools report matching maximum
  overloads: about 8.37 MW in IEEE57 and 138.16 MW across IEEE118's full series.
  IEEE39 has no material overloads. These are not hard-limit-feasible dispatches
  for IEEE57/IEEE118.

Costs are documented benchmark fuel proxies using prices already present in
the repository's Great Britain case. They are not verified IEEE plant fuel
identities or current market prices. IEEE118 uses the existing IEEE39 demand
shape, normalized to mean one, applied to its original loads. IEEE39's battery
is excluded from the generation-only prepared copy.

The IEEE39 filename says `1W`, but its actual profile has 672 hourly points
covering 28 days. All 672 points were retained for IEEE39 and derived IEEE118.

## Delivered artifacts

Each `cases/<grid>/` directory contains the prepared `.veragrid` case, two
native PyPSA `.nc` inputs, per-generator cost assumptions, a source hash and
profile manifest, and four compressed result arrays. The PyPSA input networks
require the runner's documented soft-limit customization when solving.

Validation commands:

```powershell
& benchmarks/linear_opf/.venv/Scripts/python.exe -u benchmarks/linear_opf/run_benchmarks.py
& benchmarks/linear_opf/.venv/Scripts/python.exe -u benchmarks/linear_opf/run_benchmarks.py --verify-only
& benchmarks/linear_opf/.venv/Scripts/python.exe -m py_compile benchmarks/linear_opf/run_benchmarks.py
```
