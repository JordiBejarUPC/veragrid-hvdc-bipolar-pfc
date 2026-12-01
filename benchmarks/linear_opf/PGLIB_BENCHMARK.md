# PGLib snapshot benchmark suite

This suite is separate from the earlier IEEE time-series experiment. Results
are checkpointed under `pglib_results`; incomplete runs must not be described
as a completed validation.

The next input set comprises all 204 uploaded MATPOWER cases: 72 standard,
66 `__api`, and 66 `__sad` cases. Previous results cover the earlier standard-only
scope and predate the corrected VeraGrid penalty costs. MATPOWER exports the
numeric input with consecutive internal bus numbering. Ordering metadata is
removed before MATPOWER solves so returned arrays retain that same ordering.
Original external ordering metadata remains available in `input.mat`.

| Study | VeraGrid | PyPSA | MATPOWER |
|---|---|---|---|
| 1a | Default linear OPF | Native linear optimization | Native DC OPF |
| 1b | Existing losses approximation option | Native secant loss approximation | Unsupported by standard DC OPF |
| 1c | Existing four-segment quadratic-cost approximation | Native quadratic objective | Native quadratic DC OPF |
| 1d | Existing contingency option with explicit groups | Native branch-outage SCLOPF; generator outages unsupported | MOST with native corrective reserve bounds |

For 1a, 1b, and 1d only higher-than-linear polynomial coefficients are disabled;
the supplied linear and constant coefficients are retained. No replacement fuel
costs are introduced. Native shedding and soft-limit policies are preserved,
so these formulations do not necessarily have identical feasible sets.

N-1 branch lists exclude bridges of the multigraph, preserving eligible
parallel circuits. Generator trips include generators with positive capacity.
Native extensive N-1 expansions above 500,000 estimated state-equation entries
are marked `resource_limit`; they are not counted as successful solves. Python
engine/case jobs have an external 300-second wall budget in the current run.
Timeouts and native exceptions remain explicit checkpoints.

`summary.csv` audits native solve status, generation cost evaluated from the
source coefficients, generation bounds, nodal balances, branch DC equations,
maximum branch loading, angle-limit violations, shedding, and losses.
`comparisons.csv` reports pairwise generator, branch-flow, loading-percentage,
branch-angle, shedding, and source-cost differences. Cost differences for 1b
and 1d are not strict numerical-equivalence tests because their native models
differ. Generation cost excludes soft-constraint penalty terms.

Raw native case files, canonical inputs, individual result arrays, and diagnostic
messages are retained per case. Equal-cost dispatch alternatives can produce
different generator allocations without a cost error. A native success flag
does not establish hard thermal or generator N-1 feasibility.

## Reproduction

From this folder in MATLAB:

```matlab
run_pglib_matpower('export');
run_pglib_matpower('solve');
```

From the repository root in PowerShell:

```powershell
& benchmarks/linear_opf/.venv/Scripts/python.exe benchmarks/linear_opf/run_pglib_benchmark.py --phase prepare
& benchmarks/linear_opf/.venv/Scripts/python.exe benchmarks/linear_opf/run_pglib_benchmark.py --wall-seconds 300
& benchmarks/linear_opf/.venv/Scripts/python.exe benchmarks/linear_opf/run_pglib_benchmark.py --phase summarize
```

The Python runner resumes completed checkpoints. Use `--case`, `--study`, and
`--engine` for targeted diagnostics and `--rerun` to replace selected outcomes.
MATPOWER's third argument `true` replaces its previous checkpoints.

## Findings established by the IEEE14 smoke run

MATPOWER and PyPSA agree on baseline generation and cost to numerical precision.
VeraGrid matches generation and cost, while its fixed-tap branch equations
produce approximately 0.709 MW maximum branch-flow and 0.320 degree maximum
branch-angle differences on this case's non-unity transformer taps.

VeraGrid and PyPSA's different native loss approximations produce different
loss-inclusive dispatches; this is a formulation difference, not by itself a
solver error. IEEE14 also lacks enough capacity after its largest generator
trip: only 59 MW would remain for 259 MW demand. A soft-constrained native
security solve returning optimal must not be reported as physical N-1 success.

Runner validation caught and corrected the distinction between MATPOWER's PG
initial guess and PyPSA 1.4's hard `p_set` constraint, preserved the linear
coefficient when disabling quadratic costs, and passed explicit contingency
groups to VeraGrid. Two zero-filled disposable Numba cache indexes were
invalidated after they prevented contingency-factor compilation.

## Recreating large static model files

`--phase models` recreates both associated model folders without running OPF.
It releases the VeraGrid object graph before constructing the PyPSA network.
For cases above 30,000 buses without contingency data, it streams the native
VeraGrid snapshot archive instead of materializing the full circuit and its
generated symbolic graph together. This avoids the observed memory exhaustion
on the 16 GB workstation during the 78,484-bus model export.

The streaming path preserves native snapshot fields, profile defaults,
electrical parameters, generator cost curves and configured load/branch costs.
Its schema comes from a small native archive made by the normal builder.
Generated RMS/EMT symbolic graphs are omitted; no source dynamics are present
in these static MATPOWER cases. This path is for snapshot models, not custom
dynamic or contingency-model conversion.

It can also be selected explicitly with `--phase stream-models --case CASE`.
Use one process per very large case so memory is released between exports.
The path was validated by reopening a streamed case89_pegase API file with
VeraGrid and comparing component counts, generator/load values and costs,
reactances, transformer taps and phase shifts against the standard export.

Known formulation and reporting differences are documented in
[FORMULATION_DIFFERENCES_1a.md](FORMULATION_DIFFERENCES_1a.md); recreating model
files does not apply those proposed formulation corrections.
