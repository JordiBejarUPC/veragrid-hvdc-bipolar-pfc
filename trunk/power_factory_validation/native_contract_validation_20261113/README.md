# Native DGS workflow and time simulation validation — 13 November 2026

## Result

The native exports are useful regression inputs, but **the imported ElmAsm and BESS models do not yet have validated trajectory parity**.

| Corpus | Inputs | Imported | Power flow completed | Initialized and completed 0.4 s RMS |
| --- | ---: | ---: | ---: | ---: |
| ElmAsm: 92 selector exports plus 4 earlier baselines | 96 | 96 | 33 | 33 |
| Existing BESS converter variants | 6 | 6 | 6 | 0 |
| Existing synchronous machine / AVR / PSS exports | 4 | 4 | 4 | 4 |

The 33 completed ElmAsm RMS runs use a **generic synchronous-machine shell**, so this count is execution coverage, not correct asynchronous model support. The synchronous/AVR results are baseline execution checks only; their trajectories were not compared against a new native reference here.

## Native time comparisons

PowerFactory 24.0.2.0 ran four ElmAsm cases: standard generator, rotor code 2, quadratic saturation, and motor. Each passed native load flow, RMS initialization and baseline/fault time simulation. The disturbance is a three-phase inductive fault of 50 ohms at the machine terminal, applied at 0.1 s and cleared at 0.2 s. Duration is 0.4 s, nominal step 1 ms. The exact native exports and traces are in `native/`, with hashes and calculation messages in its manifest.

Three generator cases completed the corresponding VeraGrid runs. The motor failed before RMS. `trajectory_comparison.png` overlays the three completed pairs; `trajectory_metrics.json` contains baseline and fault errors. Metrics use the common recorded interval and exclude samples within 2 ms of the event boundaries. Native duplicate timestamps retain the final post-event sample.

| ElmAsm generator case | Max active-power error (MW) | Max reactive-power error (MVAr) | Max terminal-voltage error (pu) |
| --- | ---: | ---: | ---: |
| Standard | 1.361 | 232.468 | 0.16576 |
| Rotor code 2 | 1.188 | 232.108 | 0.16547 |
| Quadratic saturation | 1.359 | 232.475 | 0.16577 |

These are failures of model equivalence. The large reactive-power errors are genuine outputs of the imported fallback under this fault, not a claim about physical asynchronous-machine behavior.

## Identified gaps and chain of consequences

1. **Unsupported ElmAsm contracts become zero-power generator fallbacks.** `convert_dgs_to_asm_generator()` in `src/VeraGridEngine/IO/dgs/dgs_to_veragrid.py` implements the standard generator / AS / electrical-power branch; motor, other machine types, other bus types and mechanical input branches construct a generator with P=0 and default electrical data. In 63 fixtures the subsequent asynchronous slip calculation cannot bracket a root and raises `No sign change in interval.` The tracebacks point to `solve_slip()` in the power-flow numerical common functions. These are not malformed native exports: the native collector already validated their operating points.

2. **The default load-flow path loses the induction-machine reactive operating point in this fixture.** The basic formulation does not include the asynchronous voltage-dependent Q injection present in the complete formulation. Selection of the complete formulation currently depends on droop/branch controls, rather than the presence of an asynchronous machine. The standard case therefore starts near 0 MVAr and 0.970416 pu in VeraGrid, versus -7.341224 MVAr and 0.964123 pu in PowerFactory. This mismatch exists before any fault or integration step and cannot be explained by the integration method.

3. **ElmAsm reaches a synchronous RMS fallback.** In `dgs_rms_preparation.py`, the generic Generator/Battery branch builds `get_genrow_rms_template()` with the name `DGS synchronous machine RMS shell`. There is no ElmAsm-specific selection in this path. Native rotor representation and saturation options therefore do not provide the corresponding induction-machine state equations. Logs also show default positive-sequence impedance values overriding the shell defaults. In the comparison, native active power oscillates and terminal voltage dips, while VeraGrid active power remains almost constant and voltage stays close to its initial value; the imported shell supplies the fault's reactive demand. A completed RMS run is therefore not evidence that these contracts work.

4. **BESS initialization remains incomplete in VeraGrid.** Five existing variants return failed initialization at t=0; the coupled-converter variant raises an explicit-initialization dependency error for `vdneg` / `vqneg` in `sqrt(vqneg*vqneg + vdneg*vdneg)`. The two newly exported native BESS inputs reproduce those local outcomes. There is no valid VeraGrid BESS trajectory to overlay.

## BESS native mode matters

The native BESS source modes `iVIsource=1` and `0` fail balanced RMS initialization because their controller/measurement graph contains unresolved phase and sequence signals. **Both modes pass native load flow, initialization and baseline/fault simulation in unbalanced RMS (`rst`)**, with all native calculation return codes zero. Their exact DGS inputs and traces are in `native_unbalanced_bess/`.

`bess_native_reference.png` shows the native baseline and disturbed runs. The independent-source case already has approximately 0.195 pu peak-to-peak voltage variation without an external event. It is not a settled operating-point benchmark. The coupled-converter case is much quieter, but the 50 ohm fault changes voltage by only about 0.000217 pu relative to baseline; a stronger disturbance is needed for a discriminating parity test once local initialization works. `bess_native_metrics.json` records these observations. Native return code zero alone is not treated as a stable or representative validation oracle.

## Evidence and reproduction

- `elmasm_rms/validation.json`: every ElmAsm import, power flow and attempted RMS result, source hash, device availability, diagnostics and failure traceback. Completed traces include a hash suffix to avoid collisions between identically named fixtures in different subfolders.
- `native_options_rms/validation.json`: all ten older converter and synchronous/AVR cases.
- `veragrid_baseline/` and `veragrid_fault/`: exact-input ElmAsm trajectory runs.
- `veragrid_bess_native_inputs/`: local attempts against the newly exported native BESS files.
- `native_attempts/`: preserved earlier harness/native mode failures, including an initial terminal-name error and mismatched load-flow/network settings. These are not counted as model failures.
- `PROVENANCE.json`: repository revision, native API job IDs and simulation settings.
- `validate_exports.py`: production parser → power flow → explicit initialization → implicit backward Euler, without monkeypatching or production changes. Its fault option adds a physical shunt and normal RMS events.
- `native_trajectories.py`: native references on dedicated project copies, restoring the former active project/study case. It requires the existing dedicated VM100 fixture projects and export profile.
- `compare_trajectories.py`: overlay plots and ElmAsm error metrics.

From the repository root, with the existing environment:

```bash
PYTHONPATH=src .venv/bin/python trunk/power_factory_validation/native_contract_validation_20261113/validate_exports.py src/tests/data/grids/DGS/native_elmasm_pf2024_20261113 trunk/power_factory_validation/native_contract_validation_20261113/elmasm_rms simulate
PYTHONPATH=src .venv/bin/python trunk/power_factory_validation/native_contract_validation_20261113/validate_exports.py trunk/native_options_pf2024 trunk/power_factory_validation/native_contract_validation_20261113/native_options_rms simulate
PYTHONPATH=src .venv/bin/python trunk/power_factory_validation/native_contract_validation_20261113/validate_exports.py trunk/power_factory_validation/native_contract_validation_20261113/native trunk/power_factory_validation/native_contract_validation_20261113/veragrid_baseline simulate
PYTHONPATH=src .venv/bin/python trunk/power_factory_validation/native_contract_validation_20261113/validate_exports.py trunk/power_factory_validation/native_contract_validation_20261113/native trunk/power_factory_validation/native_contract_validation_20261113/veragrid_fault simulate fault
.venv/bin/python trunk/power_factory_validation/native_contract_validation_20261113/compare_trajectories.py
```

No production/parser changes were made. No full Cartesian selector combination sweep, native/VeraGrid BESS waveform parity, or synchronous/AVR disturbance parity is claimed.
