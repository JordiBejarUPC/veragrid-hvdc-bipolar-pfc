# Manufacturer-native DLL validation: beginner guide

## 1. Purpose

This guide lets an analyst validate one manufacturer-native model in VeraGrid
without prior DLL experience. It covers the complete user flow: qualify the
library, import it, run one observable event, save and reopen the project,
repeat the run, test rejection paths, and deliver evidence.

This procedure proves only the exact combination recorded in the results:

`VeraGrid build + operating system + processor architecture + interface + binary SHA-256`.

It does not certify another binary, operating system, processor architecture,
or manufacturer interface.

## 2. Essential terms

- **Native library**: compiled manufacturer code loaded by VeraGrid through an
  isolated worker process.
- **DLL**: a Windows native library whose file name normally ends in `.dll`.
  Linux uses the equivalent `.so` library.
- **Manufacturer interface**: the exact calling contract implemented by the
  binary: IEEE/CIGRE 1.1, IEEE/CIGRE 1.0, or IEC ESE.
- **Platform variant**: the operating system and processor architecture for
  which the binary was compiled, such as Windows x64.
- **Port**: one named input or output exchanged between VeraGrid and the native
  model. Its name, order, width, data type, and unit must come from the vendor.
- **Native sample time**: the interval at which the library accepts new inputs
  and produces a new output.
- **SHA-256**: a 64-character fingerprint that identifies the exact binary.
- **PASS**: every required observation matches the reviewed vendor document and
  no stop condition occurs.
- **FAIL**: at least one required observation is wrong or a stop condition
  occurs.
- **NOT TESTED**: the required binary, host, interface information, or expected
  response is unavailable. It must never be reported as PASS.

## 3. Files required before starting

Create a new working directory outside the VeraGrid repository for the run:

```text
dll-validation-<date>-<model>/
  input/
    <manufacturer-model>.dll       # or .so on Linux
    vendor-interface-document.pdf  # or another reviewed vendor document
    event-definition.md            # setpoints, time, expected response, tolerance
  evidence/
    import/
    first-run/
    reopened-run/
    negative-tests/
  USER_CHECKLIST.md
  RESULTS.md
```

Copy `USER_CHECKLIST.md` and `RESULTS_TEMPLATE.md` from this directory into the
working directory. Rename the template copy to `RESULTS.md`.

The input package is incomplete unless it states all of the following:

1. exact interface and interface version;
2. exact supported platform and architecture;
3. whether the library performs late native loading;
4. whether each instance owns all mutable state;
5. input and output port names, order, width, data type, and units;
6. native sample time;
7. one event with initial value, final value, event time, expected output, and
   numerical tolerance.

Stop and request the missing information instead of guessing it.

For a first GUI smoke test, VeraGrid provides three repository-owned Windows
x64 fixtures under `trunk/manufacturer_native_validation/binaries/windows_x64`:

| File | Interface | Required declarations |
| --- | --- | --- |
| `ieee_cigre_1_1_windows_x64.dll` | `IEEE/CIGRE 1.1.0.0` | no late loading and per-instance mutable state |
| `ieee_cigre_1_0_windows_x64.dll` | `IEEE/CIGRE 1.0.0.0 (legacy)` | no late loading; instance isolation remains disabled |
| `iec_ese_windows_x64.dll` | `IEC ESE (internal solver)` | no late loading; instance isolation remains disabled |

All three use `Windows x64 (.dll)`. They verify the VeraGrid integration flow,
not compatibility with a commercial manufacturer model. Their exact hashes and
build provenance are recorded in [`../binaries/manifest.json`](../binaries/manifest.json).

## 4. Identify the exact binary

Record the file name, size, and SHA-256 before opening VeraGrid.

Windows PowerShell:

```powershell
Get-Item .\input\<manufacturer-model>.dll | Select-Object Name,Length
Get-FileHash .\input\<manufacturer-model>.dll -Algorithm SHA256
```

Linux:

```bash
ls -l ./input/<manufacturer-model>.so
sha256sum ./input/<manufacturer-model>.so
```

Copy the values into `RESULTS.md`. Do not rename or replace the binary after
recording the hash.

## 5. Confirm host compatibility

Match the binary delivery to the computer running VeraGrid:

| Binary delivery | Required selection and host |
| --- | --- |
| Windows x64 `.dll` | Windows x64 on a 64-bit Windows host |
| Windows x86 `.dll` | Windows x86 on a supported Windows host |
| Linux x64 `.so` | Linux x64 on a 64-bit Linux host |

Do not use a Windows result as Linux evidence or a Linux result as Windows
evidence. If the required host is unavailable, record `NOT TESTED`.

## 6. UAT-MN-01: qualify and import

1. Start the reviewed VeraGrid build and create a disposable test project.
2. Open **File > Import OEM model > Native library (IEEE/CIGRE or IEC
   ESE)...**.
3. Under **Manufacturer interface**, select exactly one value from the vendor
   document:
   - **IEEE/CIGRE 1.1.0.0**;
   - **IEEE/CIGRE 1.0.0.0 (legacy)**; or
   - **IEC ESE (internal solver)**.
4. Under **Platform variant**, select the exact binary platform.
5. Browse to the binary recorded in Section 4.
6. Select a manufacturer declaration only when the reviewed delivery explicitly
   confirms it. Do not select a declaration to bypass a warning.
7. Select **Inspect and import**.
8. Save a screenshot or diagnostic under `evidence/import/`.
9. Compare the imported model name, interface, sample time, parameters, inputs,
   outputs, data types, widths, and units with the vendor document.

PASS requires a successful qualification, exactly one provider, the expected
RMS or EMT templates, and an exact metadata match. Stop with FAIL if VeraGrid
hangs or closes, qualification reports an error, metadata differs, or a failed
or cancelled import leaves a provider or template.

## 7. UAT-MN-02: run an observable EMT event

1. Open **Dynamic models > Show dynamic models editor**.
2. Select the imported EMT template and the static network device that will use
   it.
3. Bind one documented input and its corresponding observable output. Record
   both port names, ordinals, units, and widths in `RESULTS.md`.
4. Configure the EMT macro step so it is larger than the native sample time.
   VeraGrid must align an accepted solver step with the native boundary.
5. Configure the exact vendor event on a native-sample boundary. Record:
   - initial input value;
   - final input value;
   - event time;
   - expected output behavior;
   - acceptance tolerance.
6. Run at least five native samples before the event and five after it.
7. Export or retain the trajectory and simulation log under
   `evidence/first-run/`.
8. Check numeric values before the event, at the event boundary, one native
   sample after the event, and at the final sample.
9. Check every plot label: quantity, unit, time unit, event marker, initial
   setpoint, and final setpoint must match the configured test.

PASS requires successful initialization and convergence, finite values, one
input change at the requested boundary, an output response consistent with the
vendor definition, and use of the updated output by the following EMT state.

Stop with FAIL for a missed or duplicate event, response before the event,
`NaN` or infinite values, unexplained discontinuity, silent output clamping,
worker failure, solver failure, or a plot that disagrees with the configured
setpoints.

## 8. UAT-MN-03: save, reopen, and repeat

1. Save the project with a unique test name.
2. Close VeraGrid completely.
3. Reopen VeraGrid and the saved project.
4. Confirm that provider identity, platform, interface, parameters, port
   bindings, and event definition are unchanged.
5. Repeat UAT-MN-02 without editing the project.
6. Store the second trajectory and log under `evidence/reopened-run/`.
7. Compare every retained native-boundary value with the first accepted run
   using the vendor tolerance.

PASS requires the same model identity and a deterministic rerun within the
documented tolerance. Missing bindings, changed metadata, a different binary
hash, or an unexplained trajectory difference is FAIL.

## 9. UAT-MN-04: verify fail-closed behavior

Use a new disposable project for each check:

1. select the approved binary with the wrong platform variant;
2. select the approved binary with a different manufacturer interface;
3. start one valid import and cancel before **Inspect and import**.

Save each diagnostic under `evidence/negative-tests/`. PASS requires both
mismatched imports to be rejected with an actionable diagnostic and all three
attempts to leave no provider or template in the project.

## 10. Complete and deliver the run

1. Finish every item in `USER_CHECKLIST.md`.
2. Complete `RESULTS.md`; do not leave required fields blank.
3. Verify that each referenced attachment exists.
4. Report one outcome for the exact tested tuple: `PASS`, `FAIL`, or
   `NOT TESTED`.
5. Deliver the working directory without adding a manufacturer-supplied binary
   to the VeraGrid repository. Do not replace the repository-owned validation
   fixtures with a vendor binary.

The compatibility decision is PASS only when UAT-MN-01 through UAT-MN-04 pass
for the exact host, interface, and binary SHA-256 recorded in `RESULTS.md`.

## 11. What the automated gate covers

The repository automated gate checks import acceptance and rejection,
persistence, sample-boundary event behavior, deterministic replay, and EMT
solver alignment. It does not replace the vendor-specific user run because the
vendor document owns the real port mapping, units, setpoints, and tolerance.

Run the automated commands from the technical [`README.md`](../README.md)
before accepting a release candidate.
