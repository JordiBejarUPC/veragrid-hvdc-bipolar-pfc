# Research and implementation log

## 2026-10-21 — priority restart

Baseline: 55 reviewed DYR bindings and 122 native catalogue entries. The previous
batch passed 1,839 broad regression tests plus two separate field-stop checks.
Those results do not validate this batch.

## Completed implementation

The first research batch reached **60/445** bindings and **124 native entries**.

- PSS2A/PSS2B: replaced the fixed generated realization with a typed shared
  ramp-tracking kernel; M/N allocate the actual denominator memories. Reviewed
  six-ICON/17-or-23-CON parsing, selected measurement connections, optional zero
  stages, raw input/output clipping and steady initialization. Existing three-port
  catalogue interfaces remain available; the import adapter selects two inputs.
- IEEEG1: replaced the generated realization with explicit speed compensation,
  valve rate/position stops, four steam stages and separate shaft outputs.
  Character header IDs preserve leading zeros. Import supports single-shaft
  records; unreviewed cross-compound operation inhibits both named machines.
- IEEEG1D: added a native asymmetric-deadband variant and reviewed the direct 35
  layout, including turbine-rating conversion. Older wrappers remain pending.
- LCFB1: added a native measured-power/frequency-biased outer load controller and
  connected it to a single-shaft IEEEG1 assembly. Electrical-power setpoint and
  mechanical valve reference are separate; nonunit stage fractions are handled
  explicitly. Power-disabled operation and other governor hosts remain pending.
- Added independent frequency-response, structural, limit/recovery, initialization,
  versioned parsing, connected assembly and persistence checks.

## Research archive

Downloaded 21 public specifications/reports/papers. SOURCES.md pins their URLs,
bytes, SHA-256 and retrieval timestamps. PRIORITIES.md ranks model families by
engineering impact. RENEWABLES.md, GOVERNORS.md and STABILIZERS.md record equations,
release boundaries and unresolved questions. No third-party implementation code
has been copied into native models.

## Validation evidence

- Multistage steam governor native tests: 40 passed.
- Steam-governor import/version checks: 32 passed.
- Load-controller, selected source conversion, catalogue and persistence checks:
  101 passed, 636 deselected. This is a focused selection, not the full suite.
- Broad RMS/PSSe/catalogue/symbolic regression: **2,105 passed in 319.17 s**.
  Command: `.venv/bin/python -m pytest -q src/tests/RMS
  src/tests/FileFormats/PSSe
  src/tests/DynamicCatalog/test_international_standards_catalog.py
  src/tests/Base/test_symbolic.py --tb=short` (one shell command).
- Two additional load-to-governor perturbation checks: **2 passed, 619 deselected**.
  Command: `.venv/bin/python -m pytest -q
  src/tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py
  -k outer_load_correction --tb=short` (one shell command).
- Final focused rerun after test type annotations: **10 passed, 611 deselected**
  (`outer_load_correction or ramp_tracking_stabilizer_versioned_binding`).
- Archive checks: all 21 PDFs have valid PDF headers, matching documented bytes
  and SHA-256 hashes, and readable page counts through `pdfinfo`. All local links
  in the research Markdown resolve. Explicit binding registry count checked: 60.
- `git diff --check` and `git diff --cached --check` passed. New files staged;
  no commit created. Unrelated workspace files were excluded.

No source-simulator runtime comparison is available. Independent equations and
native tests establish implementation evidence, not vendor runtime equivalence.

## End-of-first-batch backlog (updated by continuation below)

Renewable REGC/REEC/REPC chains require a genuine converter/network host and a
review of moving LVPL limits and algebraic high-voltage management. Accel is a
network iteration aid, not an RMS time constant. GGOV1 requires replacement of
several existing control paths before a source binding is defensible; see
GOVERNORS.md. Remaining inventory: 385 identifiers, with scope restrictions on
some reviewed bindings as documented in the IO coverage table.


## 2026-10-21 — tracked fuel-governor continuation

Current coverage: **62/445 reviewed bindings**, **125 native catalogue entries**;
383 source identifiers remain pending. GGOV1 is a replacement of an existing
native implementation; GGOV1D is one new native catalogue entry.

Completed:

- Replaced the flawed GGOV1 helper with explicit typed physical settings and
  structural droop/fuel enums. Removed the unused duplicate helper.
- Implemented selected-command tracking, PID speed control, supervisory power
  reset, temperature/fuel measurement, turbine response, both signs of Dm,
  separate valve rate/travel stops and rate limits on the total load PI output.
- Added the asymmetric shaft-speed deadband variant and native/editor registry.
- Added explicit signed-ICON schema fields and direct-35 GGOV1D override without
  relaxing unrelated integer headers or aliasing legacy user-model records.
- Connected electrical measurements, mechanical operating point, power setpoint
  and turbine/machine/system base conversions. Unsupported delay, acceleration
  and degenerate load settings reject the entire assembly.
- Archived the public model-reference HTML alongside 21 existing PDFs. New
  GGOV1.md records the equation derivation, interfaces, provenance and limitations.

Checks so far: **244 passed, 771 deselected** in focused native/import/parser/
catalogue/persistence checks. Command: `.venv/bin/python -m pytest -q
src/tests/RMS/test_native_tracked_fuel_governor.py
src/tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py
src/tests/FileFormats/PSSe/test_psse_versioned_auxiliary.py
src/tests/DynamicCatalog/test_international_standards_catalog.py
src/tests/RMS/test_native_control_persistence.py
-k 'fuel or deadbands or native_control_graph or catalog' --tb=short`
(one shell command).

Broad regression: **2,294 passed in 390.57 seconds**. Command:
`.venv/bin/python -m pytest -q src/tests/RMS src/tests/FileFormats/PSSe
src/tests/DynamicCatalog/test_international_standards_catalog.py
src/tests/Base/test_symbolic.py --tb=short` (one shell command).

Archive validation confirmed 21 readable PDFs and one HTML source snapshot,
matching recorded hashes/bytes and resolved local Markdown links. The HTML
artifact has local Git attributes disabling text conversion, and its staged hash
matches the exact downloaded bytes. Both working and staged whitespace checks
passed. All new files are staged; no commit was created.

Remaining model-specific work: source acceleration override, nonzero delay,
zero/degenerate source load gains, changing the fixed load cap during simulation,
older GGOV1DU wrappers and source-runtime comparisons. This is restricted reviewed
coverage, not a claim that every valid GGOV1 record can already be activated.


## 2026-10-21 — release-owned legacy wrapper contracts

Current coverage: **65/445 reviewed source identifiers**, **125 native entries**;
380 pending. This batch adds source bindings, not duplicate physical templates.

- Added exact 33.10 calling/allocation contracts for GGOV1DU, IEEEG1SDU and
  IEEEG3DU, with named ICON/CON payloads and explicit one/two-character IDs.
- Kept version 34/35/36 wrapper activation unreviewed; direct modern models
  retain their existing release-specific schemas. Original USRMDL keywords,
  subroutine names, allocation headers and source tokens are preserved.
- Connected all three to their existing physical kernels with explicit power
  bases. No native device/provenance properties were introduced.
- Corrected IC=11 LP bus/unit parsing and unsupported shared-governor inhibition.
  Leading zeros and named buses resolve to exact unit identities. Independent
  units at the same buses remain active; invalid late constants do not hide a
  valid parsed shared-machine reference.
- Documented inconsistent older diagrams/DBL text and the selected interpretation
  in LEGACY_WRAPPERS.md. Downloaded the primary PowerWorld legacy-import release
  note. An ERPC PDF retrieval failed with HTTP 403 and is recorded without a fake
  PDF artifact.

Initial new-module checks: 48 passed before adding cross-compound/identity cases.
The full PSSe suite then passed **1,071 tests in 85.31 seconds**. After the final
reviewed-machine-ID width check and readability cleanup, the complete PSSe suite
passed **1,078 tests in 81.79 seconds**. Command: `.venv/bin/python -m pytest -q
src/tests/FileFormats/PSSe --tb=short` (one shell command). Native physical equations did not change
in this batch; the prior 2,294-test broad regression remains historical evidence.


Archive checks confirm 21 readable PDFs and two HTML snapshots with recorded
hashes/bytes and resolved local research links. The newly archived HTML retains
its exact bytes in Git. The explicit binding registry has 65 identifiers. New
files are staged; no commit was created. Working/staged whitespace checks passed.
