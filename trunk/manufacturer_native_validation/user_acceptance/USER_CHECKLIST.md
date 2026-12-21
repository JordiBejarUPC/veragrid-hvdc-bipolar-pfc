# Manufacturer-native DLL user checklist

Use one copy of this checklist for one exact binary, host, and manufacturer
interface. Mark every item with `[x]`, `[ ]`, or `[N/A]` and explain every
`[N/A]` in `RESULTS.md`.

## A. Input package

- [ ] The binary file is available and has not been renamed after hashing.
- [ ] The vendor document identifies the exact manufacturer interface.
- [ ] The vendor document identifies the supported platform and architecture.
- [ ] Late native loading behavior is explicitly declared.
- [ ] Mutable-state ownership is explicitly declared.
- [ ] Every used input/output has name, order, width, data type, and unit.
- [ ] The native sample time is documented.
- [ ] The event definition contains both setpoints, time, expected response,
      and numerical tolerance.
- [ ] VeraGrid version and commit are recorded.
- [ ] Host operating system and architecture are recorded.
- [ ] Binary file name, size, and SHA-256 are recorded.

**STOP:** missing information is `NOT TESTED`, not permission to guess.

## B. UAT-MN-01: qualification and import

- [ ] A disposable project was created.
- [ ] The exact manufacturer interface was selected.
- [ ] The exact platform variant was selected.
- [ ] Only vendor-confirmed declarations were selected.
- [ ] **Inspect and import** completed successfully.
- [ ] Exactly one provider was created.
- [ ] Expected RMS/EMT templates were created.
- [ ] Model name, sample time, parameters, ports, types, widths, and units match
      the vendor document.
- [ ] Import diagnostic or screenshot was retained.

Result: `[ ] PASS  [ ] FAIL  [ ] NOT TESTED`

## C. UAT-MN-02: observable EMT event

- [ ] The imported EMT template is bound to the intended static device.
- [ ] The selected input and output mapping is documented.
- [ ] The EMT macro step is larger than the native sample time.
- [ ] The event time is an exact native-sample boundary.
- [ ] At least five native samples are executed before and after the event.
- [ ] Initialization succeeds and every accepted step converges.
- [ ] All retained values are finite.
- [ ] The input changes exactly once at the requested boundary.
- [ ] The output response matches the vendor expectation and tolerance.
- [ ] The next EMT state uses the updated DLL output.
- [ ] Plot quantities, units, time unit, event marker, and setpoints are correct.
- [ ] First-run log and trajectory were retained.

Result: `[ ] PASS  [ ] FAIL  [ ] NOT TESTED`

## D. UAT-MN-03: save, reopen, and repeat

- [ ] The project was saved and VeraGrid was fully closed.
- [ ] The saved project reopened successfully.
- [ ] Provider identity, platform, interface, parameters, bindings, and event
      definition are unchanged.
- [ ] The event was rerun without editing the project.
- [ ] The reopened-run log and trajectory were retained.
- [ ] Native-boundary values match the first run within vendor tolerance.

Result: `[ ] PASS  [ ] FAIL  [ ] NOT TESTED`

## E. UAT-MN-04: fail-closed checks

- [ ] Wrong platform selection is rejected.
- [ ] Wrong interface selection is rejected.
- [ ] Cancelling a valid import creates no provider or template.
- [ ] Each rejection provides an actionable diagnostic.
- [ ] Negative-test evidence was retained.

Result: `[ ] PASS  [ ] FAIL  [ ] NOT TESTED`

## F. Final decision

- [ ] `RESULTS.md` contains every required field and numeric checkpoint.
- [ ] Every attachment referenced by `RESULTS.md` exists.
- [ ] No manufacturer binary was copied into the VeraGrid repository.
- [ ] The conclusion is limited to the exact recorded host, interface, and
      binary SHA-256.

Final result: `[ ] PASS  [ ] FAIL  [ ] NOT TESTED`

Analyst: ____________________

Reviewer: ___________________

UTC timestamp: ______________
