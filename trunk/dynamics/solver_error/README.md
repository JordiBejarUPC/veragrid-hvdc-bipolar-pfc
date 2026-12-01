# Small timestep falsely accepted as steady state

Run from the repository root:

```sh
.venv/bin/python -m pytest trunk/dynamics/solver_error/reproduce_small_step.py -q
```

The original reproduction uses the production Backward Euler RMS integrator with
`x'=-x`, `z=t`, initially `x=1`, `z=0`, timestep `1e-4 s`, duration `0.01 s`, and
tolerances `1e-3` and `1e-10`. It checks every sample against `x_n=(1+h)^(-n)`
and `z_n=t_n`. Before the fix, the loose case reports convergence but ends near
`0.9991` instead of `0.990050329`; the tight control passes.

## Initial-condition flag

After the initial algebraic projection, the solver saves the raw equation vector
and starts an `initial_condition_unchanged` boolean. The flag is initially true
only if every raw equation, including unscaled differential rates, passes the
existing solver tolerance. This avoids treating an obvious initial transient as
equilibrium while permitting accepted initialization residuals such as `1e-9`.

The flag stays true only while the already computed timestep residual exactly
matches the residual expected at the saved initial condition. A single compiled
loop checks this without temporary arrays or separate state/derivative scans. Differential
residuals are compared against `-h_eff * initial_rate`, using the actual local
step size. Algebraic residuals are compared directly with their initial values.
The runtime parameter vector is not compared: it includes an advancing clock,
which need not change the equations. Inputs are detected through their effect
on the evaluated equations. External FMU adapters disable the shortcut because
their state is not fully represented in these numerical snapshots.

Once false, the flag stays false for the rest of that simulation call. A new
`simulate()` call creates a fresh flag and snapshots. There is no epsilon-based
noise envelope or inferred rate threshold.

While the flag is true, the usual absolute residual tolerance can accept the
unchanged initialized condition without any Newton correction. Once false, a
nonzero defect requires at least one correction on each local step. An exact
zero defect can still pass immediately. After corrections, the existing absolute
tolerance, confirming-correction and iteration-budget policies remain in force.

This policy deliberately trusts an unchanged initialized condition within the
configured tolerance. A real initial derivative smaller than that tolerance is
indistinguishable from accepted initialization error and may be held until the
condition changes. Exact comparison may conservatively disable the shortcut if
an external update changes equation evaluation numerically. Neither case is
hidden behind a separate heuristic threshold.

## Regression coverage

The reproduction command checks:

- Small-timestep decay with loose and tight tolerances.
- Accepted initialization noise followed by a sub-tolerance algebraic input step.
- An above-tolerance initial transient that must advance immediately.
- Unchanged `1e-9` and `1e-6` initial rates over repeated simulation calls, with
  no Jacobian evaluations or confirming corrections.
- The undisturbed four-machine Kundur grid at `h=1e-3, tol=1e-6` and
  `h=1e-4, tol=1e-3`, requiring an unchanged trajectory and no Newton work.

An earlier unconditional-first-correction version took two corrections per
Kundur timestep despite a zero differential residual and an algebraic residual
of approximately `8e-11`. The flag preserves the equilibrium shortcut.

The compiled matcher is shared by the RMS Backward Euler, implicit midpoint,
trapezoidal, and legacy Tensygrid Backward Euler implementations. Midpoint and
trapezoidal use the same `-h*f0` defect at an unchanged initial condition. Their
input updates evaluate the target endpoint while preserving scheduling at the
previous boundary. Trapezoidal keeps the previous endpoint slope under its
accepted inputs before applying target-time inputs. The legacy solver no longer
performs an unconditional diagnostic solve at the first timestep.

Adaptive BDF1/2 and BDF1/5 retain their existing relative/error-control policies;
they have no changes from this port. Explicit ODE solvers do not have a Newton
acceptance loop to modify.

Cross-integrator trajectory and solve-count checks are also available with:

```sh
.venv/bin/python -m pytest src/tests/RMS/test_rms_initial_condition_solvers.py -q
```

These check noisy equilibrium without factorization, genuine initial decay at
small timesteps, and delayed continuous inputs below the nonlinear tolerance.
The physical Kundur equilibrium test now covers Backward Euler, midpoint and
trapezoidal, each at two timestep/tolerance settings.
