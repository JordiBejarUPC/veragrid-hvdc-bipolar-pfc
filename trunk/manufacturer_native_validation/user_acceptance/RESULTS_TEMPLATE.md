# Manufacturer-native DLL validation results

## 1. Run identity

| Field | Value |
| --- | --- |
| Test run ID | |
| Analyst | |
| Reviewer | |
| Start time UTC | |
| End time UTC | |
| VeraGrid version | |
| VeraGrid commit | |
| Project file | |

## 2. Host and native binary

| Field | Value |
| --- | --- |
| Operating system and version | |
| Processor architecture | |
| Manufacturer/model | |
| Manufacturer interface and version | |
| Selected platform variant | |
| Binary file name | |
| Binary size in bytes | |
| Binary SHA-256 | |
| Vendor document title/version | |
| Late native loading declaration | Confirmed / Not confirmed |
| Per-instance mutable-state declaration | Confirmed / Not confirmed |

## 3. Port mapping

Add one row for every port used by the test.

| Direction | Name | Ordinal | Data type | Width | Unit | VeraGrid binding |
| --- | --- | ---: | --- | ---: | --- | --- |
| Input | | | | | | |
| Output | | | | | | |

## 4. Timing and event definition

| Field | Value |
| --- | --- |
| Native sample time | |
| EMT macro step | |
| Event time | |
| Input initial value and unit | |
| Input final value and unit | |
| Expected output response | |
| Numerical tolerance | |
| Samples before event | |
| Samples after event | |

## 5. UAT-MN-01: qualification and import

| Observation | Actual result |
| --- | --- |
| Qualification diagnostic | |
| Imported provider identity | |
| Created RMS templates | |
| Created EMT templates | |
| Metadata differences from vendor document | None / describe |
| Attachment paths | |
| Result | PASS / FAIL / NOT TESTED |

## 6. UAT-MN-02: observable EMT event

Record actual numerical values. Do not replace the table with screenshots.

| Checkpoint | Time and unit | Applied input and unit | DLL output and unit | EMT state and unit | Expected | Error |
| --- | --- | --- | --- | --- | --- | --- |
| Before event | | | | | | |
| Event boundary | | | | | | |
| One native sample after | | | | | | |
| Final sample | | | | | | |

| Observation | Actual result |
| --- | --- |
| Initialization/convergence | |
| Event occurrence count | |
| Non-finite values | None / describe |
| Plot labels and setpoints checked | Yes / No |
| Log/trajectory/figure attachments | |
| Result | PASS / FAIL / NOT TESTED |

## 7. UAT-MN-03: save, reopen, and repeat

| Observation | Actual result |
| --- | --- |
| Provider identity unchanged | Yes / No |
| Interface/platform unchanged | Yes / No |
| Parameters and bindings unchanged | Yes / No |
| Event definition unchanged | Yes / No |
| Maximum difference versus first run | |
| Allowed tolerance | |
| Log/trajectory attachments | |
| Result | PASS / FAIL / NOT TESTED |

## 8. UAT-MN-04: fail-closed checks

| Negative test | Diagnostic | Provider/template left behind | Attachment | Result |
| --- | --- | --- | --- | --- |
| Wrong platform | | Yes / No | | PASS / FAIL / NOT TESTED |
| Wrong interface | | Yes / No | | PASS / FAIL / NOT TESTED |
| Cancel valid import | | Yes / No | | PASS / FAIL / NOT TESTED |

## 9. Deviations and incidents

List every deviation, retry, crash, worker termination, solver failure, warning,
manual edit, or missing artifact. Write `None` only when no item occurred.

| ID | Time UTC | Description | Impact | Resolution |
| --- | --- | --- | --- | --- |
| | | | | |

## 10. Final conclusion

Exact tested tuple:

```text
VeraGrid build:
Host:
Manufacturer interface:
Platform variant:
Binary SHA-256:
```

Final result: `PASS / FAIL / NOT TESTED`

Conclusion and limitations:

```text

```

Analyst name/sign-off: ______________________________

Reviewer name/sign-off: _____________________________

UTC timestamp: _____________________________________
