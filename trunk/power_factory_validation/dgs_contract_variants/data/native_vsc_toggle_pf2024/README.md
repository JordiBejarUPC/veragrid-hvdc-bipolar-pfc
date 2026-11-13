# Complete native VSC toggle fixtures — 2026-11-10

Five untouched PowerFactory 2024 / DGS 7 ASCII exports from the dedicated HVDC
fixture project. Unlike the earlier equipment-option exports, these retain the
native PLL and P/Q meter objects required to assemble the onshore converter.
The four variants each change exactly one exported field relative to the new
baseline. No DGS text has been patched. See manifest.json for hashes and job ID,
and vsc_toggle_provenance.json for the complete export and initialization logs.

| File | Native change | PF initialization | VeraGrid onshore contract |
| --- | --- | --- | --- |
| vsc_baseline.dgs | Half-bridge MMC, external dq modulation | 0 | Assembled; mdc=1 |
| vsc_two_level.dgs | vsctype=0 | 0 | Assembled; no MMC bias input |
| vsc_full_bridge.dgs | vsctype=2 | 0 | Assembled; absent mdc held at initialized DC span / nominal cell voltage |
| vsc_current_controller.dgs | i_ctrl=1 | 0 | Assembled; exact Pmd/Pmq wires select external modulation |
| vsc_independent_sources.dgs | iVIsource=1 | 2 | Unsupported, inactive; unchanged native controller is also incompatible in PF |

## What the toggles established

- An unconnected full-bridge bias is not a mandatory missing controller wire.
  Native initialization sets Ucap=300 kV and mdc about 0.974. Holding that
  initialized bias differs from the half-bridge constraint mdc=1, whose cell
  voltage initializes from the actual DC terminal span.
- The integrated-current-controller flag alone does not select current-reference
  equations when Pmd/Pmq are the actual external inputs. We allow that exact
  modulation family only when no id_ref/iq_ref wires are connected. Native PWM
  technical reference section 5.1 documents the input families. This does not
  implement the internal PI current controller for current-reference contracts.
- Changing to independent sources without adapting this controller fails native
  initialization (code 2, controller outputs uninitialized). It remains useful
  as a negative contract fixture. The export itself succeeds with code 0.

## Validation limits

Full-bridge, two-level and current-controller-toggle imports each converge in
algebraic projection (maximum residual about 1.9e-7) and complete one finite,
converged 1 ms Backward Euler step. Their saved *_initialization_20261110.json
reports distinguish that result from state equilibrium, which is NOT achieved.
The full network still lacks the offshore magnitude/frequency control contract
and wind-turbine sapprox2 models. No trajectory parity claim is made.

import_audit_20261110.json records actual activation and remaining import gaps.
Tests verify native hashes, complete meter counts, exact one-field differences,
command-wire selection, full-bridge bias ownership and the incompatible variant.

## Reproduction

Run export_vsc_toggle_measurements.py beside vsc_measurement_definition.json
using PowerFactory 2024 Python 3.12. The script temporarily changes only the
onshore selector for each case, records ComInc and ComExport output, and restores
selectors and export-command settings in finally. Both files are under
trunk/power_factory_validation/dgs_contract_variants.

Use audit_vsc_measurements.py for assignment and audit_converter_initialization.py
for numerical startup. The latter exits nonzero unless complete steady validation
criteria pass, even when projection and the first step pass.
