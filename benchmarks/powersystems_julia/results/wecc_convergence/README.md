# WECC240: tolerance, step-size and runtime convergence

This study used the historical stabilizer fixture. The subsequent
[equation audit](../../WECC_DISCREPANCY.md#corrected-time-domain-fixture)
identified and corrected the main mismatch. Current benchmark commands
load the corrected time-domain fixture; the results below retain the
original study's measurements.

Fresh five-second tests in the **upstream VeraGrid checkout**, with the line trip at 1 s. **Tightening the controls does not remove the cross-engine discrepancy.** Both engines have successful refined trajectories that agree closely within their own implementation, while the voltage difference between engines remains approximately **8.13e-5 pu RMS / 2.51e-4 pu maximum**.

The earlier suggestion that ordinary integration error was the principal cause is not supported by this study. The result indicates a systematic difference that requires a model, parameter-mapping, event-handling or solver-implementation audit; this study does not identify the exact cause. It does not establish identical nonlinear models or physical instability.

![Runtime and cross-engine accuracy](accuracy_cost.png)

[Trajectory and difference plot](convergence_trajectories.png) · [Within-engine convergence](within_engine_convergence.png) · [Exact comparison CSV](comparison.csv) · [Summary JSON](summary.json)

## VeraGrid cost and agreement

The compiled full-vectorized backend uses adaptive BDF1–5 with sparse LU. All settings use the same model, initial conditions, line trip, 5 s duration and **0.01 s output grid**. Only local-error tolerances, maximum internal step and the explicitly recorded projection tolerances change.

| Setting | Absolute / relative tolerance | Maximum step | Integration | Slowdown | RMSE vs tightened Julia |
|---|---|---:|---:|---:|---:|
| Baseline | 1e-6 / 1e-3 | 10 ms | 3.29 s | 1.00× | 8.136e-5 pu |
| Tolerance only | 1e-8 / 1e-5 | 10 ms | 4.09 s | 1.24× | 8.134e-5 pu |
| Step only | 1e-6 / 1e-3 | 2.5 ms | 5.12 s | 1.55× | 8.127e-5 pu |
| Combined | 1e-8 / 1e-5 | 2.5 ms | 6.17 s | 1.87× | 8.128e-5 pu |
| Tight | 1e-10 / 1e-7 | 1 ms | 12.37 s | 3.75× | 8.129e-5 pu |
| Finest | 1e-11 / 1e-8 | 0.5 ms | 22.35 s | 6.79× | 8.128e-5 pu |

These are **single warm integration measurements**, not full fresh-build totals or a timing distribution. Grid/PF setup took **6.47 s** and the one shared compiled problem build took **81.06 s**. The solver is recreated and event parameters reset before every run. A warmup is excluded; the repeated baseline after the sweep matches its initial trajectory exactly and takes 3.11 s, indicating normal timing variation. The comparison uses this study's 3.29 s baseline rather than the historical instrumented benchmark's 3.62 s.

Projection residual tolerance remains 1e-6 for the first four settings, then tightens to 1e-10 / 1e-11. Accepted steps grow from 525 to 10,047. The combined and tight curves differ from VeraGrid's finest curve by at most **7.24e-8 pu** and **5.88e-9 pu**, respectively. Thus the remaining cross-engine gap is much larger than these observed within-engine refinement differences. Only the bus 1101 voltage observable is assessed; convergence of every state is not claimed.

## Julia reference checks and failures

PowerSimulationsDynamics.jl / Sundials IDA was also run at tighter settings, independently rebuilding its model for each solve and preserving the 0.01 s output grid.

| Successful setting | Absolute / relative tolerance | Maximum step | Integration |
|---|---|---:|---:|
| Baseline | 1e-6 / 1e-3 | 10 ms | 18.89 s |
| Tight | 1e-8 / 1e-6 | 2.5 ms | 33.29 s |
| Smaller step, selected reference | 1e-8 / 1e-6 | 1 ms | 84.28 s |

The two tightened Julia results agree within **5.23e-8 pu maximum**. The original committed Julia reference differs from the selected reference by 1.21e-6 pu RMS / 5.06e-6 pu maximum. Tightening Julia therefore changes the reference slightly, but does not close the approximately 2.5e-4 pu cross-engine gap.

Three additional settings **failed** and are not used as successful references:

- 1e-10 / 1e-8, maximum step 1 ms.
- 1e-9 / 1e-7, maximum step 1 ms.
- 1e-8 / 1e-6, maximum step 0.5 ms.

All fail at the **1 s line trip** with repeated IDA error-test failures at tiny steps. PowerSimulationsDynamics reports return code `Unstable` / `SIMULATION_FAILED`; this is recorded as a numerical event-time failure, not a physical stability conclusion. Logs preserve the underlying messages. The first failed attempt did not record its integration duration; its CSV field is deliberately empty. `julia_failures.csv` records all failed settings. Further refinement of Julia is therefore limited by this event-time issue, and the selected reference is a successful tightened result, not an exact solution.

## Reproduction and verification

From `/home/pablo/Desktop/eroots/VeraGrid`:

```bash
.venv/bin/python benchmarks/powersystems_julia/wecc_convergence.py --output benchmarks/powersystems_julia/results/wecc_convergence
julia --startup-file=no --project='../power systems julia' benchmarks/powersystems_julia/wecc_convergence.jl benchmarks/powersystems_julia/results/wecc_convergence
julia --startup-file=no --project='../power systems julia' benchmarks/powersystems_julia/wecc_convergence.jl benchmarks/powersystems_julia/results/wecc_convergence refine
.venv/bin/python benchmarks/powersystems_julia/plot_wecc_convergence.py --output benchmarks/powersystems_julia/results/wecc_convergence --reference julia_small_step
```

BLAS is limited to one thread; engines run sequentially. Model construction and interpreter/import overhead are outside the reported integration timers. No model equations, network data or engine numerical code were changed for this study. This is the same local upstream engine tree as the preceding fresh comparison, including its documented pre-existing edits and compiled-category fix.

Verification includes solver initialization/convergence checks, finite complete trajectories, parameter-reset equality before every VeraGrid solve and exact baseline-repeat equality afterward. Source fingerprints are saved in `verification.json`; `provenance.json` hashes the input records and current study scripts. All three figures were visually inspected. Fresh cases include eight completed VeraGrid solves, four completed Julia solves (one warmup each), and three explicitly failed Julia attempts. No additional pytest suite was run for these benchmark-only scripts.
