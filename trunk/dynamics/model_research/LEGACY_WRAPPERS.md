# Legacy governor wrappers: release contracts and conversion

## Completed scope

Three additional source identifiers now have reviewed bindings in profile 33:
GGOV1DU, IEEEG1SDU and IEEEG3DU. That wrapper batch reached **65/445 identifiers**. Current coverage is
maintained in README.md and MODEL_COVERAGE.csv; additional family wrappers are
reviewed in DEADBAND_GOVERNORS.md. These reuse the existing physical governor kernels; the
native catalogue remains **125 entries**. They are additional source bindings,
not three new physical models.

| Source subroutine | IC | IT | NI | NC | NS | NV | Native realization |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GGOV1DU | 5 | 0 | 2 | 35 | 10 | 22 | Tracked fuel-valve governor with asymmetric speed deadband |
| IEEEG1SDU | 5 | 0 | 0 | 23 | 6 | 3 | Single-shaft four-stage steam governor with asymmetric deadband |
| IEEEG3DU | 5 | 0 | 0 | 17 | 4 | 2 | Pilot-valve hydraulic governor with asymmetric deadband |

All use USRMDL framing. NS and NV are allocation contracts, not additional data
fields. ICON payload precedes CON payload. GGOV1DU explicitly allows signed
RSELECT, while its FLAG remains an unquoted nonnegative integer. Steam/hydraulic
wrappers have no ICON payload; no synthetic secondary-bus ICONs are inserted.

## Evidence and discrepancies

- Supplied MODELS 33.10 sections 7.13, 7.22 and 7.25 establish the exact source
  header, payload ordering, allocations and additional deadband/rating fields.
- Supplied ReleaseNotes 35.2, chapter 7 / 35.0 section 7.3, printed page 33,
  identifies the conversion from library user routines to standard models.
  This corroborates the family transition; it does not authorize discarding
  source headers or accepting arbitrary allocation counts.
- The archived WECC September 2026 model inventory groups GGOV1DU/GGOV1D,
  IEEEG1SDU/IEEEG1CDU/IEEEG1D and IEEEG3DU/IEEEG3D. This is family evidence,
  not an equation specification or proof about every older release.
- The downloaded PowerWorld v21 release notes independently identify the same
  legacy/direct relationships. No simulator implementation code is copied.
- The 33.10 IEEEG3DU parameter table and four-state allocation are hydraulic,
  but the following figure depicts a steam-turbine chain. That inconsistent
  figure is not implemented. The reviewed hydraulic kernel follows the
  hydraulic parameter definitions, parent equations, independent diagrams and
  later direct-layout sheet. The discrepancy remains explicit here.
- The 33.10 IEEEG1SDU table labels DBL positive, conflicting with the signed
  underspeed convention of the later direct sheet and asymmetric-deadband
  diagram. The binding accepts nonpositive DBL and rejects positive values;
  it never silently applies abs() or reverses a sign. An indexed ERPC operator
  reference also labels this legacy field nonpositive, but direct retrieval
  failed, so it is not treated as a downloaded equation specification.

The ERPC PDF request redirected to www.erpc.gov.in and returned HTTP 403; no
HTML error response was saved with a PDF extension. The requested URL and failure
are recorded in SOURCES.md. Equation evidence remains in the supplied manuals
and previously archived independent physical-model reports.

## Architecture and source preservation

`UserDynamicModelSchema` owns a payload layout and the exact calling/allocation
contract. `RawDyrV33.get_user_model_schema()` selects only the three reviewed
subroutines. Profile 34 explicitly returns no reviewed user-model contract;
35/36 inherit this restriction while reviewing direct built-ins separately.
A valid generic user record remains parseable in those profiles, but its payload
receives no reviewed named parameters and cannot activate this binding.

The parser retains `record.model == USRMDL`, original subroutine spelling,
allocation header, source tokens and raw payload. It adds schema-owned named
constants without renaming the record or replacing its payload with a modern
built-in header. Only release-owned schemas can supply a binding identity.
Unknown user routines named like native models remain unreviewed. A header
changed after parsing must still match the contract when conversion selects a
binding. Reviewed machine IDs have an explicit one/two-character width.

The adapter maps the source subroutine to the corresponding physical builder
and existing source-specific port/base conversions. No source report fields are
added to MultiCircuit or devices. Source documents and outcomes remain owned by
PsseCircuit. Original user records are not rewritten during native import.

## Cross-compound identity correction

Calling sequence IC=11 places the LP bus/unit reference before payload ICONs.
The parser now retains a typed LP bus and the exact character unit ID, including
unquoted leading zeros. Unknown shared-governor routines remain unsupported,
but both named machines are inhibited, even if a later payload constant is
invalid. A different unit at either bus remains independent.

Unsupported machine records with an exact parsed bus/unit now inhibit that
machine rather than every generator at its bus. This also closes a gap where
an unsupported user record using a named bus could previously fail to inhibit
its host. Records without a trustworthy exact target retain conservative
bus/source-level behavior. Cross-compound mechanical assembly is still pending.

## Inherited physical restrictions

GGOV1DU requires zero acceleration gain and transport delay, positive reviewed
load-control gains/measurement time, and the fixed load-power cap described in
GGOV1.md. IEEEG1SDU supports only single-shaft records with zero second-shaft
fractions. Both steam and hydraulic wrappers preserve their turbine-rating
conversion: positive TRATE selects turbine MW base; zero selects machine MVA.
External LCFB1 is not automatically connected to these new wrapper hosts.

## Validation

The new regression module checks allocation fields, release permissions,
integer/character widths, no implicit native-name lookup, source/token retention,
signed droop/fuel choices and real power-flow equilibrium for stored/runtime
assemblies on both turbine and machine bases. It also tests exact primary/LP
identity inhibition, named buses, leading zeros, malformed secondary IDs and
invalid late payloads. Full PSSe regression results are recorded in PROGRESS.md.
No source-simulator runtime comparison is available.
