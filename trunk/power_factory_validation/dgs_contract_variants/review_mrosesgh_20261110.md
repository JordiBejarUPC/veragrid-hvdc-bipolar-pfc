# Native DGS workflow validation — 10 November 2026

Reviewed locally available recent changes by mrosesgh, as integrated into
`03094c1e70`: `3724ef9b95` (native equipment architecture), `9582ee9a6d`
(model ownership/topology), `d3ef6dec85` and `e83f49d787` (routing), and
`e7be884075` (symbol/keyword handling). This is a focused validation, not an
exhaustive review of every changed equation.

## Evidence

- PowerFactory parser suite: 240 passed, 4 skipped.
- `src/tests/RMS/test_dgs_v2_runtime.py`: 1 passed. This checks production import,
  meter connections, initialization and one finite, converged RMS step.
- Re-audited the ten native PF2024 fixtures: all individual block equations
  parse. Each BESS case has 58 importable catalogue entries, versus 57 in the
  stored earlier audit. Catalogue counts do not establish full network support.
- BESS still cannot assemble the Grid Forming Converter/Q/Vac droop composite:
  the reached graphical component contains unsupported child type BlkSlot 950.
- AVR examples still report invalid root-input connectors (78 and 89).
  Classical/standard examples still contain an unresolved dynamic frame slot.

## Assessment

Continue on the new detection / construction / assembly architecture. Keeping
physical equipment equations separate from controller DSL and honoring `c_pmod`
and converter topology are useful foundations. Passing one RMS smoke test does
not prove trajectory parity across converter topologies or model selectors.

## Concrete follow-up

1. **Genstat selector and delay coverage.** PowerFactory's API reports
   `iSimModel` (automatic/current source/voltage source/constant impedance/constant
   power) and `Tdelay`. The current ElmGenstat schema does not preserve these
   fields. `construct_native_dgs_equipment` calls `build_dgs_elmgenstat_block`
   using only power bases, leaving its optional angle delay at zero. Establish
   semantics from native exports and the installed technical reference, then
   implement supported selections or reject them explicitly. This is a current
   gap; this review does not establish which commit originally introduced it.
2. **Native graphical regressions.** Turn the BESS and AVR assembly failures
   into focused ownership/connector tests before changing routing heuristics.
3. **Restore behavioral coverage on the new builders.** The architecture commit
   removed four adapter-specific test files (Genstat, SVC, synchronous machine,
   VSC). Port their still-relevant physical behavior assertions to the new APIs;
   do not restore obsolete wrappers simply to recover test names.
4. **Physical validation.** For each supported option, compare initialization
   residuals and a short disturbance trajectory with PowerFactory. Include
   electrical power/current signs, scaling, state counts, and unsupported-mode
   diagnostics; a successful parse alone is insufficient.

The ongoing native ElmVsc/Genstat option exports are intended to supply the
missing evidence for these follow-ups. No claim of full dynamic equivalence is
made here.

## Follow-up results (supersedes the initial baseline above)

The native architecture has been retained. The following fixes now have local
regression evidence:

- Preserve graphical `fold_id` ownership to prevent unrelated BESS slots from
  entering a macro through common signal labels.
- Resolve sparse AVR root pins only with complete, unique, ordered name evidence.
- Accept explicitly empty optional frame slots while rejecting missing references.
- Correct the composite output loop's stale `input_var` reference, which crashed
  on an output-only child and could suppress unrelated public outputs.
- Preserve Genstat `iSimModel`, `iDelay`, `Tdelay` and `umin`; enable controlled
  current-source angle lag only with `iDelay=1` and a positive finite time.
- Preserve selected standalone source laws across parallel Genstat units, with
  controller-loss diagnostics; reject unsupported modes explicitly.
- Restore the generator mechanical-power equilibrium initialization only when an
  exact cable originates in a resolved empty governor slot. This follows PF2024
  Synchronous Machine section 6.1.2.7, equation 109 (printed page 37); motor and
  connected mechanical-torque cases are excluded.
- Keep physical terminal voltage externally owned when meter outputs are bound
  to the native machine, preventing a measurement from internalizing bus voltage.

The 22 new equipment exports supplement the original ten. The three new delay
files came from API job `1ae4ea85a4aa47bc9bf985e4c24518aa` with zero export errors
or warnings. No native DGS bytes were hand-edited.

Latest combined check:

```
.venv/bin/python -m pytest -q src/tests/FileFormats/PowerFactory src/tests/RMS/test_dgs_v2_runtime.py
351 passed, 4 skipped
```

The ten-fixture catalogue audit now has no diagnostics; the dated audit is saved
alongside the original snapshot. BESS full import completes but retains the
unsupported converter inactive. Both AVR variants now assign `Plant_G2` to G2.
G1/G3 still use unresolved-machine fixed-injection shells.

**Runtime limitation:** the AVR/PSS case converges in load flow and constructs
148 finite initial values, but algebraic projection fails at approximately
0.00931181 residual. The largest residuals involve saturated d-axis coupling
(`xdet_d`, `kfd`, `k1d`) and terminal-voltage equations. Successful assignment is
not validated simulation support. No new trajectory-equivalence claim is made.

Still outstanding: resolve AVR initialization; implement native array lookup/PI
controller semantics; port the remaining deleted SVC/machine/VSC behavior tests;
and compare supported-option disturbance trajectories with PowerFactory.

PowerFactory reference job `f6a546eddfcb463383066a8c2ff489dd` successfully ran
load flow and RMS initialization (both return codes 0) for the Amplidyne and
AVR/PSS study cases. The saved `avr_initialization_reference.json` contains
machine values and native logs. In both cases G2 initializes with pt about
1.00281648, ve about 1.90640399 and speed 1 pu. This confirms the missing governor
must not force zero mechanical power. The native system is 60 Hz; matching
frequency and reference-machine treatment must be included in trajectory work.

### Frequency correction and current runtime result

The importer read `ElmNet.frnom` for individual devices but never assigned it to
`MultiCircuit.fBase`. The 60 Hz nine-bus case consequently used a 50 Hz circuit
base and initialized G2 speed to 0.833333 pu. The circuit now retains the parsed
frequency; the AVR regression asserts 60 Hz. G2 now initializes at 1 pu speed,
and its held pt is 1.002816536, consistent with the native reference above.

After this fix, the remaining projection residual decreases to approximately
**0.00118645647**, still above 1e-6. This supersedes the earlier 0.00931181 result.
The structured result is `avr_runtime_audit_20261110.json`; reproduce it with:

```
PYTHONPATH=src .venv/bin/python trunk/power_factory_validation/dgs_contract_variants/check_avr_runtime.py --output /tmp/avr-runtime.json
```

The command intentionally returns exit code 1 for this nonconverged result.
The unresolved G1/G3 reference-machine treatment and machine saturation/state
initialization remain candidates for investigation, not established causes.

The final 22-file import audit includes concurrent parser updates in this shared
checkout. Its remaining DSL diagnostics concern array-valued `lapprox` and
`sapprox2`; `picontrol_const` is no longer among the reported blockers. The test
count above reflects this combined checkout, not only this turn's edits.

## Genstat voltage/protection and further initialization fixes

Added a positive-sequence voltage-source builder for explicit iSimModel=2 and
unambiguous automatic voltage-command inputs. It uses uk/100 as impedance
magnitude and Pcu/(1000*sgn) as resistance on the equipment base, computes current
from the internal/terminal phasor difference, and initializes internal voltage
from the load-flow power. Missing uk/Pcu and invalid impedances remain explicit
errors. An unresolved controller can retain a fixed initialized internal-voltage
fallback with a diagnostic; reference-machine frequency control is still unsupported.

Genstat low-voltage support now retains the native switch-on fields `uonthr` and
`Tondelay`, verified through API metadata. Current, voltage-source and power models
can block injection below umin, retain a blocked latch through the deadband and
restart after voltage remains above uonthr for Tondelay. The continuous timer
cancels interrupted recovery. Impedance mode excludes this protection, as in PF.
Missing reconnection parameters for enabled protection remain errors.

Four new protected-option native exports and three two-bus benchmark exports are
saved in `native_genstat_protection_pf2024`. Native fault traces successfully
validate current/voltage-source switching and timer cancellation within one
sample. Native constant-power exact-zero-voltage simulation failed; its messages
are retained, so no trajectory-validation claim is made for it.

The AVR investigation found two further parser errors:

- BlkRef sStates/sInternals initialization aliases were not attached to the
  executable child variables. Parent inc(xr), etc., could initialize unused
  variables while child states remained at zero. Exact reference aliases now
  bind these identities, with ambiguous/incomplete bindings rejected.
- Missing optional BlkSum iInput*:act fields defaulted to zero and overrode native
  iInput* subtraction signs. Missing active values now remain None and use the
  exported raw sign. This fixes speed + speed_ref being used instead of their
  difference and removes the PSS's large artificial startup derivative.

The rectangular Newton correction also used LSQR's loose defaults. Row scaling
and tighter sparse least-squares tolerances now resolve the small machine
constraints without changing fixed states or discarding equations. An independent
ill-scaled rectangular-system regression checks accuracy and minimum norm.

AVR/PSS algebraic projection now converges near 8.4e-11 and one 1 ms Backward Euler
step is finite and converged. This supersedes the earlier failed projection
snapshots. Small machine equilibrium derivatives remain (maximum about 0.0048),
and G1/G3 are still fixed-injection shells: full steady-state and trajectory
agreement has not been established. The structured runtime report records both
algebraic and differential checks so projection alone cannot hide this limitation.

Validation after these changes: parser + V2 RMS + native AVR initialization suite
409 passed, 4 skipped. The solver change was also checked against the broader RMS consistent-
initialization and derivative-projection suites: 97 tests passed. An additional focused Genstat/native regression
run passed 51 tests after adding StaticGenerator-host coverage.
