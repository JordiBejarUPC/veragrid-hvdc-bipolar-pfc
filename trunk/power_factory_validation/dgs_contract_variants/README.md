# Native PowerFactory model options: export and validation

## Result — 9 November 2026

Ten native DGS fixtures are saved in
`src/tests/data/grids/DGS/native_options_pf2024/`. Its README describes coverage,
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
