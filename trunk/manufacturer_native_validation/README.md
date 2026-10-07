# Manufacturer-native EMT event validation

> `PRIVATE_INTERNAL_ONLY`: this evidence supports VeraGrid team review. It is
> not a public compatibility claim and must not be included in the FMI listing
> submission.
## Beginner operator package

Use the following files when the validation must be reproduced by an analyst
who is not familiar with native libraries:

- [Beginner guide](user_acceptance/BEGINNER_GUIDE.md): concepts, required input
  package, exact workflow, stop conditions, and evidence handoff.
- [User checklist](user_acceptance/USER_CHECKLIST.md): one markable execution
  sheet for a single binary, host, and interface.
- [Results template](user_acceptance/RESULTS_TEMPLATE.md): the record that must
  be completed and delivered with logs, trajectories, and screenshots.
- [Known-good Windows x64 DLLs](binaries/README.md): repository-owned fixtures
  for exercising each supported manufacturer-native GUI contract.

The technical requirements below remain the source of truth. The beginner
package includes internal validation fixtures, not manufacturer-supplied
libraries, and does not replace the vendor's port, unit, setpoint, or tolerance
documentation.

## What this validates

The qualification runs a real compiled library through VeraGrid's isolated
manufacturer-native worker. In evidence mode, the fixture changes a normalized
terminal-voltage reference from `0.95 pu` to `1.05 pu` at its native sample
boundary. A first-order EMT verification plant, with `tau = 4 Ts`, receives
that held reference. The retained trajectory is compared sample by sample with
an independently calculated Backward Euler oracle.

The covered contracts are IEEE/CIGRE 1.1, IEEE/CIGRE 1.0, and IEC ESE. The
test does not replace acceptance with a commercial vendor library or claim a
full physical network model. It proves the complete VeraGrid integration path
and its numerical response with deterministic contract fixtures. The ordinary
fixture behavior remains unchanged unless evidence mode is explicitly enabled.

## Team validation routine

### 1. Prepare the workstation

1. Use a 64-bit Windows or Linux host supported by the native worker.
2. Check out the reviewed commit and confirm that unrelated local changes are
   not present.
3. Use the repository `.venv` and select an existing local LLVM installation
   through VeraGrid's native compiler configuration before running the gate.

### 2. Run the focused release gate

From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe -m pytest -q `
  src/tests/GUI/test_oem_model_import_actions.py `
  src/tests/MANUFACTURER_NATIVE/test_provider_persistence.py `
  src/tests/MANUFACTURER_NATIVE/test_emt_event_end_to_end.py `
  src/tests/EMT/test_alignment_step_three_solvers.py `
  src/tests/EMT/test_structural_compiled_solver.py
```

Acceptance: all 28 tests pass. This is the automated functional-analyst gate:

| UAT routine | Automated owner |
| --- | --- |
| UAT-MN-01 import and qualification | `test_oem_model_import_actions.py` |
| UAT-MN-02 event and observable response | `test_emt_event_end_to_end.py` plus the two EMT solver regression modules |
| UAT-MN-03 persistence and deterministic rerun | `test_provider_persistence.py` plus exact event replay in `test_emt_event_end_to_end.py` |
| UAT-MN-04 fail-closed checks | real Qt cancellation, wrong-platform, and wrong-interface flows in `test_oem_model_import_actions.py` |

The gate covers all three ABI contracts and retention of committed native
outputs by all four aligned EMT solvers. The repository fixtures make this gate
deterministic. A vendor-specific acceptance run remains required before making
a compatibility claim for that vendor binary because its port mapping,
setpoints, and tolerance come from the vendor delivery rather than VeraGrid.

### 3. Run the manufacturer-native regression suite

```powershell
.\.venv\Scripts\python.exe -m pytest -q src/tests/MANUFACTURER_NATIVE
```

Current Windows baseline: `52 passed, 3 skipped`. Skips must identify a
documented platform limitation; an unexpected skip is a failure requiring
review.

### 4. Regenerate numerical evidence and figures

```powershell
.\.venv\Scripts\python.exe trunk/manufacturer_native_validation/capture_event_evidence.py --replace
.\.venv\Scripts\python.exe trunk/manufacturer_native_validation/plot_event_validation.py --replace
```

The explicit `--replace` flag prevents accidental or silent replacement. The
first command compiles and executes all three contracts and writes the retained
CSV/JSON evidence. The second command only reads that evidence and renders PNG
and SVG figures; it does not rerun the simulation.

### 5. Functional analyst user-acceptance routine

Run the following cases with the reviewed VeraGrid build. Use an approved
manufacturer package whose binary matches the workstation. Windows libraries
must be tested on Windows and Linux libraries on Linux; a result from one host
must not be reported as evidence for the other host. Repeat UAT-MN-01 through
UAT-MN-03 for every claimed contract: IEEE/CIGRE 1.1, IEEE/CIGRE 1.0, and IEC
ESE. If an approved binary for a contract is unavailable, record that contract
as `NOT TESTED`; do not infer support from another interface.

Before starting, record the VeraGrid commit, VeraGrid version, operating
system, manufacturer interface, platform variant, binary filename, binary
SHA-256, and the vendor document that defines the selected ports and expected
event response.

#### UAT-MN-01: import and qualification

1. Start VeraGrid and create or open the analyst's test project.
2. Select **File > Import OEM model > Native library (IEEE/CIGRE or IEC
   ESE)...**.
3. Select the exact manufacturer interface and platform variant supplied with
   the binary, then browse to the `.dll` or `.so` file.
4. Select the two manufacturer declarations only when the reviewed delivery
   explicitly guarantees no late native loading and per-instance ownership of
   mutable state. A missing declaration is a failed prerequisite, not an
   instruction to bypass qualification.
5. Select **Inspect and import**.
6. Pass only if VeraGrid reports successful inspection, creates one provider,
   and exposes the provider-backed RMS or EMT templates. Compare the displayed
   model name, interface, sample period, parameters, input ports, output ports,
   data types, and widths with the vendor document.

Failure conditions: VeraGrid closes or hangs; qualification reports an error;
a field differs from the vendor document; a failed or cancelled import leaves
a provider or template in the project.

#### UAT-MN-02: EMT event and observable response

1. Open **Dynamic models > Show dynamic models editor** and select the imported
   EMT template.
2. Bind at least one documented input and its corresponding observable output.
   Record both port names, ordinals, units, and the static device receiving the
   model. Do not guess a mapping from similar names.
3. Configure an EMT macro step larger than the declared native sample period.
   This forces VeraGrid to align an accepted solver step with the DLL boundary.
4. Create a deterministic input event on an exact native-sample boundary. Use
   the magnitude, initial value, final value, event time, and expected response
   defined by the vendor test case.
5. Run through at least five native samples before and after the event.
6. Pass only if initialization succeeds, every accepted step converges, the
   input remains at its initial value before the event, it changes once at the
   requested boundary, the DLL output responds according to the vendor
   expectation, and the following EMT state uses the updated output.
7. Inspect the plotted axes before capturing evidence. Every trace must name
   the electrical quantity and show its unit; the event marker and both
   setpoints must agree with the configured event.

Failure conditions: a missed or duplicate event; a response before the event;
non-finite values; unexplained discontinuity; silent output clamping; solver or
worker failure; a plot whose applied setpoints disagree with the test setup.

#### UAT-MN-03: persistence and deterministic rerun

1. Save the project, close VeraGrid, reopen the saved project, and return to
   the imported template.
2. Confirm that provider identity, platform variant, interface metadata,
   parameters, port bindings, and event definition are unchanged.
3. Rerun UAT-MN-02 without editing the project.
4. Pass only if the rerun completes and the retained values at every native
   boundary match the first accepted run within the vendor tolerance. Attach
   both logs or exported trajectories.

#### UAT-MN-04: fail-closed checks

Perform these checks in a disposable project:

1. Attempt to import the approved binary with the wrong platform variant.
2. Attempt to import it with a different manufacturer interface.
3. Cancel one valid import before selecting **Inspect and import**.
4. Pass only if both mismatched imports are rejected with an actionable
   diagnostic and none of the three attempts leaves a provider or template.

#### Analyst evidence record

For every UAT case, retain one row containing:

| Field | Required evidence |
| --- | --- |
| Test ID | UAT-MN-01, UAT-MN-02, UAT-MN-03, or UAT-MN-04 |
| Build | VeraGrid version and commit |
| Host | Operating system and architecture |
| Native model | Interface, platform, filename, and binary SHA-256 |
| Setup | Bound ports, units, native sample period, EMT macro step, and event |
| Expected | Vendor-defined response and tolerance |
| Actual | Numeric checkpoints before, at, and after the event |
| Attachments | Import diagnostic, simulation log, trajectory or CSV, and figure |
| Result | `PASS`, `FAIL`, or `NOT TESTED`, with analyst and timestamp |

The functional gate passes only when UAT-MN-01 through UAT-MN-04 pass for each
claimed interface and host. `NOT TESTED` is acceptable for an unclaimed
combination but must remain visible; it must never be reported as compatible.

## Numerical acceptance criteria

- All state and derivative samples are finite and the solver converges.
- The qualification run reports exactly one forced aligned substep.
- The ordinary regression fixture outputs remain IEEE/CIGRE 1.1 = `0.5`,
  IEEE/CIGRE 1.0 = `6.0`, and IEC ESE = `5.0002`.
- Evidence mode changes the DLL terminal-voltage reference from `0.95 pu` to
  `1.05 pu`; the EMT terminal-voltage magnitude follows monotonically with a
  first-order time constant of four native sample periods.
- The event occurs at the declared native sample time. Every time axis is
  retained in seconds and plotted with an explicit `µs` or `ms` unit.
- The simulated terminal-voltage trajectory agrees with the independent
  Backward Euler oracle within `1e-10 pu` at every retained point.
- The CSV hash recorded in `evidence/manifest.json` matches the retained CSV.
- No source, compiler, or runtime exception is hidden or converted to PASS.

Stop the validation and report a failure if any result is non-finite, a worker
terminates unexpectedly, metadata changes after persistence, an event is
missed or applied twice, or an expected output differs from the tolerance in
the automated test.

## Evidence package

- `evidence/event_trajectories.csv`: physical time, terminal-voltage reference,
  simulated terminal-voltage magnitude, and independent oracle samples.
- `evidence/manifest.json`: contracts, expected/actual values, alignment,
  provenance, and integrity hashes.
- `figures/manufacturer_native_event_trajectories.png`: review raster.
- `figures/manufacturer_native_event_trajectories.svg`: vector master.
