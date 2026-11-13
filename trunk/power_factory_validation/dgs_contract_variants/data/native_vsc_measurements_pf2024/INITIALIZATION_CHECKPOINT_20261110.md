# BESS/VSC initialization checkpoint — 2026-11-10

Worktree: bess-vsc-native-contracts; branch codex/bess-vsc-native-contracts.
All changes are uncommitted and isolated from the main checkout. Genstat work
belongs to another agent and has not been changed here.

## Results and their limits

- VSC measurement-complete baseline: load flow, finite explicit initialization,
  algebraic projection (1.891e-7) and one finite converged 1 ms step pass.
  State equilibrium does not pass (maximum RHS about 3.6e4).
- Four additional native-valid VSC contracts now pass projection and one step:
  two-level topology, full-bridge topology with unconnected initialized bias,
  enabled current-controller flag with explicit dq modulation inputs, and
  two-level rectangular modulation. The latter selects sqrt(6)/pi instead of
  sqrt(3/8) and is backed by a native pi/4 modulation-command comparison.
  Their untouched exports, provenance and numerical reports are in the sibling
  native_vsc_toggle_pf2024 and native_vsc_modulation_pf2024 corpora. They also
  lack full-network equilibrium.
- BESS explicit construction completes, but this is NOT a working initialized
  BESS network. Static i_acdc=0 is unsupported and keeps the converter inactive.
  The balanced approximation also produces an undefined negative-sequence angle
  Jacobian at atan2(0,0). Projection is not attempted by the latest audit when
  its Jacobian is nonfinite. The startup residual is about 314.159.
- Earlier interpretation of native BESS ComInc=0 was incomplete. The full native
  log explicitly reports w2 initialized to 314.159 but evaluated as zero, and
  multiple non-negligible state derivatives. That return code does not prove
  consistent equilibrium. A follow-up native check with matching load-flow
  modes fails balanced ComInc with code 2 (phase inputs uninitialized), while
  unbalanced ComInc returns 0 with those startup inconsistencies. See
  powerfactory_bess_balanced_and_unbalanced_20261110.json.
- The native VSC source itself initializes cleanly in balanced RMS (ComInc=0,
  no initialization errors), confirming remaining full-network discrepancies
  are importer/model coverage gaps. See powerfactory_vsc_initialization_20261110.json.

## Changes

- Remap sliced VSC control indices and negative DC poles; retain control2_val.
- Preserve signed RMS DC startup voltages.
- Half-bridge bias is fixed at one and cell voltage starts at actual DC span.
  MMC modulation seeds now divide by that initialized cell state, matching the
  runtime voltage law instead of using the nominal voltage unconditionally.
  A full-bridge slot omitting mdc holds its native initialized span/Ucap bias.
- Expand nested structural graphical macros without discarding formula states;
  resolve direct-child scoped From/Goto routes and exact scalar port layouts.
- Resolve reordered macro output contracts by public names before private
  positional fallback; keep limiting signal pins separate from limit parameters.
- Hold unwired definition inputs only when their exported inc() supplies a value.
- Give DC shunts a conductive-only RMS contract.
- Preserve actual phase voltage/current channels and measured bus/device identity
  through reusable template copies. Explicit remote network aliases carry no
  local terminal reference, preventing rebinding to converter Pf/Vm variables.
- Prepare exact measured passive branches early using the existing standard
  preparation logic; retain native connected-element current base for lines and
  series reactors. Current-base modes beyond the exercised connected-element
  mode still need broader native validation.
- Apply the native rectangular fundamental voltage factor consistently to
  two-level startup and runtime equations; inactive MMC modulation fields do
  not change the fundamental-frequency model. No-modulation operation remains
  unsupported and its native case automatically changes i_acdc as well. The
  dedicated source was restored; future exporters also restore i_acdc.
- Select external modulation from exact wires when i_ctrl=1; genuine internal
  current-reference controller contracts remain unsupported. Unsupported RMS
  selector combinations remain inactive instead of receiving active generic
  fallback dynamics.

## Verification

Final command (from this isolated worktree):

```bash
NUMBA_CACHE_DIR=/tmp/veragrid-dgs-worktree-numba PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src /home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python -m pytest -q -o cache_dir=/tmp/veragrid-pytest src/tests/FileFormats/PowerFactory src/tests/Base/test_data_structures_copy_and_slice.py src/tests/RMS/test_dgs_native_initialization.py
```

Result: **483 passed, 4 skipped in 48.94 seconds**. An earlier broader run,
including consistent-Newton initialization, passed 544 tests with 4 skipped
before the final toggle/modulation additions. Focused modulation tests pass
11/11. git diff --check passes.

Native full-bridge/two-level/controller-toggle/rectangular numerical audits all
pass projection and one step (about 1.9e-7 algebraic residual). No complete steady
or trajectory validation claim. Eight new native toggle/modulation files are
preserved unchanged, including negative cases with native failure evidence.

## Remaining work

Implement/validate static modulation-phase load-flow control (i_acdc=0), offshore
magnitude/frequency input contracts, and genuine integrated-current-controller
contracts. Decide the intended balanced versus unbalanced BESS reference before
attempting to repair source startup equations. Native BESS equations and the
atan2 derivative have deliberately not been altered to force convergence.
Wind sapprox2 and missing offshore support prevent full-network equilibrium.
Sinusoidal saturation/overmodulation trajectories still need validation.

## Continued work after the usage ceiling was removed

The user removed the usage ceiling. The isolated worktree remains the target.

- Read native offshore magnitude/frequency startup values from the dedicated
  PowerFactory project (job cfd3ecab8ecf4864911e8d8f2bdb2a4c, ComInc=0).
  Saved powerfactory_offshore_contract_20261110.json and its reproducible script.
- Added the bipolar Pm_in/f0 and Pm_in/F0Hz equipment interfaces. The physical
  voltage angle starts from the internal converter voltage (including reactor
  drop), then integrates frequency deviation in the fixed nominal RMS frame.
  Explicit cosref/sinref continue to define current-probe axes.
- The exact native offshore slot selects the polar interface during equipment
  construction. Its static i_acdc=0 still prevents activation. The disabled EMT PLL
  now retains the native stationary RMS equipment reference (cos=1/sin=0),
  only when it has no executable controller consumer and the exact polar
  command family is connected. The offshore root now assembles successfully. This is not a full offshore initialization fix.
- Focused polar checks: 10 passed, including 50/60 Hz, Hz/per-unit command units,
  nonzero reference angle, startup, phase rotation, invalid frequency and exact
  source slot selection. Native trajectory parity remains unverified.
- Broader regression including consistent-Newton initialization: 582 passed,
  4 skipped in 218.14 seconds. This run preceded the final stationary-angle
  refinement and extra slot-selection test, which passed the focused suite.

All changes remain uncommitted.

### Native current-unit correction

A temporary native meter at the nonzero onshore converter operating point
confirmed mode 0=kA, mode 1=connected equipment rating, mode 2=kA/Inom.
Job ffb05a3a18a449bca3a580c254327c21 initialized all three selections with
ComInc=0 and deleted its temporary meter. Saved powerfactory_current_units_20261110.json
and pf_current_meter_units_reference.py. The installed PF2024 TechRef_Imeas
section 2 independently documents these output bases. Both early converter
and ordinary AC measurement paths now apply the physical/user-defined scale.
DC meter scaling was not changed by this correction.

After the current-unit correction: 504 passed, 4 skipped in the affected
regression suite (before the final disabled-PLL reference change); dedicated
current-unit checks 11 passed. The final full regression is recorded below.

Latest baseline numerical audit after polar root assembly:
load flow converged, finite initialization and Jacobian, algebraic projection
residual 2.3092638912203256e-14, finite converged first 1ms step. State
residual remains 3582.6337412307034: full steady-state validation still fails.
The offshore converter remains inactive because static i_acdc=0 is unsupported.

### Final combined verification

505 passed, 4 skipped in 52.02 seconds using the affected regression command
above. The final run includes the polar root, disabled-PLL reference, all three
AC current units, and absent-host unsupported-option guards. An earlier final
run exposed that absent-host guard; it was repaired and 55 focused tests passed
before this clean full run. git diff --check passes.


## Longer event simulation requested by the user

See ../vsc_event_validation_20261110/README.md for full evidence and reproduction.
The complete native PF25 monopolar two-converter export passed four five-second
runs (event/no event at 1 ms/0.5 ms, Newton tolerance 1e-9). No baseline drift;
27.03665 MVAr pulse response, restored near baseline, maximum step-refinement
reactive difference 0.09002 MVAr. Actual runtime reference changes were recorded.
The separate PF24 offshore/MMC diagnostic was interrupted at 0.185 s without
an event and at 0.270 s with the event/restoration. Large unforced drift and
remaining import gaps preclude full-network validation; no such pass is claimed.

The new five-second event integration regression passed (1 test, 36.18 s).
It validates event application/restoration and response/recovery against a
separate no-event run. No engine equations were changed for this experiment.

## Validation layout correction

At the user's request, all seven new validation modules and four new data/result
directories were moved into trunk/power_factory_validation/dgs_contract_variants
(tests/ and data/). Image artifacts and plotting code were removed. Numerical
comparison is now compare_vsc_event_response.py and produces JSON only.
The relocated suite passed 70 tests in 46.06 seconds; diff formatting is clean.

## Regression tests retained in src/tests

The user clarified that the tests should be kept. The seven regression modules
were restored to src/tests; their data paths now reference the trunk corpora.
Validation scripts, exports, numerical results and reports remain in trunk.
Image artifacts and plotting code remain removed.
