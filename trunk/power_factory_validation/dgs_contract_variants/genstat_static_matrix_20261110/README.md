# Corrected static network and PPC trajectory comparison

## Changes

This work is isolated on `codex/genstat-option-coverage` in
`/home/pablo/.codex/worktrees/genstat-option-coverage/VeraGrid`.

1. **Import authoritative line parameters.** ElmLne now accepts optional native
   total `R1/X1/G1/B1` and `R0/X0/G0/B0`. Series values are ohms; shunt values
   are microSiemens. The values already include length and native parallel
   aggregation. The importer converts them on the connected bus voltage and
   system MVA base, and unpacks parallel circuits correctly. Explicit totals
   take precedence over approximate tower recomputation and supply the missing
   parameters for typeless cables. A line with neither a usable template nor
   complete totals now produces a specific missing-parameter warning.
2. **Preserve transformer clock in balanced calculations.** The transformer
   device exposes its signed fixed clock in from-to direction. The balanced
   compiler adds it to the effective phase angle and phase bounds; the polar
   RMS parameter mapping uses the same offset. Phase-domain winding models
   retain their existing connection/clock handling. A phase-forest flat start
   respects each island's slack reference, including 150-degree clocks; the
   older native AVR startup tests continue to pass.
3. **Re-export complete native fixtures.** The new native exporter copies the
   original fixture project and export definition, adds the real line fields,
   and produces a new set of 13 DGS variants. Original exports are retained.
4. **Align load-flow temperature assumptions explicitly.** The previous native
   study used `ComLdf.iopt_tem=3` at 35 C, while the exported electrical fields
   describe nominal line resistance and VeraGrid was not applying that native
   setting. This new benchmark disables the native resistance-temperature
   correction (`iopt_tem=0`) to compare the same declared electrical data.
   This is recorded per case in the manifest. Automatic import of the separate
   PowerFactory load-flow temperature-control settings is **not** implemented
   or claimed. The old 35 C trajectories remain distinct historical evidence.

The corrections use source parameters, not reconstructed/fitted parameters from
terminal powers. The earlier diagnostic reconstruction was used only to find
the source of the discrepancy. No manual measurement correction, reference
recentring or response scaling is used in the new simulations.

## Native evidence

Native job: `3c953b9953934db9ba8f7d123e0e9565`.
PowerFactory: 24.0.2.0. All 13 exports succeed. All 26 native baseline and
reference-step runs return zero for load flow, initialization and simulation.
Exact DGS inputs, hashes, settings, bus operating-point snapshots and native
CSV results are in `native/`.

The same 13 combinations cover all four exported PPC modes, automatic versus
explicit current-source selection, internal angle delay off/on, and both
Q-V measurement settings. The separate external-reference delay correction
from the first matrix remains applied.

`native_line_units_temperature_parallel.json` preserves an additional native
probe (job `97f2619fd3634e2b86b28b10e86085aa`). It confirms:

- R1/X1 units are ohms and G1/B1 units are microSiemens.
- Doubling nlnum halves native R1/X1 and doubles G1/B1. Consequently, each
  individually expanded VeraGrid circuit receives N times the exported series
  impedance and 1/N times the exported shunt admittance.
- The old study's temperature setting was 35 C with iopt_tem=3.

## Results

All 26 VeraGrid runs initialize, converge, remain finite and reach 1 s at a
1 ms Backward Euler step. The initial POI Q-reference discrepancy falls from
approximately 0.002689 pu in the old comparison to 0.000003954 pu. The initial
voltage-reference discrepancy falls to approximately 6.38e-8 pu.

| PPC mode | Previous Q-response RMSE (Mvar) | New Q-response RMSE (Mvar) | New final Q difference (Mvar) |
|---|---:|---:|---:|
| Q-V | 0.006942 | 0.00001555 | -0.00000802 |
| Voltage | 0.002005 | 0.00016856 | 0.00010402 |
| Power factor | 0.011274 | 0.00038409 | 0.00000740 |
| Reactive power | 0.010483 | 0.00074096 | 0.00002363 |

The previous/new columns compare different explicitly documented temperature
contracts, so they are not an isolated ablation of only the parser code.
Results are raw disturbance-minus-baseline comparisons; the separate gain
normalization diagnostic in `coverage.json` is not used for these numbers.


A small transformer equivalent-circuit residual remains: generator-side voltage
error is below 3e-5 pu, while POI voltage error is below 1e-7 pu. The new static
regressions retain these explicit tolerances rather than claiming exact static
or dynamic equivalence. Large disturbances and all untested option combinations
remain outside this particular 13-case benchmark.

## Validation

Established DGS/RMS suite plus line static-mapping checks:

```text
PYTHONPATH=src python -m pytest -q src/tests/FileFormats/PowerFactory \
  src/tests/RMS/test_dgs_native_initialization.py src/tests/RMS/test_dgs_v2_runtime.py \
  src/tests/RMS/test_line_virtual_tap_contract.py
551 passed, 4 skipped in 78.68 s
```

That collection preceded the final three targeted tests. The complete new
static test file was then run separately:

```text
PYTHONPATH=src python -m pytest -q src/tests/FileFormats/PowerFactory/test_dgs_static_native_parity.py
26 passed in 11.46 s
```

It covers native bus voltage/phase agreement on all 13 inputs, correct line
units, reversed clock direction, native parallel aggregation, and polar RMS
clock mapping. `git diff --check` passes.

## Reproduce

Use the repository Python environment, `PYTHONPATH=src` and a writable
`NUMBA_CACHE_DIR` as needed:

```sh
python trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/genstat_static_matrix_20261110/native \
  --output trunk/power_factory_validation/dgs_contract_variants/genstat_static_matrix_20261110/veragrid \
  --step .001
python trunk/power_factory_validation/dgs_contract_variants/summarize_genstat_option_matrix.py \
  trunk/power_factory_validation/dgs_contract_variants/genstat_static_matrix_20261110
```

The native collector is `../pf_export_genstat_static_matrix.py`. Original
partial exports cannot be repaired merely by the parser: re-export their
missing line parameters. The old diagnostic files and before-fix traces remain
under `../genstat_option_matrix_20261110/`.
