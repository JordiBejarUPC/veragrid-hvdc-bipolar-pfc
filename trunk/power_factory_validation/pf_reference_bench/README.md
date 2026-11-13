# PowerFactory reference bench

One script that, for **one project and one study case**, produces in **one PowerFactory session** every reference
VeraGrid needs to judge a DGS import against PowerFactory. The DGS, the parameter values, the load flow, the initial
state and the RMS traces all come from the same definition, the same case and the same load flow.

Sibling of `../dgs_contract_variants` (Marina's native-option exporter), whose binding setup, `ComExport` options and
`IntMon.vars` handling it follows.

## Files

| File | Purpose |
| --- | --- |
| `pf_reference_bench.py` | The bench. `--dry-run` lists the case, export commands, candidate buses and setpoints, and changes nothing |
| `gen_definition_from_parser.py` | Generates the export-definition variables from the parser's own classes (`DgsCircuit.ELEMENT_CLASS_BY_KIND`, `properties_list`) |
| `export_definition_vars_parser.json` | Its output: the standard definition plus every field the parser declares for the T4_RMS, T4_EMT and GB tables; `..._report.json` lists what was added per monitor |
| `excluded_attributes.json` | Parser fields measured as invalid in PowerFactory (`EXPORT_ATTRIBUTE_INVALID`); the generator never adds them |
| `bench_gb.json`, `bench_t4_rms.json` | Case configuration: study case, export command, attributes, signals and the three runs' events |

Project and definition names come from the command line, never from these files, because they belong to the local
PowerFactory user.

## Usage

Windows, PowerFactory 2025 SP4 with its Python 3.11 binding (`--install` changes the installation folder). The project
is its full name or its path under the user; the definition is the standard export definition the copy is made from:

```powershell
python pf_reference_bench.py --config bench_gb.json --project "GB Reduced Model.IntPrj" --definition-source "<standard DGS export definition>" --tag <fresh tag> --output <new folder> --dry-run
python pf_reference_bench.py --config bench_gb.json --project "GB Reduced Model.IntPrj" --definition-source "<standard DGS export definition>" --tag <fresh tag> --output <new folder>
```

Regenerate the definition whenever `src/VeraGridEngine/IO/dgs/dgs_objects.py` changes, from an environment where that
VeraGridEngine is importable (the generation is idempotent, so the committed output can be its own base):

```bash
python gen_definition_from_parser.py export_definition_vars_parser.json export_definition_vars_parser.json A.dgs B.dgs
```

Vector cells become the vector attribute once, because PowerFactory exports a vector's size and cells by itself.

## Outputs (one folder per run, never committed: `../.gitignore` excludes `*.dgs` and `*.csv`)

`<name>.dgs`, `definition.json`, `load_flow.json`, `parameter_oracle.json` (`ElmDsl.ExportToFile` name -> value table
of every calculation-relevant DSL model), `initial_state.json` (after `ComInc`), three runs
`run_<n>_<kind>.json/.csv`, and `manifest.json` (sha256 of every output, config and script, return codes, failed step).

Runs, each with its own `IntEvt` folder (`ComInc.p_event`) and its own `ElmRes`, so the case's own events are never used:

1. `flat`: no event. The drift reference: a VeraGrid drift is a defect only where it departs from this trace.
2. `step`: a small setpoint step (`EvtParam`), documented in the configuration (`reason`).
3. `short_circuit`: three-phase fault on one bus, cleared after `duration`.

The case's own `ComInc` settings (network representation, step size) are kept unless the configuration sets `dtgrd`;
`tstart` is set to 0.

## Recipe

- **Dedicated copies only.** The project and the export definition are copied with the run tag
  (`VeraGrid Bench <name> <tag>`, `VeraGrid Bench Def <name> <tag>`); the originals are never activated for writing
  nor modified. PowerFactory truncates `loc_name` to 40 characters: check a copy's real name before referencing it.
- **One PowerFactory process.** The script stops if another PowerFactory or powerfactory-python process runs.
- **No IP-restricted models.** Projects, definitions or DSL types matching `FORBIDDEN` are refused.
- **Never overwrite.** The output folder and the tagged copies must not exist; use a fresh tag per run.
- **UNKNOWN with its reason.** An attribute PowerFactory cannot give is written as `{"UNKNOWN": reason}`, never 0.
- **Licence window.** Each step writes its JSON and `manifest_partial.json` as soon as it finishes; the flat run and the
  initial state come before the oracle. Run it under a hard time limit when the licence is reserved: a cut leaves
  every finished step on disk.

## Benches produced (13 November 2026, PowerFactory 2025 SP4)

Produced by this script before the typing pass and the `--project`/`--definition-source` arguments (sha256 cf9244b3;
an AST comparison shows that only `find_project` and `main` changed since), with the definitions noted below.

| Bench | Definition | Codes | Notes |
| --- | --- | --- | --- |
| GB Reduced Model, Case 01 | standard | load flow, export, 3 x (init, sim): all 0; oracle 692 DSL models | DGS identical to `src/tests/data/grids/DGS/gb_reduced_complete_static_dynamic.dgs` (41 tables); flat run flat (max deviation 1e-4 pu in 2 s); PF leaves 220 buses, 119 ElmSym and 97 ElmGenstat out of the calculation |
| T4_RMS_CSC_Simple_mdlWIP | parser-generated (regex version, parser at 069fa65c5) | all 0; oracle 37 | flat run NOT flat: PF reports non-negligible derivatives after `ComInc` and the AC voltages swing before settling elsewhere; the case itself starts at -1 s. With this DGS, origin imports T4_RMS |

These are references, not fixtures. Which outputs become test fixtures is decided when a comparator uses them; tests
under `src/tests` never read `trunk/`.
