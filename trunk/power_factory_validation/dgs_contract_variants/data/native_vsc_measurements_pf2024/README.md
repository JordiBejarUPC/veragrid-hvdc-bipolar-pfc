# Native VSC measurement-complete export

Captured on 2026-11-10 from the dedicated PowerFactory 2024 offshore-wind
fixture project. The DGS file is an untouched native ComExport result, returned
with code zero. Its export definition includes `ElmPhi__pll`, `StaPqmea`, and
instance lookup matrices. Earlier fixture exports omitted those measurement
classes, leaving their composite references blank.

`manifest.json` records the job, study case, file hash, native measurement
settings, table counts and warning categories. Every pointer resolves and every
header column and FID is unique. PowerFactory reports empty optional identifier
attributes; there are no EXPORT_* warnings or export errors. Nothing in the
DGS text has been patched.

## Import findings

- The onshore PLL is an active ElmPhi__pll with Kp=30 and Ki=3, measured at the
  converter AC terminal. It supplies cosphi/sinphi through exact connector
  ordinals to the converter's cosref/sinref commands.
- The RMS current-controller definition intentionally omits its frame's graphical
  sinr/cosr input pins. The PLL therefore needs early construction for equipment
  consumers even when it has no executable DSL consumer.
- The PLL is materialized with two states and its exported gains. It shares the
  converter's physical AC voltage-angle input; it is not a terminal-angle alias.
- The onshore half-bridge MMC has mdc fixed at one (PF2024 PWM technical reference
  sections 1.3 and 5.2). Full-bridge MMCs accept an explicit mdc command or hold its native initialized
  value when their slot omits that input; see the sibling toggle corpus.
- The onshore controller now assembles and attaches to Conv_Onshore. This is
  graph/assignment evidence, not PowerFactory trajectory equivalence.
- The offshore PLL is explicitly out of service and is labelled EMT only.
  Offshore magnitude/frequency control and wind-turbine sapprox2 remain gaps.
  Chopper/valve behavior and a complete network trajectory are not validated.

## Reproduction

Run `export_vsc_measurements.py` beside `vsc_measurement_definition.json` with
PowerFactory 2024's Python 3.12. Both files are in
`trunk/power_factory_validation/dgs_contract_variants`. The script reads the
dedicated source project, creates a temporary export definition, exports to
`output/`, records native settings/results, and deletes the temporary definition.
It does not edit network elements. Inspect `ok`, `code` and export warnings
before accepting another captured file.

## Validation

The full PowerFactory parser regression suite passed on this worktree:
**483 passed, 4 skipped** (final parser/slicing/native AVR initialization command
in INITIALIZATION_CHECKPOINT_20261110.md). The new tests cover native byte integrity, retained
measurement settings, source-port mapping independent of cable labels,
stateful PLL gains/initialization, negative connector rejection, half/full-bridge
command differences, and actual native onshore template assignment.

`import_audit_20261110.json` records the actual converter activation, physical
inputs, PLL states/parameters, fixed DC bias and remaining import diagnostics.
This audit deliberately does not claim initialization or trajectory agreement.

From the repository root (using an environment with the project's dependencies):

```bash
PYTHONPATH=src python -m pytest -q src/tests/FileFormats/PowerFactory
PYTHONPATH=src python trunk/power_factory_validation/dgs_contract_variants/audit_vsc_measurements.py trunk/power_factory_validation/dgs_contract_variants/data/native_vsc_measurements_pf2024/vsc_complete_measurements.dgs --output /tmp/vsc-measurement-audit.json
```

## Updated initialization evidence

See INITIALIZATION_CHECKPOINT_20261110.md and the latest initialization JSONs.
The baseline VSC passes projection and one step, while full-network equilibrium
remains incomplete. Native BESS ComInc=0 includes explicit inconsistent-startup
messages; balanced native initialization fails. Five complete topology/control toggle exports are in native_vsc_toggle_pf2024;
three modulation exports are in native_vsc_modulation_pf2024. Rectangular
modulation now passes projection and one step with the selected native voltage gain.


### Offshore magnitude/frequency contract

`powerfactory_offshore_contract_20261110.json` records native ComInc=0 and
internal voltage/modulation outputs for both converters. Reproduce with
`pf_offshore_contract_reference.py` through the API job runner. The offshore
converter uses Pm_in/f0, i_acdc=0, and stationary reference cos=1/sin=0 despite
its disabled EMT PLL. The new polar equipment equations preserve the internal
startup voltage angle and integrate frequency deviation; the offshore root now assembles with its fixed native RMS reference, while
static mode 0 still prevents converter activation. No native
trajectory parity is claimed for this interface.


### Current output units

`powerfactory_current_units_20261110.json` confirms nonzero native current
outputs for all unit selectors, with a temporary onshore meter deleted after
use. Reproduce using `pf_current_meter_units_reference.py`. Mode 0 is kA,
mode 1 is the connected equipment current rating and mode 2 is kA/Inom.
Both AC measurement construction paths now use this distinction; DC meter
scaling remains outside this change.
