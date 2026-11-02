# Keep missing electrical data distinguishable from numerical defaults

**Classification:** Importer recovery policy and numerical fidelity. **Applies to:** Both versions.

## Problem and current workaround

Missing data can turn into plausible numerical values: the top-level converter supplies a 500 kV default, boundary-voltage recovery can return 1 kV, transformer conversion substitutes tiny impedances when ratings are unusable, and AC-line conversion substitutes `X=0.00001` p.u. when its BaseVoltage is absent.

There is a concrete inconsistency in the line path: `get_voltage_ac_line_segment()` can recover voltage from terminals, but `get_pu_values_ac_line_segment()` only calls it when the line already has BaseVoltage. An electrically recoverable voltage can therefore coexist with replacement impedance rather than conversion of the supplied ohmic values.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ACLineSegment`: `ACLineSegment.r`, `ACLineSegment.x`, `ACLineSegment.gch`, `ACLineSegment.bch` | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ac_line_segment.py#L17) | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ac_line_segment.py#L21) |
| `ConductingEquipment`: `ConductingEquipment.BaseVoltage` | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L18) | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L18) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |
| `PowerTransformerEnd`: `PowerTransformerEnd.ratedU`, `PowerTransformerEnd.ratedS`, `PowerTransformerEnd.r`, `PowerTransformerEnd.x`, `PowerTransformerEnd.r0`, `PowerTransformerEnd.x0` | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer_end.py#L23) | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py#L21) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Line-voltage helper and conversion guard](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L581).
- [Transformer parameter fallbacks](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L531).
- [Boundary-voltage fallback](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L854).
- [Top-level default](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034): `default_nominal_voltage=500.0`.
- Existing coverage: `src/tests/FileFormats/CGMES/test_cgmes_utils_ac_lines.py` explicitly expects the missing-BaseVoltage fallback.

## Request to ENTSO-e and acceptance criteria

Please state the minimum electrical data required for numerical conversion and which missing-data substitutions, if any, are permitted within a declared conformance scope.

Distinguish supplied, recovered, and unresolved quantities. Resolve a validated voltage base before converting physical parameters; quarantine equipment whose essential numerical data remains unavailable. Preserve any permitted approximations with provenance.

A line with 220 kV terminal data and supplied ohmic impedance should either obtain the correct per-unit values or an explicit unresolved-data result. It must not silently become a near-short-circuit. Missing sequence data must remain distinguishable from measured zero sequence impedance.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.5, 2.7, 2.10, and 2.18. The particular fallback values are VeraGrid choices, not asserted CGMES requirements.
