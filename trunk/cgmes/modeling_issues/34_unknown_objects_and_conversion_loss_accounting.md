# Require object-level accounting for dropped or unsupported model content

**Classification:** Consumer capability and exchange observability. **Applies to:** Both versions.

## Problem and current workaround

Before materialization, `prepare_cgmes_object_dictionary()` drops unknown classes, invalid object containers, and unrecognized properties. It can patch property names, including a `kind`/`limitType` alias, and reports aggregate counts. Separately, recognized classes may never be visited by numerical conversion.

A count of dropped classes or properties does not identify the source objects, electrical quantities, or studies affected. Because the input dictionaries are modified, later diagnostics may not retain enough evidence to explain the loss. Successful import is therefore weaker than faithful model conversion.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `PowerElectronicsConnection`: `PowerElectronicsConnection.p`, `PowerElectronicsConnection.q` | Class not present in reviewed schema | [PowerElectronicsConnection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_electronics_connection.py#L21) |
| `CurveData`: `CurveData.Curve`, `CurveData.xvalue`, `CurveData.y1value` | [CurveData](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/curve_data.py#L17) | [CurveData](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/curve_data.py#L18) |
| `MutualCoupling`: `MutualCoupling.First_Terminal`, `MutualCoupling.Second_Terminal`, `MutualCoupling.r0`, `MutualCoupling.x0` | [MutualCoupling](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/mutual_coupling.py#L17) | [MutualCoupling](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/mutual_coupling.py#L27) |
| `IdentifiedObject`: `IdentifiedObject.mRID` | [IdentifiedObject](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/identified_object.py#L20) | [IdentifiedObject](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/identified_object.py#L18) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Destructive dictionary normalization](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L848): `prepare_cgmes_object_dictionary()`.
- [Normalization before object construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L1125): `parse_files()`.
- [Recognized numerical conversion inventory](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034): `cgmes_to_veragrid()`.
- Concrete modeled content requiring accounting includes PowerElectronicsConnection, CurveData, and MutualCoupling.

## Request to ENTSO-e and acceptance criteria

Define a consumer capability/loss report tied to each CGMES class, property, object identifier, source profile, and conversion outcome. Distinguish unknown extensions, unsupported standard content, repaired content, approximations, and intentionally irrelevant metadata.

An unsupported electrical injection must identify its ID and omitted P/Q. A discarded capability curve must identify the affected machine. Unknown extension metadata should be reported without being confused with a standard-equipment loss. Conformance claims should state study scope and supported content. This is a proposed consumer contract, not an assertion that all metadata must affect every solver.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7–2.9 and 2.18.
