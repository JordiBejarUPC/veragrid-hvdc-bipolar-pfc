# Limited-state anti-windup implementation

## Change

`dgs_to_blocks.py` now recognizes `limstate(x, lower, upper)` and
`limstate_const(x, lower, upper)` as constraints on a declared integral state.
Previously both were treated as `lim`, clipping only the value used by the
output expression. The underlying differential state could continue winding up.

For each limited state, the importer introduces one algebraic reaction `r`:

    x' = f(x, inputs) - r
    x = clip(x + r, lower, upper)

In the interior, r=0. At the upper limit r is nonnegative and cancels outward
integration; at the lower limit it is nonpositive. Inward drive releases the
state immediately. This normal-cone formulation makes the actual integral
state bounded, including when an implicit time step crosses a limit. It adds
no tracking time constant and requires no solver-specific post-step clamping.
The output expression remains clipped as declared by the source model.

Each state gets one reaction even if limstate is used repeatedly. Non-state
arguments, contradictory literal bounds and conflicting constraints are
rejected. The `_const` form retains the importer's parameter-only bound rule.
The separate `picontrol` implementation was not changed.

## Validation

The established parser/RMS gate passed:

    python -m pytest -q src/tests/FileFormats/PowerFactory \
      src/tests/RMS/test_dgs_native_initialization.py src/tests/RMS/test_dgs_v2_runtime.py
    473 passed, 4 skipped in 71.95 s

That collection preceded addition of the new focused test file. Separately:

    python -m pytest -q src/tests/FileFormats/PowerFactory/test_dgs_limstate_runtime.py
    10 passed in 6.65 s

The new tests execute actual RMS Backward Euler integration of an imported
bounded-integrator block, for both function spellings and both directions.
They cover starting in the interior and at each bound, crossing the 0.095
bound between nominal 0.01-second steps, prolonged saturation, and immediate
release on input reversal. Expression arguments that are not states are rejected.
`git diff --check` passed. No unified 483-test run is claimed.

The native fault experiment uses the corrected topology-first setup and direct
switch measurement, with exact startup flow guesses. No manual meter correction
is used. Both baseline and disturbed simulations initialize, converge, remain
finite and reach 1 s at 1 ms and 0.5 ms steps.

| Quantity | PowerFactory | Before state fix | Fixed, 1 ms | Fixed, 0.5 ms |
|---|---:|---:|---:|---:|
| Generator Q at 1 s (Mvar) | 3.057932 | 3.995706 | 3.060834 | 3.060018 |
| Integral state at 0.199 s, 1 ms runs | 0.450000 | 0.527726 | 0.450000 | — |

The fixed 1 ms response Q RMSE is 0.019484 Mvar and maximum response error
is 0.072091 Mvar. At 0.5 ms these become 0.015468 and 0.054501 Mvar.
These metrics exclude exact event-boundary samples as documented in the
comparison protocol. The remaining differences include the previously recorded
static operating-point offset and time-discretization effects; their complete
allocation has not been established. Full waveform equivalence is not claimed.

![Limited-state comparison](limstate_fixed_comparison.png)

Traces and metrics are in `limstate_fixed/`. Native internal traces and the
exact source DGS remain in `internal_native/`. Reproduce with the project's
Python environment, `PYTHONPATH=src` and the normal Numba cache configuration:

```sh
python trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/internal_native \
  --output trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/limstate_fixed \
  --case voltage_dip --step .001 --seed-ideal-switch-flows
python trunk/power_factory_validation/dgs_contract_variants/plot_genstat_diagnosis.py \
  trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110 --limstate-fixed
```

Replace `.001` by `.0005` to reproduce the refinement run. The plot shows the
1 ms results. Other time integrators and moving bounds were not separately
validated in this change; the formulation is expressed in the model DAE rather
than a particular integration routine.
