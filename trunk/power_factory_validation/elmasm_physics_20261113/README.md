# Native ElmAsm validation — constrained implementation

Integrated into the original `devel_dynamics_rebuild` checkout from the tested `dgs-asm-constrained` worktree. Variable resistance is supported **only in RMS dynamics and its initialization**. This adapts the work to the user's requirement: **Generator properties, numerical data structures and the core circuit compiler remain unchanged.** The older `dgs-elmasm-parity` worktree is being edited separately.

## Current support

- Balanced, three-phase, unsaturated single-cage machines without current displacement, with AS electrical-power load-flow inputs, generator or motor orientation.
- Real native `ElmComp` / `BlkSlot` / `BlkSig` / `ElmDsl` connections for generator `pt`, motor `xmdm`, speed feedback and single-cage `rradd` resistance commands.
- Single-cage fixed-slip variable resistance: native `idfig=2`, `iopt_slip=0`, with explicitly exported `slipset` in percent. Native comparisons cover both orientations at 1%, 2% and 4% slip, including controller commands starting from nonzero resistance.
- Save/reopen of the fixed-slip RMS model through the existing project format.

No physical circuit objects, new arrays or extra fields are stored in Generator or GeneratorData. No new dependency is introduced. Unsupported multi-cage/current-displacement/saturation imports are rejected; the retained native files for those contracts are research fixtures.

## What changed and why

`IO/dgs/devices/injections/elmasm.py` retains the optional native `slipset` field. `dgs_to_veragrid.py` recognizes the variable-resistance machine orientation and electrical dispatch instead of replacing it with a zero-power unsupported placeholder.

Imported machines retain the existing `GeneratorType.Asynchronous`. No new generator type enum, numerical storage or solver guards are introduced. The prescribed slip and extra rotor resistance are represented by the native RMS block's initialization expressions; save/reopen preserves that block through the existing project format.

`IO/dgs/dgs_asm.py` owns the scalar rotor-flux, speed and native command equations. Extra resistance stays in its ordinary input/event initialization expressions. Connected signals have one canonical producer; their startup values are not independently held as competing command defaults. Native input/output cables are checked against native result signals, not inferred only from a successful simulation return code.

The existing balanced PF path supplies the initial terminal P/Q/V using the ordinary asynchronous-machine scalar law. The original `elmasm-parity` fixes for motor slip direction and complete PF formulation selection are retained unchanged. The RMS initializer reconstructs the prescribed native speed and extra resistance from that operating point. This does not add a standalone variable-resistance PF, ABC, short-circuit or Gslv model. Those studies retain their existing behavior and are outside the validated variable-resistance scope.

Outside `IO`, engine-code changes are now limited to exactly the same two files as `elmasm-parity`: `Simulations/PowerFlow/NumericalMethods/common_functions.py` and `Simulations/PowerFlow/power_flow_worker.py`. Their contents match that worktree byte for byte. The enum, ABC worker, short-circuit and Gslv changes have been removed.

## Why ordinary balanced PF can initialize this RMS contract

For one unsaturated cage, the electrical rotor branch depends on total rotor resistance divided by slip. Solving ordinary slip first gives the same terminal current and reactive power as selecting a slip and adjusting extra rotor resistance to retain that ratio:

```
s0 = signed slipset / 100
rradd0 = Rr (s0 / s_natural − 1)
speed0 = 1 − s0
```

This is only the initial load-flow speed selection. During RMS, speed evolves from its mechanical differential equation; extra resistance is held or driven by the actual connected controller. It is not a constant-speed trajectory constraint.

The scalar RMS equations are:

```
ir = (ψr − ψm) / Xr
Vs = Rs is + j (Xs is + ψm)
ψm = Xm (is + ir)
dψr/dt = −ωn (Rr + rradd) ir − j ωn (1 − speed) ψr
Te = ψm_real is_imag − ψm_imag is_real
dspeed/dt = (Te − Tshaft) / M
M = (J + Jme gratio²) (ωn / pole_pairs)² / Sn_VA
```

Current/torque equations are motor oriented; terminal P/Q are mapped as signed network injections. Native motor P/Q consumption traces are negated for comparison. Native `pt` and `xmdm` retain their different power/torque bases. Required inertia is exported, not invented.

This resistance/slip equivalence does not establish the multi-cage or negative-sequence law. Those contracts remain deferred.

## Current validation

The current suite tests two standard native fault trajectories, six fixed-slip fault trajectories and six native mechanical/resistance controller trajectories, as well as project persistence and explicit unsupported-case rejection. Existing ordinary asynchronous ABC cases and native model assembly tests are included. The command is:

```
pytest -q src/tests/FileFormats/PowerFactory/test_dgs_asynchronous_native_trajectories.py src/tests/ThreePhasePowerFlow/test_3ph_asynchronous_generators.py src/tests/FileFormats/PowerFactory/test_dgs_native_model_workflow.py
```

**49 tests passed** for the RMS-only version, with one existing Numba sparse-kernel cache warning. See `rms_only_regressions.log`. The earlier enum/guard version is recorded separately in `constrained_regressions.log`. The earlier 79-test result belongs to the broader implementation and is retained only as `historical_extended_regressions.log`.

`variable_resistance/current/` retains the scalar-model comparison traces and diagnostics from before the enum/guard removal; the current RMS-only suite independently checks the same six native trajectories and their initialization values. Six unsaturated cases pass parsing, PF, initialization and a 0.4 s fault run. Four saturation cases in that collection are explicitly rejected and recorded; they are not counted as current support. Maximum errors for the six supported cases against the refined native reference are approximately **0.01056 MW**, **0.02041 MVAr**, and **1.776e-5 pu voltage**. Initial speeds and nonzero extra resistance are checked directly against the native manifest.

Fault conditions are a three-phase, 50-ohm inductive fault at the machine bus from 0.1 to 0.2 s. Native sampling is 0.125 ms; current fixed-slip tests use VeraGrid backward Euler at 0.03125 ms, tolerance 1e-8, excluding 2 ms neighborhoods around event discontinuities. The reference job is `0bac05a6d65e4657951a8ad76a0365f5`. Earlier 1 ms native traces are retained under `variable_resistance/native_1ms/`. Their difference from the refined reference showed that refining VeraGrid alone was insufficient to assess the fast reactive-power transient. Both native integration and interpolation contribute to that comparison; exact continuous-time parity is not claimed.

The controller regressions verify both actual native cable signals and local single storage ownership. They enforce power, voltage, speed and command trajectory limits against `controlled/`, `controlled_motor/`, and the **single-cage selections** of `controlled_resistance/` and `controlled_variable_resistance/`.

## Original-branch integration

After merging onto `devel_dynamics_rebuild`, **100 tests passed**, with the existing Numba cache warning. This includes the 49 RMS-only/ABC/native-assembly checks plus the current branch's native load, shunt, variable-binding and synchronous-saturation regressions. See `original_branch_regressions.log`. The merge preserved the original checkout's previously staged validation files.

## Historical data and remaining work

[HISTORICAL_EXTENDED_RESULTS.md](HISTORICAL_EXTENDED_RESULTS.md) records comparisons from the removed broader architecture, including its 79 passing tests. Its multi-cage/saturation successes are not support claims for this implementation. `boolean_options/` retains all 24 native option exports; only its unsaturated single-cage pair is currently implemented. `i_cage` and `i_cdisp` are separate boolean selectors; earlier probes assigning cage values 2/3 must not be counted as extra physical rotor types.

See [TODO.md](TODO.md) for deferred multi-cage, current-displacement, saturation, DFIG, other slip modes, PQ compensation, startup and remaining controller contracts. Remaining work is tracked in `src/VeraGridEngine/IO/dgs/TODO.md`. All fixtures here are synthetic; private BESS models remain under `trunk` in the original checkout and are not included in this collection.
