# WECC240 trajectory discrepancy: IEEEST input reduction

The main discrepancy is in the **VeraGrid benchmark fixture's stabilizer
equations**. A reduction used for the small-signal comparison was also used
for the time-domain simulation. It freezes the speed input of all ten IEEEST
stabilizers, disabling their disturbance response. This is not principally
integration-tolerance error.

## Equation-level cause

In `wecc240_generators.py`, `get_ieeest_wecc_template()` declares
`u = omega - 1`, but does not use it in the equations. Instead it retains
`x_p2` with `dx_p2/dt = 0` and initializes it to zero. The other stabilizer
states are driven by `x_p2`, so their zero initial conditions produce zero
stabilizer output throughout the event.

PowerSimulationsDynamics 0.16.2 takes speed deviation as input for the
WECC devices' `input_code=1`. Its second-order input filter has:

```
A4 * dx_p1/dt = u - A3*x_p1 - x_p2
     dx_p2/dt = x_p1
```

The actual WECC JSON parameters have `A3=A4=0`. Thus the first equation is
the algebraic constraint **`x_p2 = omega - 1`**, not a reason to freeze
`x_p2`. Eliminating a descriptor variable must preserve that constraint.
The fixture comments explicitly describe matching Julia's reduced
small-signal Jacobian; that construction does not preserve this
time-domain input constraint.

The local Julia sources establishing these equations are
`PowerSimulationsDynamics/fgtam/src/models/generator_models/pss_models.jl`
(`get_pss_input_signal`, `mdl_pss_ode!`) and
`src/models/common_controls.jl` (`low_pass_2nd_mass_matrix`).
`PowerSystemCaseBuilder` loads `WECC_240_dynamic.json`, whose ten IEEEST
records all use this input code and these zero coefficients.

## Controlled experiment

The experiment changes only the ten persisted `x_p2` derivative equations
to the corresponding generator's `domega/dt`. Since the initial conditions
are `x_p2=0` and `omega=1`, this preserves `x_p2=omega-1` while retaining
the same dimensions and initialization. It is an isolation experiment;
a production port should implement the algebraic elimination explicitly.

Both modes use the vectorized backend, the same independently prepared
operating point, the same line trip at 1 s, and a five-second simulation.
Controls are atol=1e-10, rtol=1e-7, maximum step=0.001 s and algebraic
projection tolerance=1e-10. The reference is the existing successful
`wecc_convergence/julia_small_step.csv` (501 output samples).

| Trajectory | Bus 1101 voltage RMSE | Maximum difference |
|---|---:|---:|
| Fresh unchanged fixture | 8.12852e-5 pu | 2.50553e-4 pu |
| Restore only the ten stabilizer inputs | 9.83536e-7 pu | 2.69384e-6 pu |

The isolated change reduces RMSE by approximately **83 times**, removing
about **98.8%** of the previous RMSE. All ten restored input constraints
hold within 8.66e-15 in the completed experimental trajectory.
The fresh unchanged run reproduces the previous `tight.csv` trajectory
within 3.41e-10 pu, despite unrelated intervening work in this checkout.

[Aligned samples](results/wecc_pss_audit/comparison.csv),
[native baseline](results/wecc_pss_audit/baseline.csv),
[native restored response](results/wecc_pss_audit/pss.csv), and
[metrics and input hashes](results/wecc_pss_audit/summary.json) retain the
evidence. Both experimental solves initialized and completed five seconds.
The permanent `audit_wecc_pss.py pss` runner was also executed and reproduced
the original restored trajectory exactly, with all state values finite.
No additional pytest suite was run for this diagnostic-only change.

Before the trip, the previously finest unchanged trajectory and the
tightened Julia reference differ by at most 1.98e-7 pu. A fresh Julia solve
at atol=1e-8, rtol=1e-6 and maximum step=0.0025 s reproduced the saved
`julia_tight.csv` voltage trajectory exactly. Its later device-signal
export failed on an inactive generator; the completed voltage simulation
and voltage CSV were retained, and no complete limiter survey is claimed.

## Other findings and limits

The renewable model superficially appears to have a disconnected plant
reactive controller. However, all 37 Julia plant reactive deadbands are
[-1, 1] pu, with zero active-power droop gains and zero inner reactive
voltage-injection gain. Reconnecting the unsaturated plant equations
without preserving the deadband is not an equivalent experiment: that
attempt failed at approximately 1.8364 s and is excluded from accuracy
comparisons. A missing connection alone does not establish a cause.

The remaining approximately 1e-6 pu discrepancy has not been fully
attributed. The fixtures also simplify limiter/deadband behavior, and
Julia uses a different network precision and numerical implementation.
No claim is made that any one of these explains the residual. The
stabilizer finding concerns the WECC case, not the separate two-bus
angle discrepancy. No new timing or equal-accuracy speedup is claimed.

## Reproduction

From the repository root, using an explicitly selected writable cache:

```bash
.venv/bin/python benchmarks/powersystems_julia/audit_wecc_pss.py baseline --output /tmp/wecc_pss_audit --cache /tmp/wecc_pss_blocks.sqlite
.venv/bin/python benchmarks/powersystems_julia/audit_wecc_pss.py pss --output /tmp/wecc_pss_audit --cache /tmp/wecc_pss_blocks.sqlite
```

`audit_wecc_pss.py` modifies only the in-memory model. It leaves the saved
fixtures and engine equations untouched. Compare the native voltage CSVs
against the tightened reference by interpolating to its timestamps, as in
the existing convergence study. Cold symbolic-cache construction can be
substantially slower than repeated runs. These are diagnostic solves,
not timing measurements.

## Corrected time-domain fixture

`src/tests/data/powersystems_julia/wecc_240_time_domain.veragrid` now stores
the explicit constraint elimination: `x_p2` and its zero derivative are
removed, and every occurrence in the remaining equations is replaced with
`omega - 1`. Its 1,648 states have no redundant stabilizer input state.
The original 1,658-state fixture remains dedicated to the existing
small-signal reduced-Jacobian comparison and historical audit modes.

`prepare_case('wecc_240')` now loads the corrected file, so the ordinary
time-series, upstream comparison, compiled benchmark and convergence
runners use it automatically. `generate_wecc_time_domain.py` regenerates
the new file from the original fixture; `generate_fixtures.py` also exports
it after building the original model. Static network data and generator
P/Q values are preserved across save and reload.

The serialized fixture completed the full five-second trip simulation
with 501 finite output samples. Its voltage RMSE is **9.83553e-7 pu**,
with **2.69391e-6 pu** maximum difference against tightened Julia.
It agrees with the redundant-state isolation experiment within
**2.73e-10 pu**, validating the actual saved model rather than only an
in-memory equation patch. See [corrected fixture trajectory](results/wecc_pss_audit/fixture.csv)
and [saved validation](results/wecc_pss_audit/fixture_validation.json).

```bash
.venv/bin/python benchmarks/powersystems_julia/generate_wecc_time_domain.py
.venv/bin/python benchmarks/powersystems_julia/audit_wecc_pss.py fixture --output /tmp/wecc_pss_audit --cache /tmp/wecc_pss_blocks.sqlite
.venv/bin/python benchmarks/powersystems_julia/audit_wecc_pss.py fixture --compiled --output /tmp/wecc_pss_audit --cache /tmp/wecc_pss_blocks.sqlite
```

The compiled backend currently opens the normal VeraGrid user cache even
when a different cache path is supplied; its validation therefore needs
write access to that cache. The vectorized check uses the supplied path.
The compiled attempt was interrupted after more than eight minutes in
Numba lowering while preparing the category AD Jacobian, before
integration began. [The traceback is retained](results/wecc_pss_audit/fixture_compiled_attempt.log).
That earlier incomplete compilation check is superseded by the completed
[current compiled-backend comparison](results/compiled_fixture_comparison/README.md).
Both fixtures now have successful compiled solves. The comparison also
identified avoidable expression rebuilding in the exporter: it now rewrites
only equations containing `x_p2`, preserving unrelated expression sharing.
The smaller generated code gives exactly the same sampled corrected voltage
trajectory, with 9.83554e-7 pu RMSE against tightened Julia.

Historical timing tables and plots have not been relabeled as measurements
of this corrected model. A fresh timing study remains separate work.
