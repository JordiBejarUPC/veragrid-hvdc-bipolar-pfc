# PowerFactory DGS contract variant fixtures

This folder stages native PowerFactory exports used to validate VeraGrid's DGS
dynamic-model options. Each pair must come from the same PowerFactory model in
an isolated project, changing exactly one option in its model dialog between
exports. Do not treat a hand-edited DGS file as a native reference.

## First pair: VSC modulation contract

Create one small VSC case. Export its baseline, change only the relevant menu
selection, and export it again. Record the exact dialog label and selected value
for both exports; do not infer that the option changes the composite topology.

| Export | PowerFactory selection | Question to answer from DGS |
| --- | --- | --- |
| `vsc_modulation_option_off.dgs` | Modulation-factor option deselected | Which fields, references, or equations encode this choice? |
| `vsc_modulation_option_on.dgs` | Same option selected | Which values differ from the baseline? |

Keep the static network, operating point, physical VSC type, and all other
dynamic-model settings the same. Record the exact PowerFactory version,
project name, study case, active network, option name and value, export settings,
and a SHA-256 digest for each DGS. Compare the exports before deciding whether
the choice lives in an `ElmDsl` parameter, `BlkDef` definition, `BlkSlot`
reference, `ElmComp` relation, or another row.

After downloading both exports to Ubuntu, compare their DGS table fields:

```bash
python3 compare_exports.py vsc_modulation_option_off.dgs vsc_modulation_option_on.dgs
```

The report keys rows by table and exported FID. If PowerFactory renumbers FIDs
between exports, inspect the reported added and removed rows by object name and
reference before interpreting them as model changes.
The VM100 installation observed on 9 November 2026 is PowerFactory 2024;
the existing HVDC VSC fixtures in `src/tests/data/grids/DGS/` were exported
from PowerFactory 2025 SP4. Compare the DGS schema and contracts explicitly
rather than assuming those versions export identical rows.

## Import acceptance checks

1. Parse both native exports without dropping the rows that carry the selected
   option or their physical equipment relations.
2. Preserve the exported option and choose the appropriate behavior from its
   actual field value or reference, not a display name or fixture identity.
3. Build an executable runtime template for each supported selection. Any
   modulation initializer must follow the exported option and exact
   dependencies, if that is what the native exports establish.
4. Preserve the physical device binding and check the initial RMS residual
   and expected controller outputs against the PowerFactory case.
5. Retain the untouched export and provenance with the regression test.

## Other device families

VeraGrid already has DGS runtime adapters with structural contract checks for
`ElmSym` (synchronous machine), `ElmGenstat` (static generator), and `ElmSvs`
(static var system), as well as `ElmVsc`/`ElmVscmono`. These are candidates for
later one-option-at-a-time pairs when PowerFactory exposes a relevant model
selection. Do not assume the VSC modulation choice applies to the other
families.

## VM100 execution status

On 9 November 2026, the compute API was reachable and authenticated, and a
read-only API job confirmed PowerFactory 2024 and its Python 3.12 binding. A
PowerFactory GUI process was already running. Its operator was unknown, so no
new engine session, project mutation, or export was attempted. Once the session
is free, run one isolated export through the API, place its `.dgs` under the
job's `output/`, download `result.zip` to Ubuntu, and validate it before
building the second case.
