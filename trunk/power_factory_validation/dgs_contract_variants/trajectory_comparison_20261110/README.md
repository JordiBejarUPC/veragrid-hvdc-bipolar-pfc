# First native trajectory comparisons — 10 November 2026

## Latest result: limstate fixed

The parser now constrains the integral state itself. The corrected native
comparison finishes with Q=3.060834 Mvar versus native 3.057932 Mvar at
1 ms. See [LIMSTATE.md](LIMSTATE.md) for implementation, regression evidence
and the before/after plot. Earlier sections below preserve the investigation
history.

## Corrected fault setup

The fault shunt is now assembled before final measurement binding. The meter
reads the switch terminal Q directly; no manual meter correction is used.
Exact KCL startup guesses are supplied for the load-flow-reduced switch.
Both baseline and disturbance pass to 1 s; a remaining `limstate` semantic
gap prevents recovery parity. See [DIAGNOSIS.md](DIAGNOSIS.md) and
[topology_first_comparison.png](topology_first_comparison.png). The original
plots below retain the historical late-shunt setup for comparison.

## Protocol

Two native Genstat plant-controller cases were simulated in PowerFactory
24.0.2.0 and VeraGrid for one second, with no-event baselines and matching
physical disturbances. The exact DGS files exported with the native runs,
SHA-256 hashes, native settings, event definitions and result-column identities
are retained in `native/`. API job: `ae591d06927d43f48a7677e930faefe8`.

| Case | Disturbance |
|---|---|
| Reactive control | Set plant `SP_QPID` to 0.14 pu at 0.1 s |
| Voltage/reactive control | Balanced three-phase fault at `PC_AMD_34.5`, X=8 ohms, R=0, from 0.1 to 0.2 s |

Native runs use balanced RMS and a fixed 1 ms grid (`iopt_adapt=0`). VeraGrid
uses Backward Euler at 1 ms and 0.5 ms, Newton tolerance 1e-8, and a maximum of
100 corrections. The fault is represented by the same reactive shunt impedance,
converted using Zbase=Vnom²/Sbase. All native load-flow, initialization and
simulation return codes are zero. All corrected VeraGrid runs initialize,
converge, remain finite and reach one second.

## Results

![Absolute trajectories](trajectories.png)

![Responses relative to each tool's no-event baseline](responses.png)

| Quantity | PowerFactory | VeraGrid, 1 ms |
|---|---:|---:|
| Q-reference case: generator Q at 1 s | 0.597654 Mvar | 0.610827 Mvar |
| Fault case: minimum POI voltage | 0.818958 pu | 0.818908 pu |
| Fault case: generator Q at 1 s | 3.057932 Mvar | 0.554902 Mvar |

The Q-reference case has different initial POI measurements: native Q reference
0.1087915 pu, VeraGrid 0.1061023 pu. Both receive the **same final reference**
0.14 pu, so their input increments differ. This is an imported static-network
operating-point discrepancy, not a difference hidden by resetting the inputs.
The generator's initial P/Q agree closely, while its voltage differs by about
0.00102 pu. Absolute errors and each tool's own baseline response are both
reported.

As a separate diagnostic, scaling the VeraGrid Q response by the ratio of the
actual input increments gives a final Q-response difference of about 7e-6 Mvar
and a maximum transient difference of about 0.00614 Mvar. This is a gain/shape
check; it does **not** replace the unscaled comparison or establish full parity.

The voltage-dip response does **not** match. The dip magnitude agrees closely,
but reactive-current support and post-fault recovery diverge substantially.
At 0.5 ms VeraGrid ends at 0.553853 Mvar, still far from native 3.057932 Mvar.
Halving the step therefore does not resolve the final response gap. Peak
transients also show numerical sensitivity; no trajectory-equivalence claim is
made. Native internal traces and an isolated meter intervention now identify two
causes: a fault shunt added after switch-meter binding, and missing state
limiting semantics for `limstate`. See [DIAGNOSIS.md](DIAGNOSIS.md) and
![Controller diagnosis](controller_diagnosis.png).

`summary.json` contains both-step metrics, input increments, baseline drift,
voltage minima and step-refinement results. Full per-signal metrics and all
accepted samples are in `veragrid_fixed/`. Exact event-boundary samples are
excluded from error norms because native results retain post-event duplicate
rows while VeraGrid reports the accepted left-boundary sample. No settling
window is excluded from trajectory error norms. Step-refinement diagnostics
separately exclude 2 ms windows around switching instants and state that scope.

## Ownership bug exposed and fixed

Before the fix, both baselines completed but disturbed runs stopped just after
0.1 s. The held-input promotion helper treated receiver initialization equations
as permanent event parameters despite exact producer cables. After boundary
aliasing, `PTOT_INV` and `QTOT_INV` were simultaneously solved outputs and held
parameters. Parameter registration overwrote their compiler references.

Correcting promotion allowed the reference event to run. The dip then exposed
the same conflict on `VRT_FLAG_1`, stopping at 0.131 s when LVRT became active.
Final ownership reconciliation now retains startup equations but removes held
ownership from signals with defining runtime equations or states.

The earlier truncated traces in `veragrid/` are retained as failure evidence;
they are not padded or used as completed comparisons. Their half-step runs also
failed. The current full results are explicitly in `veragrid_fixed/`.

Regression evidence: **471 passed, 4 skipped** across PowerFactory import tests,
native initialization and the HVDC V2 first-step gate. New tests check that
meter-derived held setpoints remain held only when undriven, P/Q commands and
ride-through flags have a single runtime role, and reference events advance.

## Reproduction

From the separate validation worktree:

```bash
NUMBA_CACHE_DIR=/tmp/veragrid-dgs-worktree-numba PYTHONPATH=src \
  /home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python \
  trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/native \
  --output trunk/power_factory_validation/dgs_contract_variants/trajectory_comparison_20261110/veragrid_fixed
```

Repeat with `--step .0005`. Use `--analyze-only` to recompute metrics from saved
traces. `pf_compare_genstat_trajectories.py` reproduces the native recordings on
copied study cases in the dedicated fixture project. Source cases are unchanged.
`plot_genstat_trajectories.py` renders the saved results and summary.
