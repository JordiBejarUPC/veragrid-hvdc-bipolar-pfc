# PowerFactory DGS contract variant fixtures

This folder stages native PowerFactory exports used to validate VeraGrid's DGS
dynamic-model options. Each pair must come from the same PowerFactory model in
an isolated project, changing exactly one option in its model dialog between
exports. Do not treat a hand-edited DGS file as a native reference.

## First pair: a dynamic-model dialog option

Use one existing PowerFactory dynamic model with a selectable option. Export its
baseline, change exactly one choice in its model dialog, and export it again.
Record the exact dialog label and selected value for both exports. The option
may change an instance parameter, a model definition, or a reference; establish
which from the native exports.

| Export | PowerFactory selection | Question to answer from DGS |
| --- | --- | --- |
| `model_option_0.dgs` | First documented menu selection | Which fields, references, or equations encode this choice? |
| `model_option_1.dgs` | Second documented menu selection | Which values differ from the baseline? |

Keep the static network, operating point, physical device type, and all other
dynamic-model settings the same. Record the exact PowerFactory version,
project name, study case, active network, option name and value, export settings,
and a SHA-256 digest for each DGS. Compare the exports before deciding whether
the choice lives in an `ElmDsl` parameter, `BlkDef` definition, `BlkSlot`
reference, `ElmComp` relation, or another row.

After downloading both exports to Ubuntu, compare their DGS table fields:

```bash
python3 compare_exports.py model_option_0.dgs model_option_1.dgs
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
3. Select the correct model equations and initializer for each supported
   selection, based on the exported option and its actual dependencies.
4. Preserve the physical device binding and check the initial RMS residual
   and expected controller outputs against the PowerFactory case.
5. Retain the untouched export and provenance with the regression test.

## Other device families

VeraGrid already has DGS runtime adapters with structural contract checks for
`ElmSym` (synchronous machine), `ElmGenstat` (static generator), and `ElmSvs`
(static var system), as well as `ElmVsc`/`ElmVscmono`. Their attached `ElmDsl`
models can have their own option selectors. Make one-option-at-a-time pairs
for each distinct behavior that the parser supports.

## VM100 execution status

On 9 November 2026, the compute API was reachable and authenticated, and a
read-only API job confirmed PowerFactory 2024 and its Python 3.12 binding. A
PowerFactory GUI process was already running. After the operator reported that
the session was free, a read-only Python-engine project inspection job was
attempted. It timed out after 120 seconds without returning a project list.
The original GUI process remained running, and a subsequent process check found
no Python process started at the time of the timed-out job. No project mutation
or DGS export was performed. The GUI process must be closed cleanly by its
operator before retrying an isolated engine job. Then export one option state
through the API, place its `.dgs` under the job's `output/`, download
`result.zip` to Ubuntu, and validate it before exporting the second state.

The operator subsequently requested termination of that exact GUI process.
An API job checked its PID, executable name, and start time before calling
`Stop-Process`, but Windows returned **Access denied**. The compute gateway
account therefore could not close that desktop process. The operator then
closed PowerFactory in the Windows session. A subsequent read-only API job
confirmed that no `PowerFactory.exe` process remained, and an isolated Python
engine successfully listed the current user's top-level projects.

The `BESS_GridFormingNidec_AD9K_mod` project contains `ElmVscmono`, `ElmComp`,
and `ElmDsl` objects. A read-only inventory found a `Virtual Admittance`
`ElmDsl` with parameter names `xv, rv, f1, va_mode` and values
`0.1, 0.01, 50.0, 0.0`. This is a candidate selector; its dialog meaning and
alternate value still need confirmation before changing it. No project was
modified and no DGS was exported.

A separate read-only PowerFactory API inspection of all three `ElmVscmono`
objects in this project verified native converter dialog options:

| PowerFactory attribute | PowerFactory description | Values observed |
| --- | --- | --- |
| `i_ctrl` | Use integrated current controller | `0` on all three |
| `i_mod` | Modulation | `0` on all three |
| `i_acdc` | Control mode: Vac-phi, Vdc-phi, PWM-phi, Vdc-Q, P-Vac, P-Q, Vdc-Vac, P-cos(phi), Vdc-cos(phi) | `0` or `4` |
| `vsctype` | Converter type: two-level, half-bridge MMC, full-bridge MMC | `0` on all three |

These are real PowerFactory attributes, but an alternate dialog selection has
not been made or exported. The current VeraGrid DGS `ElmVscmono` schema reads
`i_acdc` and `vsctype`; it does not yet read `i_ctrl` or `i_mod`. Determine
whether PowerFactory includes those fields in native DGS before implementing
their parser and runtime behavior.
