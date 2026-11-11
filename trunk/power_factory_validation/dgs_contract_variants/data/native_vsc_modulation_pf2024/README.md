# Native two-level modulation options — 2026-11-10

Three untouched PowerFactory 2024 / DGS 7 exports retain the complete native
PLL and P/Q measurements. manifest.json records hashes and job ID; the complete
native log is native_modulation_provenance.json. The source baseline is the
onshore two-level converter with external Pmd/Pmq modulation commands.

| Native selection | PF initialization | Observed changes | Import support |
| --- | --- | --- | --- |
| i_mod=0 | 0 | Baseline | Sinusoidal voltage gain sqrt(3/8) |
| i_mod=1 | 0 | Exactly i_mod | Rectangular voltage gain sqrt(6)/pi |
| i_mod=2 | 1 | i_mod plus automatic i_acdc: 3 to 2 | No-modulation control remains unsupported |

For the same terminal operating point, native rectangular Pmd and Pmq are each
exactly pi/4 of their sinusoidal values. The importer now applies the selected
fundamental voltage factor to BOTH runtime equations and initialization in
monopolar and three-terminal two-level adapters. The gain parameter is physical;
menu selection remains in the DGS interface layer. The i_mod field is inactive
for MMC topology, which uses sinusoidal fundamental-frequency modulation.
This does not validate saturation/overmodulation trajectories or implement the
no-modulation control family.

The third export is a negative case, not a clean single-field pair. PowerFactory
automatically changes the load-flow control mode when no modulation is selected,
and this network then fails native initialization. That automatic change is
recorded in the manifest and explicitly tested. The dedicated source project
was restored to i_acdc=3; source_restoration_20261110.json records the before/after
settings. The exporter now snapshots and restores i_acdc as well as menu selectors.

## Verification

Tests check byte hashes, all recorded field changes, the native pi/4 ratio,
topology-specific selection, initialization and perturbed runtime voltage gains
for both two-level adapters, and actual onshore controller attachment.
rectangular_initialization_20261110.json records successful algebraic projection
(residual 1.891e-7) and one finite, converged 1 ms step;
its state-equilibrium and import-gap fields govern the larger validation scope.
No full-network equilibrium or PowerFactory trajectory parity is claimed.

## Reproduction

Run export_vsc_modulation_measurements.py beside export_vsc_toggle_measurements.py
and vsc_measurement_definition.json under PowerFactory 2024 Python 3.12. The
scripts live in trunk/power_factory_validation/dgs_contract_variants. Generated
exports remain native bytes; use compare_exports.py to inspect all field changes.

The independent native_equation_oracle_20261110.json also confirms the selected
voltage gain on both dq axes using actual native internal voltage outputs, and
confirms native equipment-base id/iq power identities. Its selectors are restored
in the recorded result. Reproduce it with pf_vsc_modulation_equation_reference.py.
