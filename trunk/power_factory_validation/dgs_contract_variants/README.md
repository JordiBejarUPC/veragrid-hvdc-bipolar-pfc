# Native PowerFactory model options: export and validation

## Result — 9 November 2026

Ten native DGS fixtures are saved in
`../../native_options_pf2024`. Its README describes coverage,
parser fixes and remaining runtime gaps; `manifest.json` records exact source
provenance and hashes, and `import_audit.json` records current import diagnostics.
The set includes four synchronous-machine/AVR/PSS study cases and six BESS
exports, including five independently changed converter/DSL options.

These are real PowerFactory menu/model parameters, not choices inferred from
VeraGrid adapter names. In particular, `va_mode` selects a DSL equation branch;
`i_ctrl`, `i_mod`, and `iVIsource` select built-in converter behavior.

## Native export procedure

Use Windows Python 3.12 with the licensed PowerFactory 2024 installation. Run
when the engine is available; this script does not terminate GUI sessions.
The current PowerFactory user must contain `Nine-bus System` and
`BESS_GridFormingNidec_AD9K_mod`.

Copy `export_native_fixtures.py` and `export_definition.json` together onto the
host. From the desired output working directory:

```powershell
& 'C:\Program Files\Python312\python.exe' .\export_native_fixtures.py --tag 20261109 --output .\output
```

The script creates or reuses **dedicated** project copies named
`VeraGrid DGS Fixtures nine_bus <tag>` and `VeraGrid DGS Fixtures bess <tag>`.
Use a fresh tag to reproduce from original source projects without reusing a
previously edited fixture copy. It creates a separate export-definition folder,
importing the installed `DGS Export Definitions 7.pfd` when needed. This bundled
object is an `IntFolder`, not a project.

The native export command uses:

- `ComExport.dgsVer = V7.00`
- `ComExport.dgsFormat = ASCII File`
- `ComExport.pPer = <dedicated export-definition folder>`
- `ComExport.addoptions = /external`
- `ComExport.fFile = <absolute output path>`

`/external` brings referenced global-library definitions into the file. The
expanded monitor definitions include DSL equations, symbol vectors, graphical
connections and VSC options missing from the standard monitor set. A vector
attribute automatically exports its size and cells; requesting individual cells
again causes duplicate headers and must be avoided.

The `ElmGenstat` monitor must include `e:uk` and `e:Pcu` when exporting RMS
voltage-source models (`iSimModel=2`). These are the equipment's internal series
reactor impedance in percent and copper losses in kW (PowerFactory 2024 Static
Generator Technical Reference, section 6.2). They are separate from external
`ElmSind` reactors. The JSON definition includes both fields. When reusing an
export-definition folder in PowerFactory, update its `ElmGenstat` `IntMon.vars`
as well; changing this JSON does not alter an already installed monitor.
Re-export the original project and check that both columns and actual values
appear in each source row. Older files without those columns do not establish
that the internal impedance is zero.

For converter variants, select the **active calculation-relevant** converter,
not the first object found recursively in the project: that may be a template
copy unused by the active network. Each changed value is restored in `finally`.
The exporter writes `provenance.json` and fails on nonzero export return codes.
Export success alone is not simulation validation.

This saved exporter ran successfully on VM100 in job
`652ed8e645cb46f48f69d310676d3d0b`; its downloaded DGS outputs are the tracked
fixtures. API authentication stays outside this repository. The gateway accepts
a ZIP job containing a PowerShell entry point and these two files, with
`output/**` selected for retrieval. Download the successful job's result archive
and verify its contents before updating the fixture manifest.

## Compare and audit on Ubuntu

```bash
python3 trunk/power_factory_validation/dgs_contract_variants/compare_exports.py BEFORE.dgs AFTER.dgs --match-paths
PYTHONPATH=src .venv/bin/python trunk/power_factory_validation/dgs_contract_variants/audit_native_fixtures.py src/tests/data/grids/DGS/native_options_pf2024 --output /tmp/dgs-import-audit.json
.venv/bin/python -m pytest -q src/tests/FileFormats/PowerFactory
```

The comparison normalizes native FIDs and every pointer by object hierarchy.
Ambiguous paths and cyclic folder references fail explicitly. Without
`--match-paths`, comparison uses exported FIDs, which PowerFactory may renumber
between otherwise equivalent exports.

## Next implementation work

1. Resolve native graphical connector indexing and From/Goto-to-root routes
   using the saved native examples; retain exact equipment and slot identity.
2. Add converter equipment equations/initializers for supported `i_ctrl`,
   `iVIsource`, and `i_mod` values; retain unsupported-mode diagnostics elsewhere.
3. Validate load-flow initialization and RMS trajectories against PowerFactory
   for both states of each option. A parsed selector does not prove a validated
   physical model.
4. Extend paired native coverage to static generators, SVCs and other families
   as their specific options are implemented. This corpus is not exhaustive.

## ElmVsc / ElmGenstat extension — 10 November 2026

A second corpus at `src/tests/data/grids/DGS/native_equipment_options_pf2024/`
contains **19 additional native exports**: three baselines and sixteen exact
single-field variants. Its README and `import_audit.json` document dropped
Genstat model selectors, parallel-unit fallback behavior, unsupported controller
DSL and VSC control-mode limitations. An RMS winding-dispatch crash exposed by
the native VSC network was fixed and regression-tested.

`export_equipment_options.py` with `equipment_options.json` reproduces these
exports in the dedicated PowerFactory projects. `audit_equipment_options.py`
compares their fields and exercises full RMS import. Its report explicitly
separates a completed import call from a successfully assembled physical model.

### Follow-up: delay and native assembly

The equipment corpus now contains **22 exports**, including three Genstat delay
fixtures reproduced by `genstat_delay_options.json`. Genstat model selectors are
now preserved; the current audit and corpus README supersede the earlier
selector-loss findings. The dated original-corpus audit records clean catalogue
assembly after BESS ownership and AVR pin/empty-slot repairs. Full physical
validation remains incomplete; see `review_mrosesgh_20261110.md` for the current
AVR initialization residual and unsupported converter/controller contracts.

## Follow-up implementation

Genstat selectors and metadata are now retained. Current, impedance and power
fallback laws follow the selected model for every declared parallel unit;
unavailable voltage-source/reference modes and unresolved automatic selections
remain inactive with diagnostics. Native `picontrol`/`picontrol_const` parsing
now includes output limiting and integral-state freezing.

`lookup_exports.json` adds the native ElmDsl `matrix` and `matrix2` fields to
two additional exports under `src/tests/data/grids/DGS/native_lookup_pf2024/`.
The parser preserves the instance payload and associates internal array names
with their column pairs. Interpolation and propagation of table references
through nested controller macros remain open work.

### Genstat protection and voltage-source follow-up

`native_genstat_protection_pf2024` adds native voltage/reactor/protection fields,
protected source-law variants and an isolated two-bus benchmark with PowerFactory
fault traces. Genstat now supports positive-sequence voltage-source equations and
umin blocking with uonthr/Tondelay reconnection. See that corpus README for exact
validation scope and the failed native constant-power zero-voltage case.

The AVR runtime audit now includes successful algebraic projection and a finite,
converged first step. The state-alias and summation-sign parser fixes are described
in `review_mrosesgh_20261110.md`; residual machine equilibrium drift remains visible
in the audit.

## BESS/VSC initialization and complete toggle exports — 2026-11-10

The native_vsc_measurements_pf2024 corpus retains the native PLL and P/Q meter
instances missing from earlier exports. Native_vsc_toggle_pf2024 adds five
complete exports, including two-level, full-bridge and current-controller-flag
variants. Those three native-valid contracts pass VeraGrid algebraic projection
and one 1 ms step; full-network state equilibrium remains incomplete. The
independent-source toggle is a negative fixture: its unchanged controller also
fails native initialization. See the corpus READMEs for scope and provenance.

Use audit_converter_initialization.py to distinguish import coverage, explicit
startup, nonfinite Jacobians, projection, state equilibrium and the first step.
Native BESS source checks are reproducible with pf_bess_initialization_reference.py;
native VSC startup uses pf_vsc_initialization_reference.py. The BESS source has
reported startup inconsistencies in unbalanced mode and fails native balanced
initialization. A successful native return code alone is not equilibrium evidence.

The native_vsc_modulation_pf2024 corpus adds three modulation-menu exports.
Rectangular two-level modulation now selects sqrt(6)/pi in startup and runtime,
matching the native pi/4 command ratio and passing projection plus one step.
No-modulation operation remains unsupported; its native negative case also
automatically changes i_acdc. Source restoration and every observed field change
are recorded. The final parser/slicing/native AVR initialization run passed
483 tests, with 4 skipped.


## Validation layout

Regression tests live under `src/tests/FileFormats/PowerFactory` and `src/tests/RMS`.
Validation scripts remain in this trunk directory; new native export corpora and
numerical simulation evidence remain in `data/`. Image artifacts are not generated.
Some checks reuse older shared DGS fixtures under `src/tests/data/grids/DGS`.

The event experiment is documented in
`data/vsc_event_validation_20261110/README.md`; numerical comparison is provided
by `compare_vsc_event_response.py`.


## Isolated MMC startup checkpoint

The native [isolated MMC case](data/native_mmc_isolated_pf2024/README.md) retains
both converter controllers and a known offshore load. Its startup report records
successful algebraic projection after correcting graphical initialization
ownership, and the remaining state-equilibrium failure. The outstanding
static/RMS no-load-loss contract must be resolved before accepting an MMC event
comparison. The native probe `pf_mmc_pc_reference.py` uses the existing `PC`
account with `/engine`; it requires company-network access.


## Actual DGS field-presence study, 12 November 2026

The raw-table scan in `study_dgs_field_presence.py` covers 171 saved DGS files
without invoking the importer or supplying its defaults. Results are in
`data/native_field_presence_20261112.json`; examples retain file hashes and line
numbers. Table counts below refer only to files containing actual rows for that
class, not empty tables or absent devices.

| Field | Populated class tables | Tables omitting the column |
|---|---:|---:|
| ElmVsc.i_ctrl | 26 | 1 |
| ElmVsc.phisetp | 26 | 24 |
| ElmVscmono.i_mod | 8 | 2 |
| ElmGenstat.iDelay | 61 | 15 |
| TypLod.lodst and the other added RMS fields | 64 | 49 |
| TypSym.isat and the added saturation fields | 41 | 34 |

For all selected fields, this corpus contained no blank, `*`, or truncated
cells. Those representations remain defensive parser cases, not behavior
observed in these saved native parameter exports.

The controlled native option matrices show that disabling a feature does not
remove its attributes from the chosen export definition:

- All five VSC topology/controller/source variants have identical ElmVsc column
  lists. Td/Tq/Kd/Kq remain numeric with i_ctrl=0; the two-level case still
  exports mmcCmod=10000 and NmmcSM=200.
- All three modulation variants retain the same columns for i_mod=0/1/2.
- All 13 enriched Genstat option cases retain the same ElmGenstat columns;
  Tdelay=0.02 is exported with both iDelay=0 and iDelay=1.
- All 15 typed-load cases retain the same TypLod RMS columns, including the
  fully static lodst=100 case. The typeless case has no TypLod object.

There is a direct export-definition comparison for the same offshore project
and study case. The earlier measurement export omits phisetp while retaining
control modes i_acdc=0 and 3. The phase-control export adds only e:phisetp to the
variable definitions and contains phisetp=0 for both converters. Its manifest
explicitly records that the native network and selectors were unchanged.

Therefore fields can be absent from real DGS files. The evidence points to
selected export columns as the cause in the matched export, rather than a
parameter automatically disappearing when its PowerFactory dialog control is
inactive. The other cross-file omissions are observed facts; assigning each
one a cause would require its original export settings and PowerFactory version.
A file may omit data needed for faithful RMS reproduction without being an
invalid DGS file. Absence alone does not establish that a model option was off.

The study uses saved source exports. A fresh API experiment was unavailable
because DESKTOP-5D08EBM.local did not resolve from this machine.
