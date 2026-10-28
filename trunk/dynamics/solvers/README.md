# In-house adaptive BDF RMS prototypes

The solver accepts a semi-explicit RMS DAE: dynamic states have explicit
right-hand sides, algebraic equations contain no declared derivative symbols,
and both are evaluated by the existing RMS problem callbacks. It rejects
problems with symbolic derivative variables, FMUs, or manufacturer native
runtime models. The saved output spacing is also the maximum internal step.

The BDF derivative uses a Numba-compiled vector kernel. For each attempted
step, the solver computes `history_term = a1*y_previous + a2*y_older` once.
Every Newton trial then evaluates `yp = a0*y_trial + history_term`; only the
state part of `yp` enters the semi-explicit DAE residual.

Run the derivative formula check and the off-grid-event comparison from the
repository root:

```bash
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_bdf_derivatives.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_adaptive_bdf12_analytic.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_adaptive_bdf15_analytic.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/sweep_adaptive_bdf15.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/calibrate_bdf15_error.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_adaptive_bdf12.py
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_adaptive_bdf12.py --case 3_bus
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_adaptive_bdf12.py --case ieee9
PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_adaptive_bdf12.py --order 5 --case ieee9
```

Use `RmsOptions(integration_method=DynamicIntegrationMethod.DaeAdaptiveBdf12)`
for the BDF1--2 solver, or `DynamicIntegrationMethod.DaeAdaptiveBdf15`
for variable-order BDF1--5. `bdf_absolute_tolerance` and `bdf_relative_tolerance`
scale both its step error estimate and weighted Newton correction test;
`tolerance` controls the initial algebraic projection. The first step compares one full BDF1 step with
two half steps. Later BDF2 steps compare one full BDF2 step with two half
BDF2 steps and conservatively scale their difference. This is a prototype
error estimator, not IDA's complete variable-order error-control method.

The BDF1--5 solver uses step doubling only when it has insufficient history
for a predictor (the first step and the first step after an event). It stores
seven accepted time/value samples, computes variable-step BDF coefficients,
and predicts with a polynomial through accepted values. Its current-step
error test uses IDA's variable-step predictor-corrector multiplier and a
weighted RMS norm over differential and algebraic variables. Startup raises
the order after enough accepted history is available. Later order changes
compare neighboring-order divided-difference estimates after a run of equal
steps; order five can also be reduced. Accepted steps choose a doubled,
unchanged, or reduced next step from the estimated error, while rejected steps
reduce the step and eventually reset to order one. Internal accepted steps may
cross requested output times; the solver interpolates those values from its
accepted history. Event boundaries clear that history and restart at order
one. The history representation and nonlinear solve still differ from IDA.

For systems with at least 512 variables, the BDF nonlinear solve reuses a
sparse Jacobian factorization while its BDF derivative coefficient stays
within 3/5 to 5/3 of the cached value. A failed solve retries from its
predictor with a freshly assembled Jacobian. A reused Jacobian also requires
the corrected DAE residual to satisfy the configured Newton tolerance before
acceptance. An event clears the cache. Smaller systems assemble a fresh
Jacobian, since residual checks and retries outweighed the assembly savings
in the measured small-grid cases. IEEE 9 also failed during a two-second run
with reuse enabled and completed with fresh Jacobians.

The sweep checks 45 combinations of analytic solution, stiffness, output
spacing up to 0.01 s, and requested tolerance, including a discontinuous event at 0.37 s.
Steps ending at an event use the pre-event equations; the event is applied
after accepting that boundary state. Requested tolerances control estimated
local error, so they do not bound accumulated error at the final time.

The calibration script starts each one-step solve from exact history and
compares estimated and actual local error across orders 1--5, step ratios,
steps of 0.001--0.01 s, and five analytic models. The predictor-corrector
estimate is conservative in most of these one-step cases, but it is not a
rigorous upper bound on accumulated error.
