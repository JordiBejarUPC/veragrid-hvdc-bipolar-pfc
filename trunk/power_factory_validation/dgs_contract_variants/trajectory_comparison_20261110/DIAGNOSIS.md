# Native DGS trajectory diagnosis — 10 November 2026

## Latest result: limstate fixed

The parser now constrains the integral state itself. The corrected native
comparison finishes with Q=3.060834 Mvar versus native 3.057932 Mvar at
1 ms. See [LIMSTATE.md](LIMSTATE.md) for implementation, regression evidence
and the before/after plot. Earlier sections below preserve the investigation
history.

## Update: corrected ordering verified without a meter correction

The new `topology_before_binding_seeded/` runs supersede the manual meter
intervention as the valid fault comparison. The initially inactive shunt is
assembled in both baseline and disturbed cases **before** the final native
measurement binder runs. The binder then rejects the adjacent-branch shortcut
because an injection is present and reads the measured switch's own
`external_mapping[Qf/Qt]`. The harness asserts that exact symbolic dependency;
both runs report `meter_uses_switch_mapping: true`.

The first reordered attempt is retained in `topology_before_binding/`: it failed
initialization at t=0, even with no fault applied. The ideal switch's load-flow
terminal-flow entries were zero placeholders. The successful rerun supplies a
startup guess by exact terminal KCL from its single adjacent finite branch;
the only injection permitted at that terminal is the initially zero fault
shunt. The initial switch flow is 7.928333738 + j0.975452361 MVA at the from
terminal. This changes only load-flow startup guesses, not any runtime meter
equation, controller parameter or fault waveform. The switch's existing ideal
connector equations and bus balances determine its subsequent terminal power.
This recovery is currently in the comparison harness, not a general production
switch-flow initializer.

Both baseline and disturbance initialize, remain finite, converge and reach
1 s at 1 ms steps. The direct switch measurement reproduces the earlier
meter-only diagnostic trajectory (maximum sampled generator-Q difference
below 1e-8 Mvar). There is therefore no need for a manual meter correction.
At 0.199 s native versus VeraGrid measured Q is -10.546564 vs -10.548635 pu,
and both Q commands are 0.45 pu. Their integral states are still 0.45 versus
0.527726, confirming the remaining independent `limstate` issue. At 1 s Q
is 3.057932 versus 3.995706 Mvar. Full trajectory parity is not yet achieved.

![Corrected ordering comparison](topology_first_comparison.png)

Reproduce the corrected run with:

```sh
python trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/internal_native \
  --output trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/topology_before_binding_seeded \
  --case voltage_dip --step .001 --seed-ideal-switch-flows
python trunk/power_factory_validation/dgs_contract_variants/plot_genstat_diagnosis.py \
  trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110 --topology-first
```

The sections below retain the preceding diagnosis and historical intervention.
Production measurement binding code was not changed by this ordering fix.

## What was compared

The main `trajectories.png` and `responses.png` retain the two original cases:
a Q-reference step and a POI fault. DGS is the exported model description;
the reference trajectory is a PowerFactory simulation, not a simulation by DGS.

The new `controller_diagnosis.png` compares three executions of the fault case:

- Blue: native PowerFactory.
- Orange: the imported VeraGrid model and original fault harness.
- Green: the same VeraGrid model with only the missing fault contribution added
  to the POI meter equation. This is an explicitly labelled diagnostic intervention.

New native job: `0531e7289afa43e7ae851123d186de38`. Exact exported DGS, SHA-256,
settings, event definitions and internal traces are in `internal_native/`.
The new export was used for both `matched_internal_uncorrected/` and
`matched_internal_veragrid/`. Both tools' baseline and disturbed runs complete
to 1 second; native return codes are zero, VeraGrid reports initialized,
converged and finite. Both use 1 ms steps. The earlier 0.5 ms runs remain in
`veragrid_fixed/`; the new diagnostic intervention was tested at 1 ms only.

## Cause 1: the fault harness invalidates the pre-bound switch-flow meter

`_get_ideal_switch_junction_pq_expressions()` binds an ideal-switch meter by
relaying the opposite power of its unique adjacent finite branch. It checks
that the junction has no injections **at import time**. This is valid for the
exported pre-fault topology.

The comparison script subsequently adds a time-varying fault shunt to that
junction. The meter expression has already been bound and omits this new
injection. The physical fault still enters the network equations, so its voltage
dip looks plausible even though its measured power is wrong. This is a fault
comparison setup/binding limitation, not evidence that all imported native
meters are wrong.

On the 9.1 MVA base explicitly stored by native `StaPqmea.Snom`, the missing
consumption is

    Q_fault_Mvar = V_POI_pu² × 34.5² / 8
    Q_meter_corrected = Q_meter_relay − Q_fault_Mvar / 9.1

At V≈0.819 pu, the missing term is approximately 10.97 pu. The diagnostic
uses the live shunt's solved Q injection and its actual base, rather than a
constant correction. In code, Q_meter_corrected = Q_meter_relay +
Q_shunt_injection_pu × Sbase / Snom. Shunt Q is negative for this inductive fault.

The actual causal chain is:

1. PowerFactory measures the grid-side POI flow, including fault consumption.
2. The imported relay measures the adjacent plant-side flow, omitting the fault.
3. The Q error `SP_QPID_LIM − filtered_Q` acquires the opposite sign.
4. PowerFactory raises Q command to 0.45 pu; VeraGrid lowers it.
5. The weaker voltage support makes VeraGrid cross the 0.85 pu filtered
   ride-through threshold; native PowerFactory never activates ride-through.
6. The two models enter different limiter/relay histories and recover differently.

The green intervention restores the meter and controller-error trajectories
and removes the spurious ride-through activation. It is not a production
parser repair. A general repair should recompute switch KCL from all relevant
live branch/injection terms after the final simulation topology is assembled,
or invalidate/rebind meter expressions when that topology changes.

Despite the study-case name `CtrlVQ_Pmax_ascendente`, this exported setting has
`MODO_Q=3`. The actual graphical selector routes `QTOT_INV4` from the Q PI
controller (BlkRef 71), not the voltage PI (BlkRef 73, `QTOT_INV2`). Diagnosis
therefore follows the exported wiring and native internal signals, not the
study-case name.

## Cause 2: limstate clips an expression but does not constrain its state

The imported Q PI has these native equations:

    dx/dt = Ki × E_Q
    output = lim(Kp × E_Q + limstate(x, lower, upper), lower, upper)

Here Ki=0.5, Kp=0.3, lower=-0.45 and upper=0.45. Native PowerFactory stops
outward integration at the state bound. The importer currently translates
both `lim()` and `limstate()` to `hard_sat(...)`, leaving `dx/dt` unconstrained.
Thus the expression is clipped while the hidden stored state winds up.
This is a parser/runtime semantic gap independent of the meter fault.

After correcting only the meter, the comparison at 0.199 s is:

| Signal | PowerFactory | VeraGrid, meter diagnostic |
|---|---:|---:|
| POI measured Q (pu) | -10.546564 | -10.548635 |
| Plant Q command (pu) | 0.450000 | 0.450000 |
| Generator Q (Mvar) | 5.731310 | 5.695108 |
| Q-controller integral state | **0.450000** | **0.527726** |

The state continues to about 0.57 in VeraGrid. After clearing the fault, it
must unwind before leaving its clipped range, changing the recovery curve.
At 1 s, native Q is 3.057932 Mvar, the original imported run is 0.554902 Mvar,
and the meter-only intervention is 3.995706 Mvar. This intervention isolates
the first cause but does not establish final trajectory parity.

A correct general implementation needs to retain limstate's association with
the declared state and bounds, prevent outward integration at the bounds,
and handle numerical bound crossing consistently. Clipping only the output
or freezing a PI whenever its total output saturates is not equivalent.
No production limstate repair was applied in this investigation.

## Other difference: the reference-step operating point

The reference-step case retains a smaller static operating-point discrepancy:
initial native Q reference 0.1087915 pu versus VeraGrid 0.1061023 pu. Setting
both to 0.14 therefore applies different increments. Scaling the response by
the actual input-step ratio leaves about 7e-6 Mvar final Q-response difference
and 0.00614 Mvar maximum transient difference. This is a diagnostic gain/shape
comparison, not a replacement for the unscaled trajectories. The exact static
network source of the initial offset has not been isolated here.

## Evidence and reproduction

`diagnosis_samples.json` retains sampled raw values. `controller_diagnosis.png`
shows the meter, Q error, command, integral state, ride-through flag and Q.
`pf_trace_genstat_internals.py` preserves the native collector; it copies fixture
study cases and restores the previously active project/case.

From the validation worktree, use the project's Python environment and `PYTHONPATH=src`:

```sh
python trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/internal_native \
  --output trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/matched_internal_uncorrected \
  --case voltage_dip --step .001 --legacy-late-fault
python trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/internal_native \
  --output trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/matched_internal_veragrid \
  --case voltage_dip --step .001 --legacy-late-fault --fault-meter-kcl
python trunk/power_factory_validation/dgs_contract_variants/plot_genstat_diagnosis.py \
  trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110
```

These simulation runs and visual plot inspection are the validation performed
for this investigation; no new full regression-suite run is claimed.
