# Windows x64 GUI validation DLLs

These files are repository-owned validation fixtures. They are known-good
inputs for exercising VeraGrid's manufacturer-native import flow; they are not
manufacturer deliveries and do not establish vendor compatibility.

Use the exact selections below in **File > Import OEM model > Native
library (IEEE/CIGRE or IEC ESE)...**.

| DLL | Manufacturer interface | Platform variant | No late native loading | Per-instance mutable state | Expected model | Qualification |
| --- | --- | --- | --- | --- | --- | --- |
| `windows_x64/ieee_cigre_1_1_windows_x64.dll` | `IEEE/CIGRE 1.1.0.0` | `Windows x64 (.dll)` | checked | checked | `GoldenModel` | shared-worker instance isolation |
| `windows_x64/ieee_cigre_1_0_windows_x64.dll` | `IEEE/CIGRE 1.0.0.0 (legacy)` | `Windows x64 (.dll)` | checked | disabled and unchecked | `LegacyFixture` | per-process lifecycle |
| `windows_x64/iec_ese_windows_x64.dll` | `IEC ESE (internal solver)` | `Windows x64 (.dll)` | checked | disabled and unchecked | `IecEseFixture` | per-process lifecycle |

Select **Inspect and import**. A successful fixture run reports
`declared_and_qualified` internally and creates the templates declared by that
fixture. Use [`manifest.json`](manifest.json) to verify binary identity, source
provenance, compiler facts, and the exact GUI controls.

The fixtures are deliberately small contract models. Use a reviewed
manufacturer package and its port, unit, setpoint, and tolerance documentation
for vendor acceptance.
