> Historical results from the broader implementation, before the architectural constraint was applied. These are not current support claims. See README.md for current scope.

> **Current implementation scope (updated at the user’s request):** standard, three-phase, unsaturated **single cage without current displacement**. Native `pt`, `xmdm`, speed-feedback and zero-initialized `rradd` control connections remain supported. No changes to device classes, numerical data structures or the compiler are retained. The existing scalar Rs/Xs/Xm/Rr/Xr power-flow path is used. Multi-loop, saturation and fixed-slip variable-resistance implementation has been removed; the exports and earlier comparisons below are historical research evidence, not current support claims. See [TODO.md](TODO.md).

Current reduced-scope regression run: **40 passed**, with the existing Numba cache warning. See `single_cage_regressions.log`. Includes native generator/motor fault responses, single-cage mechanical/resistance controller connections, explicit rejection of deferred rotor/saturation selections, existing ABC tests and native workflow tests.

# Native ElmAsm physics and controller validation — 13 November 2026

## Supported and compared

The isolated `dgs-elmasm-parity` checkout implements standard balanced three-phase asynchronous generators and motors, plus single-cage fixed-slip variable-resistance machines from DGS parsing through power flow, explicit initialization and RMS simulation:

- Single cage, single cage with current displacement, double cage, and double cage with current displacement: one, two, two and three physical rotor loops respectively.
- Unsaturated, quadratic and exponential main-flux laws, shared between the power-flow circuit and RMS equations.
- Native `ElmComp` / `BlkSlot` / `BlkSig` / `ElmDsl` command and speed-feedback wiring through the existing dynamic connection map. Generator `pt` and motor `xmdm` are separate mechanical contracts.
- Native `rradd` commands act through the common rotor return path, across all four standard rotor configurations. Single-cage variable-resistance machines initialize their nonzero resistance from the prescribed load-flow slip.
- Persisted rotor matrices and saturation parameters survive ordinary `.veragrid` save/reopen.
- Unsupported dynamics receive an explicit diagnostic instead of a generic synchronous-machine model. Extended circuits are explicitly rejected by the ABC power-flow formulation until their sequence response is implemented.

These are synthetic dedicated two-bus fixtures. No private BESS model is included. Private BESS files remain under `trunk` in the primary checkout.

## Corrected native selector interpretation

`i_cage` and `i_cdisp` are **two boolean selectors**. Earlier exploratory exports assigned `i_cage=2` and `3`; PowerFactory accepted those integers but their traces duplicated the nonzero/double-cage branch. They are not additional physical cage selections. The earlier 92-file selector corpus must not be counted as 92 distinct implemented physical contracts. Its raw inputs have not been rewritten.

`boolean_options/native/` contains the corrected 24-case Cartesian matrix: two orientations × two cage selections × two current-displacement selections × three saturation selections. The source collection job is `b4e0c75eb0424a88ba903fb96bcef008`; hashes, native calculation return codes and messages are retained in its manifest. The generator controller job is `863791fca3e64ebf8ed52b38a7ab621c`, retained under `controlled/native/`.

The older `native/` directory remains as historical evidence from job `7bf5998c0d124895b9fa2402855890be`. In particular, `asm_double_rotor.dgs` contains the invalid boolean probe `i_cage=2`; it is now a rejection fixture, not a supported model.

## Equations and initialization

All electrical quantities below use the machine MVA base. Stator current is motor oriented; mapped terminal P/Q are network injections. With real reciprocal rotor matrices R and L, all-ones vector 1, main flux ψm and rotor flux vector ψr:

```
ir = inverse(L) (ψr − 1 ψm)
Vs = Rs is + j (Xs is + ψm)
ψm = Xm_sat (is + sum(ir))
dψr/dt = −ωn (R + rradd 1 1ᵀ) ir − j ωn (1 − speed) ψr
Te = ψm_real is_imag − ψm_imag is_real
dspeed/dt = (Te − Tshaft) / M
M = (J + Jme gratio²) (ωn / pole_pairs)² / Sn_VA
```

Main-flux saturation sets `Xm_sat = Xm / (1 + S(|ψm|))`. ElmAsm's exponential SG normalization differs from the synchronous-machine helper: its exponent is `log(SG12/SG10) / log(1.2)`.

The generator uses `Tshaft = −pt (Pgn/Sn) / speed`; external motor torque uses `xmdm Pgn/(nominal_speed Sn)`. A standalone motor retains its native exported speed exponent. A cabled command is initialized but is not also held as an independent parameter. The canonical producer owns runtime storage for each wired command/feedback signal.

Initial stator current and main flux come from solved network P/Q/V. Rotor slip and every loop flux are recovered from the steady rotor equations. Three-loop initialization uses scalar Newton intermediates on the well-conditioned imaginary equation; the first Cardano implementation suffered cancellation and produced an approximately 0.56 MW initial error despite solver convergence. The corrected unsaturated three-loop initial error is approximately 0.000019 MW. This failure is why convergence alone is not treated as physical validation.

## Native comparisons

The 24 corrected native cases and their imported counterparts all complete power flow, initialization and a 0.4 s RMS fault run. The three-phase inductive fault is 50 ohms at the machine bus, applied at 0.1 s and cleared at 0.2 s. Native sampling is nominally 1 ms; VeraGrid backward Euler uses 0.125 ms and tolerance 1e-8. Native motor P/Q are negated to normalize consumption to network injection.

Maximum absolute errors across the 24 cases, excluding 2 ms neighborhoods around event discontinuities:

| Signal | Maximum error |
| --- | ---: |
| Active power | 0.10037 MW |
| Reactive power | 0.03933 MVAr |
| Voltage | 0.00003113 pu |

`boolean_options/fault_eighth/` retains local traces, diagnostics and per-case metrics. `boolean_options/generator.png` and `motor.png` overlay every native and local selection. `validate.py`, `compare.py` and `plot_comparison.py` reproduce the local evidence; `export_native.py` records the native references on dedicated project copies.

The generator controller steps its DSL reference by 0.01 pu at 0.1 s. Native command and feedback are verified samplewise: machine `pt` equals controller output, and machine speed equals controller input. Local maximum errors are 0.005538 MW, 0.0006383 MVAr, 1.268e-7 pu voltage, and 3.991e-5 pu speed/command. Evidence is under `controlled/`.

Earlier one-cage step refinement is retained in `fault_1ms/`, `fault_quarter/`, `fault_eighth/`, and the original comparison plot. The generator active-power error decreased from 0.4674 MW at 1 ms to 0.1693 at 0.25 ms and 0.1004 at 0.125 ms. This supports an integration-damping contribution; it does not establish exact continuous-time equivalence or independently refine the native integrator.

The motor controller uses the separate `xmdm` input and native speed feedback. Its native cables also match samplewise. `controlled_motor/native_1ms/` retains job `00155a2b6842456babf22f1cd0d0f1f2`; `controlled_motor/native/` refines the native step to 0.125 ms in job `41889f425b104b66b5979936589b08fd`. Against that finer native reference, reducing VeraGrid's step from 0.125 ms to 0.03125 ms reduces maximum P error from 0.05650 MW to 0.01793 MW and speed error from 0.0003620 to 0.0001144 pu. The finer Q/voltage errors are 0.00034794 MVAr / 0.000001472 pu. Retained `metrics_refined_native.json` files identify this reference; the earlier `validation.json` files compare the same local traces to the original 1 ms native reference. These studies establish numerical step sensitivity rather than exact trajectory equality.

## Added resistance contracts

`controlled_resistance/` retains eight standard-machine resistance-controller cases: both orientations × all four rotor circuits, native job `7877d74afbcc48158d112930f817749b`. A DSL command steps `rradd` from 0 to 0.005 pu at 0.1 s through actual `ElmComp` cables. Native machine/controller resistance signals and speed feedback agree samplewise. Native step is 0.125 ms; VeraGrid uses 0.03125 ms. Maximum local/native errors are 0.001866 MW, 0.0001940 MVAr, 1.606e-7 pu voltage, and 1.223e-5 pu speed; command error is zero. `comparison.png` overlays the eight cases. The rotor resistance increment is a common return path, `rradd * 1 * 1ᵀ`, not independent resistors in each loop.

`variable_resistance/` retains ten native `idfig=2` single-cage cases: generator and motor at 1%, 2% and 4% slip without saturation, plus both analytic saturation laws at 2%. `ElmAsm.slipset` is exported and parsed in percent. Only the fixed setting `iopt_slip=0` is implemented here. Native load flow, initialization and time simulation all return zero. The original native 1 ms collection is job `d06736b6700b44188bdfdac578392c40`, retained as `native_1ms/`; refined native 0.125 ms references are job `0bac05a6d65e4657951a8ad76a0365f5`, retained as `native/`.

For one cage, the solved current fixes `Rtotal/slip`. Thus the balanced load-flow Q law is unchanged; initialization uses

```
s0 = signed slipset / 100
rradd0 = Rr (s0 / s_natural − 1)
speed0 = 1 − s0
```

The rotor-current/flux seeds retain the same resistance/slip ratio. At 2%, native extra resistance is approximately 0.061655 pu for the generator and 0.061946 pu for the motor. This is an **initial load-flow slip selection**: rotor speed remains a differential state during RMS, while resistance is held or controlled by its actual signal producer. It does not force constant speed during the trajectory.

All ten cases complete the production parse → PF → initialization → 0.4 s fault workflow. Against the refined native reference, VeraGrid at 0.03125 ms has maximum errors approximately 0.01056 MW, 0.02041 MVAr and 1.776e-5 pu voltage. Exact per-case data is in `variable_resistance/fault_31us/metrics.json`.

The 4% cases initially exceeded the existing Q/voltage acceptance limits against the 1 ms native trace. Refining VeraGrid alone did not remove that discrepancy. Refining the native run too reduced it below the original limits; the final variable-resistance regression limits are actually tighter (0.02 MW, 0.025 MVAr, 2.5e-5 pu). `variable_resistance/comparison.png` shows both native resolutions and both local steps around fault clearing. Both native integration and trace interpolation change in this study; it does not isolate either effect completely or prove exact continuous-time equivalence. The original failed-resolution evidence remains in `fault_eighth/` and `native_1ms/`.

`controlled_variable_resistance/` adds generator and motor cases with actual `ElmComp` resistance and speed-feedback cables, native job `597e430bd63e4291b58156df9d32ce08`. Their nonzero initialized resistance is stepped upward by 0.005 pu. Both production imports initialize/converge; maximum P error is below 0.00056 MW and command error below 6e-15 pu. A saturated fixed-slip RMS model also survives `.veragrid` save/reopen and initializes with zero observed baseline state drift in the retained 0.01 s run.

`variable_resistance_probe/` retains machine-type discovery job `aea65acaf546420cab433ffd5ac863fe`. Its `idfig=1` exports are DFIG probes and remain explicitly unsupported; they are not counted as implemented cases.

## Regression evidence

Executed against the isolated checkout with the existing environment:

```
pytest -q src/tests/FileFormats/PowerFactory/test_dgs_asynchronous_native_trajectories.py src/tests/ThreePhasePowerFlow/test_3ph_asynchronous_generators.py src/tests/FileFormats/PowerFactory/test_dgs_native_model_workflow.py
```

**79 passed**, with one existing Numba sparse-kernel cache warning. The final run includes the 24 standard option fault trajectories, ten fixed-slip variable-resistance fault trajectories, twelve mechanical/resistance controller cases, invalid cage rejection, missing-inertia rejection, static and RMS persistence workflows, existing ABC induction cases, and native model assembly workflows. Full final output is retained as `historical_extended_regressions.log`. Earlier runs are retained as `regressions_initial_57.log`, `resistance_regressions.log` (66 passed before the fixed-slip matrix), and `controller_regressions.log`.


## Remaining contracts

This is not complete support for every ElmAsm option. Tabular saturation, DFIG, variable-resistance multiple-cage and other slip-setting contracts, converter-fed drives, single-phase/startup, slip-selected operating points, mechanical-input load-flow modes, PQ compensation, electrical controller ports, controlled parallel machines and unequal nominal voltage bases still require implementation and/or native parity validation. Extended multi-loop/saturated ABC sequence physics is also not implemented. The current controller comparison establishes the exported mechanical command and speed feedback graph; it does not establish arbitrary unsupported electrical ports.

Source changes remain isolated in the worktree and have not been merged into the user's working branch.
