# On-demand limiter regimes

Run from the repository root using an environment with NumPy:

```bash
.venv/bin/python trunk/limiter_regime_example/limiter_regimes.py
```

This is an isolated numerical prototype; it does not change the RMS engine.

The equilibrium is `x=0, z=0` in a two-state, six-algebraic-variable DAE:

```text
xdot = D x + B z - (x.T x) x
0    = z - max(0, C x)
D    = [[-0.4, -1], [1, -0.4]]
B    = -0.04 C.T
C[i] = [cos(i pi/6), sin(i pi/6)], i=0,...,5
```

All six lower output limiters are at their boundary. There are 64 formal
branch assignments, but six distinct lines through the origin give only 12
sectors with nonzero interior. This geometry is specific to this example;
it does not remove the exponential worst case in larger state spaces.

At each Runge–Kutta stage the linearized simulation selects the branches from
`C x`. For each newly encountered signature it constructs the branch DAE
Jacobians and computes `A = Fx - Fz solve(Gz, Gx)`. Matrices are cached in fixed
storage with a budget of 16. The output prints each encountered signature,
spectrum, and validity inequalities. `F` means free and `S` means saturated.
At an exact tie the saturated branch is selected deterministically; adjacent
branches produce the same vector field on that surface for this model.

The original nonlinear trajectory solves `z=max(0,Cx)` directly, independently
of the matrix cache. The script compares full trajectories for 24 initial
directions at amplitudes 0.01 and 0.001 over eight seconds. The normalized error
should decrease by approximately 100 because the omitted term is cubic. An
assertion checks this convergence with a margin. A second run with a budget of
one checks that reaching another regime stops exploration and explicitly
reports incomplete coverage rather than reusing an invalid matrix.

The sampled runs discover regimes rather than enumerate or formally prove
feasibility of all assignments. RK4 does not locate switching events exactly;
reduce the step to check numerical resolution. The comparison is particularly
clean here because the omitted cubic term is radial. No files or plots are
written by the example.

This prototype handles fixed-bound output limiters only. Its algebraic equations
have no feedback into limiter inputs, so branch selection is explicit. General
DAEs need a branch-consistency solve and branch-specific reduced switching
normals. Limited integrators need their own blocked/releasing state equations.
Stable branch eigenvalues and successful perturbation samples alone are not a
certificate of switching-system stability.

## Numerical screening with the production SSA driver

```bash
.venv/bin/python trunk/limiter_regime_example/ssa_kink_probe.py
```

`ssa_kink_probe.py` builds a two-bus AC network with a Thevenin source and a
custom two-state controller. It constructs and runs
`SmallSignalStabilityRmsDriver` at assessment time zero. The controller has three
lower output limits with implicit algebraic feedback:

```text
u_i = cos(i pi/3) x + sin(i pi/3) y + 0.2 (Vm - 1) - 0.15 z_i
z_i = max(0, u_i), i=0,1,2
P = 0
Q = 0.05 sum(z_i)
xdot = -0.4 x - y - 0.04 sum(cos(i pi/3) z_i)
ydot = x - 0.4 y - 0.04 sum(sin(i pi/3) z_i)
```

Terminal voltage depends on injected reactive power through the network, so
limiter inputs cannot be selected from differential states alone. The zero
controller state with unit voltage is an exact boundary equilibrium.

The screening algorithm needs no limiter metadata:

1. Pick a differential direction, here one of 12 planar angles.
2. Perturb the states by positive and negative epsilon.
3. Hold those states fixed and solve the nonlinear algebraic equations using
   `project_initial_algebraic_state`. Reject failed projections.
4. Obtain each physical-coordinate state matrix using the production
   `compute_state_matrix`, which evaluates the compiled DAE Jacobians and
   eliminates the algebraics. The nonlinear equations select their own branches
   at the consistent perturbed points.
5. Compare the Frobenius norm of `A(+epsilon) - A(-epsilon)` for epsilon equal
   to 1e-3, 1e-4, and 1e-5. Flag a candidate if the finest difference exceeds a
   relative/absolute floor and remains above half the preceding difference.

This implements a scale-aware version of comparing the Jacobian at the
assessment point with nearby Jacobians. Two-sided comparisons avoid depending
on the arbitrary derivative convention exactly at the boundary. Smooth
nonlinearity normally gives shrinking differences; a derivative jump plateaus.
The script prints the jump sequence and both nearby spectra for candidates.
These are nearby linearizations, not exact branch matrices at the equilibrium.

The end-to-end checks require detection in the limited model and zero detections
in a smooth negative control built with the same AC network and each limiter
replaced by its input. No production engine files are modified.

This is a numerical screen, not a complete branch finder or stability proof.
The example's directions require two states; general use would require scaled
coordinate, modal, or sampled directions. It can miss narrow sectors, tangential
directions, kinks hidden by algebraic reduction, and switches below numerical
resolution. It neither identifies individual limiters nor labels every active
set. Projection tolerances, variable scales, and epsilon values need adjustment
for a particular grid. The model here has a unique local algebraic solution;
in a general DAE a projection can converge to a different algebraic root.
