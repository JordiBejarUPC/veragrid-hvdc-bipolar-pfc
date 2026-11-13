# ElmSym native-export validation — 10 November 2026

## Isolation and scope

Worktree: `/home/pablo/.codex/worktrees/dgs-elmsym-validation/VeraGrid`.
Branch: `codex/dgs-elmsym-validation`, based on committed parser revision
`afea15ddab`. The fix and new validation assets remain uncommitted. The user's
main checkout and earlier DGS worktree were not edited.

Seven existing native PowerFactory exports were run through fresh DGS import,
load flow, explicit initialization and 0.5 seconds of RMS simulation. Each case
has three active synchronous machines. Each run starts from a new import; no
result is padded after a failure. The four scenarios are:

- No-event baseline.
- G2 mechanical input `pt` increased by 0.01 pu at 0.1 s.
- G2 AVR voltage reference `usetp` increased by 0.01 pu at 0.1 s; cases without
  an AVR instead receive +0.01 pu on their held field-voltage input `ve`.
- Balanced reactive fault shunt at Bus 8: b=-2 pu on the circuit base from
  0.1 to 0.15 s. This corpus has no native power meters. The harness rejects
  this fault construction when such meters exist, avoiding the earlier
  post-binding switch-meter ambiguity.

The pu mechanical input uses the imported machine's own native contract; it
is not a 0.01 MW step. Actual initialized and final event values are recorded
for every run. Solver: Backward Euler, h=1 ms, tolerance 1e-8, max_iter=100.

## Results

| Native export | Total runtime states | Baseline | Mechanical | Excitation/reference | Cleared fault |
|---|---:|---|---|---|---|
| nine_bus_classical | 17 | Pass | Pass | Pass | Pass |
| nine_bus_standard | 17 | Pass | Pass | Pass | Pass |
| nine_bus_load_flow | 17 | Pass | Pass | Pass | Pass |
| nine_bus_avr_amplidyne | 21 | Pass | Pass | Pass | Pass |
| nine_bus_avr_mag_a | 21 | Pass | Pass | Pass | **Fail at 0.101 s** |
| nine_bus_avr_scpt | 21 | Pass | Pass | Pass | Pass |
| nine_bus_avr_pss | 26 | Pass | Pass | Pass | **Fail at 0.101 s** |

Before the fix: **16/28 pass** (including a bounded timeout on the SCPT
mechanical case). After the fix: **26/28 pass**. Failed steps are omitted, so
the two fault traces end at the last accepted time, 0.1 s. Halving h to 0.5 ms
does not make either remaining fault case converge.

All seven no-event baselines hold the recorded P/Q/voltage/speed/angle values
for the full 0.5 s. All completed disturbances produce nonzero responses.
Every corrected run has zero overlap between the compiled unknown and
held-parameter UID maps.

The additional `nine_bus_excitation_comparison.dgs` fixture is excluded from
runtime claims: its native manifest records load-flow failure because no grid
or system stage was active. `startup.json` records this negative case alongside
the seven valid startup runs.


These are **VeraGrid trajectories from native DGS exports**, not a cross-tool
PowerFactory/VeraGrid overlay. The field-voltage and AVR-reference steps act on
different ports; their traces are not a same-input controller-gain comparison.

## Fixed defect: held AVR inputs also registered as unknowns

The graphical native frame retained `voel` and `vuel` as algebraic declarations
while a nested AVR held those exact UIDs as zero-valued event parameters. These
inputs had no defining runtime equations. In the AVR/PSS case, the compiled
system had 214 equations and 216 unknown declarations, with both inputs present
in `uid2idx_vars` and `uid2idx_event_params`.

The chain of consequences is concrete:

1. Runtime parameter registration maps each UID to `vprms[...]`.
2. The residual `o12 - vuel - voel` therefore reads the held zero parameters.
3. Symbolic differentiation still sees `vuel` and `voel` in the unknown list.
4. Newton tries to correct those unused unknown slots instead of enforcing
   the intended constraint through the real controller variables.
5. Updating those slots cannot change the residual's held parameter values.
6. Equilibrium passes because the residual is initially zero. A disturbance
   exposes the inconsistent residual/Jacobian storage contract.

A separately recorded dense, rank-revealing diagnostic solved each linear
correction to about 1e-15 but still failed the nonlinear loop. That ruled out
LSQR accuracy as the explanation for this ownership failure. The before-fix
results remain in `solver_diagnostic/`; rerunning its script on the fixed code
naturally no longer reproduces the original duplicate declarations.

`_reconcile_native_signal_storage()` in `dgs_native_model_workflow.py` now runs
after the equipment and controller hierarchy has been fully connected:

- If a state or defining algebraic equation produces a UID, remove any held
  receiving-input declaration and preserve its value as initialization-only.
- For parameter-owned UIDs without a runtime producer, remove redundant
  algebraic declarations from the graphical frame.
- Keep the held parameter and its initialization value.

This removes the two fake Newton columns; the AVR/PSS system becomes 214×214.
No solver tolerances, equation gains, controller limits or physical machine
parameters were changed. The fix is independent of `voel`/`vuel` spelling.

## Remaining fault failures: global Newton damping

`fault_solver_probe/corrections.json` records the original production Newton
corrections after the ownership fix, without altering solver behavior. In the
AVR/PSS fault case all 100 corrections hit the global cap. The first correction
has magnitude **559.568889** on the internal `K/(1+sT)__dx` controller derivative.

The solver divides the **whole correction vector** by its largest component
when that magnitude exceeds one. Therefore a large derivative correction also
shrinks corrections to ordinary network voltages and shunt power. The remaining
fault-shunt equation residual is about 1.705 pu when the iteration budget is
exhausted. At 0.5 ms it still fails, with residual about 1.700 pu. Mag-A shows
the same fault-shunt residual pattern (about 1.698 pu at 0.5 ms).

This identifies the damping mechanism encountered by the failing test; it does
not establish a validated replacement damping strategy or rule out later
issues. A general remedy should respect variable scales or use a residual-based
acceptance strategy. Disabling the guard or increasing iteration limits is not
part of this patch. Production solver code is unchanged in this worktree.

## Coverage limits and native availability

The real imported machine equations include a five-state salient machine and
two six-state round-rotor machines. AVR and PSS variants add the states shown
above. The filename `classical` is the original study-case label; **this does
not demonstrate a native two-state classical model-order toggle**.

All seven exports have saturation disabled and the same exported speed mode.
They contain no active governor variant. Fresh native saturation, speed-mode,
model-order and governor toggle exports are still needed; changing a DGS row
locally would not constitute a verified native export. Existing independent
machine saturation/transient tests were run, but those do not fill this native
coverage gap.

PowerFactory API job `8946e174ac3f4b48b3c66a0d6f974ac7` failed at
`GetApplicationExt()` with exit error 4002, before selecting a project. No new
native runs or exports were obtained. Existing native manifests are provenance
only: three valid cases have recorded historical native LF/init success; the
other four native export manifests do not certify initialization. Fresh
PowerFactory trajectory parity remains pending.

## Regression checks

Seven new regressions cover held-input ownership in four AVR exports and
actual disturbed completion for AVR/PSS mechanical power, Mag-A reference,
and SCPT cleared fault. Command, from this worktree with the existing project
Python and `NUMBA_CACHE_DIR=/tmp/veragrid-elmsym-numba PYTHONPATH=src`:

```sh
python -m pytest -q \
  src/tests/RMS/test_dgs_elmsym_disturbances.py \
  src/tests/RMS/test_native_saturated_salient_machine.py \
  src/tests/RMS/test_native_transient_machine.py \
  src/tests/RMS/test_native_power_law_machine.py \
  src/tests/RMS/test_dgs_native_initialization.py \
  src/tests/FileFormats/PowerFactory
```

**513 passed, 4 skipped** in 89.03 s. Exact output: `regression.log`.
`git diff --check` is clean.

## Reproduction and evidence

- `validate_elmsym.py`: bounded workers, canonical port selection, source hashes,
  ownership checks, real event values and full/truncated CSV traces.
- `runs/`: before-fix results. `fixed_runs/`: after-fix results and the two
  0.5 ms fault sensitivity runs.
- `startup.json`: import, LF, equilibrium and first-step audit.
- `summary.json`: before/after counts and scenario matrix.
- `probe_rectangular_solver.py`: isolated pre-fix linear-correction diagnostic.
- `probe_fault_corrections.py`: production correction recorder, no behavior changes.
- `summarize.py`: renders the plot from saved traces and rebuilds summary.

Run the matrix and render from the repository root:

```sh
python trunk/power_factory_validation/elmsym_validation_20261110/validate_elmsym.py \
  --output trunk/power_factory_validation/elmsym_validation_20261110/fixed_runs
python trunk/power_factory_validation/elmsym_validation_20261110/summarize.py
```
