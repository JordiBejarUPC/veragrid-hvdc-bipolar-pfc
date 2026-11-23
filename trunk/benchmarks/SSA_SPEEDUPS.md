# EMT SSA performance changes

The performance changes keep the physical equations and numerical tolerances
unchanged. Monomial derivatives are evaluated by a cached Numba CSC kernel;
Floquet Jacobians use the shared BDF assembler instead of dense sparse-slice
assignment; standard Arnoldi searches compute the requested candidates and
honor the configured Krylov dimension. Frequency-targeted searches retain
oversampling.

Numba preserves the previous 1e-12 zero-factor rule and disables fast-math.
The assembler retains its pattern checks and exact-zero cancellation fallback.
A smaller Krylov space may require more iterations for strongly clustered
spectra; callers can increase max_krylov_dim.

This repository reuses its existing JacobianAssembler. The public EMT SSA driver
now dispatches through build_emt_problem so the requested multilinear backend
actually uses the optimized evaluator.

Startup work also avoids compiling a large RHS vector solely for initial
values, snapshots final state/derivative vectors once, defers runtime-parameter
compilation until the graph is finalized, and defaults large runtime update
sweeps to generated Python. RuntimeParameterCompiler.compile(use_jit=True)
retains explicit JIT selection for long simulations that amortize startup.

Validation (23 November 2026):

* 57 tests passed across the new multilinear SSA tests, real EMT backend
  snapshots, and EMT parameter validation.
* 20 RMS assembler/workflow tests passed with access to the user-owned SQLite
  cache. In the filesystem sandbox, three workflows failed solely because that
  cache could not be opened; rerunning with cache access passed all 20.
* The existing trapezoidal ODE Floquet tangent test passed.

Commands:

```sh
/home/pablo/myenv/bin/python -m pytest -q \
  src/tests/EMT/test_multilinear_ssa_speedups.py \
  src/tests/EMT/test_real_emt_backend_snapshot.py \
  src/tests/EMT/test_emt_problem_parameter_validation.py
/home/pablo/myenv/bin/python -m pytest -q src/tests/RMS/test_rms_implicit_jacobian_assembler.py
/home/pablo/myenv/bin/python -m pytest -q src/tests/EMT/test_floquet_ode_tangent.py
```

Full IEEE39/IEEE118 timing improvements were measured in the TenSyGrid working
tree, not remeasured on this repository's different SSA implementation. This port
does not introduce TenSyGrid's optional consistent-tangent feature or change
machine/transformer physics. Large generated-Python runtime sweeps trade startup
latency against possible long-run throughput; explicit JIT remains available.
