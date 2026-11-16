# Native DGS dynamic parity — 13 November 2026

## Follow-up: saturation fix and time-step refinement

The remaining detailed-machine discrepancy was primarily an import error. `TypSym.satur` selects an IEC short-circuit machine category; it does **not** enable RMS saturation. The importer now decodes `TypSym.isat`: 0 none, 1 quadratic, 2 table, 3 exponential. The builder's exponential equation also now divides the saturation increment by flux, as required by the native coefficient definition.

Enabling the correct curve exposed an artificial initialization cycle through rotor angle and dq currents. The common flux magnitude is now evaluated in terminal coordinates as `|(V + R*I)/n + j*Xl*I|`, with `I=(P-jQ)/V`. This is the same physical magnitude, independent of rotor angle; it removes the cycle without changing the solver or introducing a fitted initial state. Component-dependent saturation retains its dq expressions and is not certified by these common-magnitude cases.

Before this fix, reducing VeraGrid's step from 1 ms to 0.125 ms left the standard machine's maximum Q error near 0.166 MVAr. Refining PowerFactory itself changed that reference by only 0.00004 MVAr. After the fix, the standard and Amplidyne errors at 0.25 ms are approximately 0.00071 and 0.00059 MVAr. PSS Q error falls from 0.00774 to 0.00368 MVAr when VeraGrid's step is halved from 0.25 to 0.125 ms, against the original native reference.

For Mag-A, refining **both** simulators matters: against a new native 0.125 ms reference, VeraGrid at 0.125 ms has maximum errors of 0.00197 MW, 0.00173 MVAr and 4.39e-6 pu. Comparing only against the older native 1 ms trace leaves an apparent 0.00835 MVAr discrepancy. No time shifting, response rescaling or parameter fitting is applied.

Fresh 0.125 ms references for the other controller cases confirm the improvement:

| Model, both simulators at 0.125 ms | Maximum P error (MW) | Maximum Q error (MVAr) | Maximum V error (pu) |
| --- | --- | --- | --- |
| Standard | 0.00204 | 0.000773 | 1.69e-6 |
| Amplidyne | 0.00202 | 0.000755 | 1.53e-6 |
| PSS | 0.00572 | 0.00347 | 7.31e-6 |
| SCPT | 0.00154 | 0.000807 | 8.63e-7 |

The PSS residual shows first-order reduction with the VeraGrid backward-Euler step. The smaller Standard/Amplidyne residual does not decrease monotonically over this range; it is not attributed entirely to time step. No solver defaults or reference trajectories were altered to hide that remaining floor.

`step_refinement.json` records the before/after evidence. `saturation_fix_overlays.png` shows the standard/PSS comparison. New native exports and end-to-end regressions cover no saturation, quadratic and exponential selectors, including native result codes and export hashes. Tabular selector decoding is retained, but no new tabular native trajectory is claimed in this follow-up.

Validation after the fix: **1,251 passed, 9 skipped, 1 deselected** in the broad parser/RMS gate; **14 passed** in the focused trajectory/disturbance gate; the three new native saturation regressions passed again after adding provenance checks. The same large GB controller-opening test remains excluded. The historical results below are retained to document the diagnosis; they are superseded for corrected saturation cases by this section and the refinement report.

![Saturation correction at unchanged physical scale](saturation_fix_overlays.png)

## Implemented fixes

1. **Held defaults behind empty optional slots.** `dgs_variable_bindings.py` now distinguishes an executable producer from an empty OEL/UEL/PSS slot. `dgs_to_blocks.py` resolves this per live signal, so unrelated unused slot-port diagnostics cannot suppress a receiver's exported `inc()` default. Held keys and their dependent expressions use the same final executable object before template duplication. A declared default is preserved; no value is invented. Live unresolved references remain public.
2. **Native classical machine selection.** The native probe found `TypSym.model_inp='cls'` for the classical case and `'det'` for the standard case. Earlier exports omitted this field, allowing a detailed flux model to be used for a classical source. The optional field is now decoded into `SynchronousMachineModelType`; the classical branch reuses the existing GENCLS two-state stator/rotor realization, applies native `xstr`, rated active-power scaling, acceleration time and damping, and exposes initialized native `pt`/`ve` ports. The electrical equation owner is the root block. Input commands remain on the right of defining equations so assembly does not mistake them for solved outputs. Older exports without the selector retain their previous detailed-model behavior; filenames do not select model order.
3. **Regression paths and event evidence.** The synchronous regressions now read the relocated `trunk/native_options_pf2024` fixtures and import their harness normally. The harness records the actual final runtime reference and controller output excursions, so a scheduled but ineffective event is visible.

## Earlier native waveform results (before saturation correction)

All comparisons use exact native exports and physical MW/MVAr/pu values. No response normalization, parameter fitting or operating-point recentering is used. The common comparison interval excludes 5 ms around fault application/clearance, with native duplicate event timestamps reduced to their final post-event sample. `summary.json` records the numerical results; `PROVENANCE.json` identifies API jobs and checked DGS hashes.

| Family | Evidence and outcome |
| --- | --- |
| ElmLod | 17 newly recorded native fault references and 17 completed VeraGrid trajectories. The physical fault changes native voltage by approximately 0.16 pu. Static contracts agree within approximately 2e-7 MW/MVAr. Maximum delayed/frequency-case P error at 1 ms is 0.0113 MW. |
| ElmGenstat / PPC | All 13 saved native option cases rerun after the ownership fix: 26/26 baseline/reference-step simulations complete to 1 s. Worst reactive-power response RMSE is 0.000741 MVAr. This uses the existing nominal-temperature benchmark, not the older 35 C study. |
| Classical ElmSym | Fresh export includes `model_inp`. Three machines retain six total rotor states. The native fault comparison completes to 0.4 s. Maximum G2 errors: 0.00665 MW, 0.000603 MVAr, 2.42e-6 pu. At 0.5 ms these fall to 0.00334 MW, 0.000299 MVAr and 1.23e-6 pu. |
| AVR / PSS | Four initial native baseline/fault pairs complete. After the ownership fix, the PSS fault maximum Q error falls from 1.646 MVAr to 0.1425 MVAr. Detailed standard and Amplidyne fault discrepancies remain approximately 0.165 MVAr and 0.00053 pu; these are not declared exact parity. |
| Mag-A reference | Native +0.01 pu reference step produces a response; the previous import applied 1.035 pu but its physical outputs stayed flat. After the fix, the physical response returns. Over the common 0.4 s interval, maximum errors are 0.0505 MW, 0.0643 MVAr and 0.000255 pu. |
| SCPT / load-flow-only | Both complete fresh native and local baseline/fault pairs. Baseline maximum Q errors are below 1e-5 MVAr. Fault maximum Q errors remain 0.1496 MVAr (SCPT) and 0.1649 MVAr (load-flow-only); these are recorded discrepancies, not exact-parity passes. |
| BESS / VSC | The existing five-second VSC event/recovery regression passes. BESS independent AC/DC-source mode remains explicitly unsupported. Coupled BESS still fails initialization with unresolved negative-sequence `vdneg/vqneg` quantities. The generic held-default fix does not establish its missing electrical/sequence model, and no BESS native waveform parity is claimed. |

![Representative native and VeraGrid event trajectories](trajectory_overlays.png)

## What remains open

- Small synchronous/AVR/PSS residual errors remain after the saturation correction and step refinement; exact waveform identity is not claimed. Use the follow-up results above rather than the superseded approximately 0.165 MVAr errors.
- BESS/VSC independent-source behavior, the coupled BESS sequence measurements, and the wider offshore/MMC network need additional implementation. Their failures remain visible rather than being converted into passing traces.
- ElmLod frequency-dependent behavior is exercised indirectly by the fault; a controlled frequency sweep is still needed. The high-voltage case is exported, but this voltage dip does not cross its upper threshold. Full frequency/upper-voltage and unbalanced-load coverage is not claimed.
- The classical reference uses held mechanical power and internal voltage. Controller-driven classical excitation/governor combinations are not validated by this case.
- This does not validate every model selector combination or manufacturer controller. Legacy machine files missing `model_inp` cannot certify their source model order.

## Tests

- Broad parser/RMS gate: **1,251 passed, 9 skipped, 1 deselected**, 174.06 s. The deselected large GB controller-opening test had already consumed over nine minutes in an earlier interrupted run; no pass is claimed for it. Its passive SVC checks are included.
- New load/classical trajectory and synchronous disturbance gate: **11 passed**, 12.08 s.
- Binding, duplication and synchronous disturbance gate: **22 passed**, 13.21 s.
- `git diff --check` passes. `TEST_RESULTS.json` records commands and scope.

The new tests repeat production parsing, physical construction, load flow, explicit initialization, event application and time integration. They compare against effective native disturbances; they do not merely assert archived pass flags. The optional-slot test also preserves a nonzero held default through normal template duplication.

## Artifacts and reproduction

- `native_*.py`: native job collectors, intended for the already configured PowerFactory VM100 fixture environment.
- `validate_synchronous.py`: production workflow runner; missing equipment and failed/truncated runs remain in its diagnostics.
- `classical_native/`, `maga_native/`, `synchronous_native/`, `additional_native/`: unchanged native inputs and reference traces.
- `classical_fixed/`, `classical_halfstep/`, `synchronous_fixed_fault/`, `maga_fixed.json`: results after the relevant fixes. Older baseline/fault/refinement directories are retained as before-fix evidence.
- `genstat_after_fix/`: all 26 final local traces, losslessly gzip-compressed. Its comparison manifest references the compressed files; NumPy reads them directly.
- `../native_contract_validation_20261113/elmlod_native/`, `elmlod_fault_comparison/`, `elmlod_halfstep/`: the new native load references and both local step sizes. Earlier flat native traces are not used as disturbance oracles.
- `summarize_parity.py` and `plot_parity.py`: numerical comparison and plot reproduction. Numerical and plotting dependencies were already installed; none were added.

From the repository root, repeat the end-to-end trajectory checks with:

```sh
.venv/bin/python -m pytest -q src/tests/FileFormats/PowerFactory/test_dgs_classical_native_trajectory.py src/tests/FileFormats/PowerFactory/test_dgs_load_native_trajectories.py src/tests/RMS/test_dgs_elmsym_disturbances.py
```
