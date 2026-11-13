# ElmShnt automatic RMS voltage control

Implemented in branch `codex/dgs-elmshnt-contracts`, based on revision `e3e1087db2fb219b15059614ba41bb054696d54c`. Changes remain in this worktree.

## What changed

- The DGS reader preserves the integrated RMS enable, timing, control mode, local voltage limits, remote terminal and other exported controller settings.
- `dgs_shunt_controller.py` installs a physical shunt block whose retained step count drives both conductance and susceptance. Voltage measurements use the canonical local or remote bus symbol.
- `DelayedStepControlLogic` is attached to that block. An uninterrupted voltage-band violation lasts `Tctrl` before one unit is added or removed. Reversal or return inside the band resets timing, and the count is limited to zero through `ncapx`.
- The timer bookkeeping is shared with the existing Genstat voltage-source protection path. Genstat's existing condition-sample and expiry-time semantics are retained.
- The new step controller commits only through the accepted-boundary callback; trial Newton evaluations do not advance its timer or step count. Pending expiries request solver boundaries. Stable symbolic UIDs and procedural serialization preserve the controller through template cloning and `.veragrid` save/reopen.
- RMS enable (`iIntTapCtrl`) retains its own meaning alongside the load-flow Switchable selector (`iswitch`). Native RMS tests also demonstrate integer steps when the load-flow bank is represented as continuous.

## Native evidence

Source fixture and raw native traces:
`src/tests/data/grids/DGS/native_elmshnt_pf2024_20261113/controller_reference/`

Native API job: `e6c2dcef63a047d1a58f08154484957d`, PowerFactory 24.0.2.0. Nine configurations each completed native load flow, initialization and baseline/fault simulation: enabled/disabled control, load-flow switching off, continuous load-flow representation, reactor direction, remote sensing, interrupted timer, shorter delay, and changed load-flow sensitivity. All native calculation return codes are zero. This is a purpose-built shunt network; it contains no private BESS model.

`controller_comparison.png` overlays connected units and terminal voltage. `metrics.json` and `veragrid/` preserve twenty-two complete local workflows, including two save/reopen cases and two refined-timestep runs. `summary.json` aggregates the comparison metrics.

## Results

- **71 tests passed** for native controller comparisons, native electrical operating points, RMS baselines and Genstat protection regressions.
- **5 existing shunt regressions passed**, with 196 unrelated tests deselected.
- No missing or additional step transitions in the native comparisons.
- Maximum recorded transition-time difference at a 1 ms local step: about **1.50 ms**. The network output reflects a committed controller change in the following interval; scheduled fault sampling also contributes to the recorded timing difference.
- For the discrete capacitor fault run, reducing the local step from 1 ms to 0.5 ms reduces maximum timing difference from **1.481 ms to 0.481 ms**. At 0.25 ms the maximum difference is **0.485 ms**, within the native event/refinement sampling resolution.
- Outside 3 ms windows around fault and step discontinuities, maximum voltage error is approximately **2.90e-8 pu**, and reactive-power error approximately **4.83e-7 MVAr**. No samples are fabricated or filled after a failed simulation.

These numerical results cover balanced RMS with explicit initialization and implicit backward Euler. The compared physical quantities are terminal voltage, consumed reactive power and connected units inferred from the known per-unit bank admittance.

## Reproduce

From this worktree, using the already installed main-checkout environment:

```bash
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python -m pytest -q src/tests/FileFormats/PowerFactory/test_dgs_shunt_controller.py src/tests/FileFormats/PowerFactory/test_dgs_elmshnt_native_workflow.py src/tests/FileFormats/PowerFactory/test_dgs_genstat_voltage_protection.py --basetemp=/tmp/shunt-controller-final --tb=short
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python -m pytest -q src/tests/FileFormats/PowerFactory/test_dgs_additional_runtime.py src/tests/FileFormats/PowerFactory/test_parse_dgs.py -k shunt --tb=short
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python trunk/power_factory_validation/elmshnt_controller_20261113/plot_comparison.py /tmp/shunt-controller-final
```

## Remaining scope

This implements the **RMS voltage-control mode** with locally specified voltage limits and local/remote measurement. Reactive-power and power-factor controller modes, bus-target-derived voltage bands, invalid timing/capability and non-three-phase technologies receive explicit import diagnostics. No EMT saturation, contact arcing, inrush or semiconductor switching is introduced.
