# New built-in PowerFactory SVC benchmark — 13 November 2026

This work uses a new native **ElmSvs static var compensator** in a synthetic two-bus grid. It does not use the private NIDEC BESS, its controller equations, or another person's project model. The electrical scaffold is copied from the earlier synthetic fixture; its asynchronous machine is removed and a new built-in SVC object is created.

The separate worktree is `/home/pablo/.codex/worktrees/dgs-unused-native-model/VeraGrid`, created for this task from `e3e1087db2fb219b15059614ba41bb054696d54c`. The SVC fixes and regression tests are isolated in this worktree. All native fixtures and comparison evidence remain under this `trunk/` directory.

## Native model and coverage

PowerFactory 24.0.2.0, native ASCII DGS 7.0. A 110 kV ideal voltage source at 0.97 pu feeds the SVC through a finite line. The SVC has a 20 MVAr reactor, one -20 MVAr capacitor step, and selected actual reactor output of 15 MVAr. Cases vary:

| Export | Native selection |
| --- | --- |
| `svc_ctrl_0.dgs` | No control: hold actual reactor/capacitor values |
| `svc_ctrl_1.dgs` | Local voltage control, 0.975 pu |
| `svc_ctrl_2.dgs` | Reactive-power control, -5 MVAr in native consumption convention |
| `svc_droop.dgs` | Voltage droop, 40 MVAr rating and 3% droop |
| `svc_bus_target.dgs` | Use bus target voltage, 0.978 pu |
| `svc_fixed_cap.dgs` | Additional mechanically switched -3 MVAr capacitor |
| `svc_astable.dgs` | A-stable integration selected with otherwise uncontrolled settings |

These are control-menu/initial-operating-point variants. With no external RMS controller connected, the native RMS susceptance is held at its initialized value; reactive output follows voltage squared during the disturbance. They do not cover the alternative dynamic `bsvs` versus `gatea`/`nncap` input contracts, unbalanced phase control, or a WECC SVC controller. The A-stable selection survives export, but this algebraic fixture does not validate integration of dynamic SVC control states.

Native simulation duration is 0.4 s with a 1 ms nominal step. A three-phase terminal fault of 50 ohms reactance is applied at 0.1 s and cleared at 0.2 s. Every case also has a separate no-event baseline.

## Result after the fixes

**All seven contracts now retain the native operating point and match the baseline and fault trajectories.** Each passes production parsing, power flow, RMS initialization and the full 0.4 s simulation. All native load-flow, initialization, simulation and export return codes are zero.

| Case | Initial injected Q, VeraGrid (MVAr) | Maximum fault Q error (MVAr) | Maximum fault voltage error (pu) |
| --- | ---: | ---: | ---: |
| No control | 4.743622 | 4.69e-7 | 2.90e-8 |
| Voltage control | 5.898902 | 5.32e-6 | 2.40e-8 |
| Reactive-power control | 5.000000 | 4.73e-7 | 2.89e-8 |
| Droop | 3.125648 | 2.99e-6 | 2.60e-8 |
| Bus target | 9.467430 | 5.08e-5 | 1.42e-8 |
| Fixed capacitor | 7.627726 | 6.41e-7 | 2.91e-8 |
| A-stable selection | 4.743622 | 6.56e-7 | 2.90e-8 |

Across both baseline and fault runs, maximum reactive-power error is **0.00005082 MVAr** and maximum voltage error is **2.912e-8 pu**. `metrics.json` contains every measured error. `trajectory_comparison.png` plots representative cases. Native `m:Q:bus1` is converted from consumption to injection convention before comparison; no signal offsets or arbitrary scaling are applied. The fault is effective: voltage falls to about 0.81 pu.

The former failures are preserved under `before_fix/`, including the original plots and CSV traces. Previously six cases lost their SVC output in RMS, and droop retained an incorrect output. The earlier droop reference used PowerFactory's default calculation tolerances. Rerunning that native case with `ComLdf.errlf=ComLdf.erreq=1e-10` resolved the remaining 0.0045 MVAr discrepancy. Its original reference remains under `before_fix/native_droop/`; the refined native DGS, CSV and manifest are retained with API job provenance. Native electrical DGS rows did not change in that refinement; its header date/project-copy label changed.

## What changed and why

1. **Map native control objectives using existing devices.** In `src/VeraGridEngine/IO/dgs/dgs_to_veragrid.py`, `i_ctrl=0` uses a fixed `Shunt`, `i_ctrl=1` uses a voltage-controlled or Q–V-droop `ControllableShunt`, and `i_ctrl=2` uses `StaticGenerator(P=0, Q=-qsetp)`. Native consumption signs are converted to injected-Q/susceptance signs, including the fixed capacitor offset. Voltage-control routes resolve the controlled node and optional bus voltage target.
2. **Keep generic compilation unchanged.** There is no new `ControllableShunt.Qset`, compiled qset vector, or constant-Q extension to the generic shunt solver. `Devices/Injections/controllable_shunt.py`, `Compilers/circuit_to_data.py`, and `NumericalMethods/shunt_droop.py` match the base revision. The DGS importer initializes ordinary voltage-controlled shunts with zero fixed B so the starting susceptance is not counted again alongside the solved voltage-controller output.
3. **Recover continuous-shunt Q inside RMS.** `power_flow_worker.py` matches the base revision. RMS compiles the existing fixed-injection decomposition and reuses the generic reactive-power allocator to share the missing bus residual among voltage-controlled shunts, generators and batteries. Only affected RMS operating points change; power-flow results are not mutated. Initially stamped shunt B is retained as the base contribution. Allocation recovers the solved balance without enforcing a new set of limits after power flow.
4. **Retain the RMS susceptance law.** All three DGS SVC host types reuse the existing constant-admittance power template: initialized P/Q and voltage retain the solved susceptance through the fault. This does not fabricate voltage-regulator dynamics; imported controller templates can replace the fallback.

`DataStructures/shunt_data.py` has comment-only TODOs to expose continuous-control solved Q through power-flow `shunt_q` and support constant-Q shunts with voltage-dependent susceptibility bounds. No fields or compiler behavior were added.

**TODO at the DGS static-grid connection:** enforce native SVC susceptance bounds `Bmin*|V|² <= Q <= Bmax*|V|²` for the constant-Q static-generator host. The current mapping preserves the requested Q but does not enforce those voltage-dependent bounds. The retained native constant-Q fixture operates within its capability range.
No dependencies were added. No private BESS model was used. The scope remains the seven balanced standalone SVC contracts listed above; external `bsvs` or firing-angle controllers and unbalanced SVC control are not validated by this set.

## Regression evidence

Commands run from this worktree with its existing environment after the mapping revision:

```bash
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python -m pytest -q src/tests/RMS/test_rms_continuous_shunt_operating_point.py src/tests/PowerFlow/test_shunt_qv_droop.py src/tests/RMS/test_rms_terminal_power_assembly.py trunk/power_factory_validation/native_svc_parity_20261113/test_svc_native_parity.py -k 'shunt or generator_and_voltage or native_svc'
# See rms_recovery_tests.log for the separately executed native, regression and initial-B runs.
```

This includes native constant-Q import/save/reload and full fault comparisons for all seven exports. Earlier test logs describe the superseded Qset implementation; the subsequent RMS-only results are recorded in `rms_recovery_tests.log`.

The seven native parity regressions assert full fault-run completion, finite results, native input hashes, Q error below 0.001 MVAr and voltage error below 1e-6 pu away from event boundaries. These are workflow assertions, not implementation-shape tests. Final baseline and fault reports each contain seven completed runs.

## Export-profile check

The first native attempt used duplicate `ElmSvs` monitor definitions. PowerFactory used the first and omitted the selected control fields. Those inputs were rejected as contract fixtures and regenerated with one complete monitor. `failed_attempts/duplicate_profile.json` preserves the warning evidence. The retained `native/` files have distinct hashes and include all selected fields. `compare_svc.py` checks their hashes and the actual DGS row values for `i_ctrl`, `i_droop`, `uset_mode`, `iAstabint` and `nfixcap` before comparing trajectories.

## Files and reproduction

- `native/`: exact native DGS bytes, baseline/fault CSV traces and manifest.
- `discovery.json`: native attribute names, units, descriptions and initial fixture check.
- `export_native.py`: native collection script for the dedicated project and export profile.
- `validate_svc.py`: production import → power flow → explicit initialization → backward Euler. Faults are normal physical shunts and RMS events; no monkeypatching.
- `run_validation.py`: source-directory launcher, with no environment-variable overrides.
- `veragrid_baseline/` and `veragrid_fault/`: local traces, source hashes, diagnostics and completion flags.
- `compare_svc.py`: physical sign conversion, selector verification, plots and metrics. Native duplicate event timestamps retain the final post-event sample. Error metrics exclude 2 ms around event boundaries and use only common recorded time coverage.
- `PROVENANCE.json`: native API job IDs and checkout revision.
- `regression_tests.log` and `native_parity_tests.log`: recorded passing test output.
- `before_fix/`: preserved failing trajectories and original droop reference.

From this worktree's repository root, use the existing Python environment:

```bash
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python trunk/power_factory_validation/native_svc_parity_20261113/run_validation.py trunk/power_factory_validation/native_svc_parity_20261113/native trunk/power_factory_validation/native_svc_parity_20261113/veragrid_baseline simulate
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python trunk/power_factory_validation/native_svc_parity_20261113/run_validation.py trunk/power_factory_validation/native_svc_parity_20261113/native trunk/power_factory_validation/native_svc_parity_20261113/veragrid_fault simulate fault
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python trunk/power_factory_validation/native_svc_parity_20261113/compare_svc.py
```

The native collector requires the dedicated synthetic fixture and export definitions already created on VM100. The native source project is `VeraGrid Unused SVC Contracts 20261113`; the manifest records the actual copied project name. No native `.dgs` file was text-edited.
