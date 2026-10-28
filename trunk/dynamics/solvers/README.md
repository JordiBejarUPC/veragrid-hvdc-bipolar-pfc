# In-house adaptive BDF RMS solvers

`AdaptiveBdf15Integration` owns its numerical integration and RMS runtime
handling in one class. The earlier separate `IdaCore` prototype is preserved
on the local `ida-v1` branch.

The BDF1--5 class uses IDA's fixed leading coefficient formulation, scaled
backward divided differences, coefficient rescaling on timestep changes,
prediction, correction error tests and neighboring-order comparisons. Startup
selects a small initial step and raises the order as history becomes available.
It uses Numba vector kernels for prediction and accepted-history updates.
Rejected trials restore the divided differences before changing the step.

Modified Newton reuses a factorization while the derivative coefficient stays
within 3/5 to 5/3 of its cached value, rescales corrections for that coefficient
change, and retries with a fresh Jacobian if reuse fails. Newton convergence
uses IDA's weighted correction-rate test. Error, nonlinear and constraint
failures have separate counters and consecutive failure limits.

Use the RMS options to select the method and its numerical limits:

```python
options = RmsOptions(
    integration_method=DynamicIntegrationMethod.DaeAdaptiveBdf15,
    time_step=0.01,                  # saved output spacing
    bdf_max_step=0.01,              # maximum internal step
    bdf_initial_step=0.0,           # zero selects automatic startup
    bdf_min_step=0.0,
    bdf_max_order=5,
    bdf_absolute_tolerance=1e-6,
    bdf_relative_tolerance=1e-3,
    bdf_suppress_algebraic=False,
    bdf_max_steps=100000,
    bdf_max_failures=10,
    bdf_linear_solver="sparse",      # sparse, dense or gmres
)
```

The internal step is capped by both `time_step` and `bdf_max_step`. Sparse
factorizations use the existing `RmsOptions.sparse_solver` provider. Direct
class callers can also supply per-component absolute tolerances, a positive
`weight_function(y)`, sign constraints (`0`, `±1`, `±2`), a Jacobian-vector
product, and a GMRES preconditioner. Poorly scaled equations need appropriate
preconditioning for an iterative linear solver.

A root callback `roots(t, y, yp)` returns a fixed-size finite vector over the
combined network/FMU vector. `root_directions` selects decreasing (`-1`),
increasing (`1`) or either (`0`) crossings. `root_terminal` marks roots that
stop integration. Terminal roots shorten the combined step before FMU
acceptance. `root_events` records `(time, index, direction)` and
`terminal_time` identifies a terminal endpoint.

`interpolate(time, derivative=0)` evaluates the accepted polynomial or a
requested derivative up to the last accepted order. It is limited to the last
step of the current history segment. Saved output uses that same polynomial;
nonlinear algebraic constraints are not exactly projected at interpolated
output times. Local tolerances do not bound accumulated global error.

Counters are exposed directly on the class: `accepted_steps`,
`rejected_steps`, `error_failures`, `nonlinear_failures`,
`constraint_failures`, `residual_evaluations`, `jacobian_refreshes`,
`jacobian_reuses`, `nonlinear_iterations`, `linear_iterations` and
`order_counts`. `stop_reason`, `last_failure` and `tolerance_scale_factor`
provide failure diagnostics.

Model Exchange FMU states are appended to the internal network vector. They
share the BDF history, Newton solve, error test and acceptance decision. The
network output layout stays unchanged; `solver.fmu_y` holds FMU states in
adapter/state declaration order. The first coupled Jacobian uses finite
differences of the complete residual, including both coupling directions and
direct feedthrough; this can be expensive for large networks.

Rejected FMU candidates restore accepted state and inputs. State-indicator
crossings shorten the combined step to the configured event tolerance. FMU
resets and input-induced events trigger network algebraic projection and a
history restart. Zero-time synchronization does not send another
completed-integrator-step notification. Runtime evaluation budgets cover all
Newton/Jacobian probes, retries and synchronization for the step.

Scheduled RMS samples retain the pre-event values. The solver then applies
the event, projects the right-hand algebraic state and restarts the history.
FMU event endpoints expose the FMU's resolved state.

The supported problem remains a semi-explicit RMS DAE with explicit state
right-hand sides and no derivative symbols inside those right-hand sides or
algebraic equations. Unused derivative metadata is allowed. General implicit
and higher-derivative equations remain outside this interface. Co-Simulation
and manufacturer native runtime models are rejected; procedural state
rollback is still unfinished. This is not a complete implementation of all
SUNDIALS modules, sensitivities, adjoints or parallel backends.

Numerical and native FMI 1/2/3 regression checks:

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q src/tests/RMS/test_adaptive_bdf15.py src/tests/FMI/test_bdf_model_exchange.py src/tests/FMI/test_me_solver_ownership.py src/tests/FMI/test_rms_fmu_integration.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_adaptive_bdf15_analytic.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/sweep_adaptive_bdf15.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/calibrate_bdf15_error.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_adaptive_bdf12.py --order 5 --case ieee9
```

The Julia reference uses Sundials.jl 6.3.0 / SUNDIALS 7.5.0 on
`x'=-x, z=x²`, initial `y=(1,1)`, `yp=(-1,0)`, absolute tolerance `1e-8`,
relative tolerance `1e-7`, initial step `1e-5` and maximum step `0.01`.
Both implementations take 126 accepted steps, 4 error-test failures and 21
Jacobian evaluations. Native IDA uses 160 residual evaluations; VeraGrid adds
one call to calculate the initial slope. The saved trajectories agree within
`1.1e-15` in this check. Regenerate the reference using:

```bash
julia --project='../power systems julia' trunk/dynamics/solvers/check_ida_julia.jl /tmp/ida_reference.csv
```

Source-derived numerical routines retain their BSD notices and the packaged
`SUNDIALS_LICENSE.txt`. No SUNDIALS binary or Python binding is used by VeraGrid.
The separate BDF1--2 solver retains its existing step-doubling formulation.
