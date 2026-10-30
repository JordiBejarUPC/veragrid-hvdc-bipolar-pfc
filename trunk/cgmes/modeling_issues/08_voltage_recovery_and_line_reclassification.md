# Review voltage propagation and automatic line-to-transformer conversion

**Classification:** Importer modeling workaround. **Applies to:** Both versions.

## Problem and current workaround

After devices, controls, limits, and NCP instructions have been converted, `recover_bus_nominal_voltages()` seeds missing values from transformer sides and propagates them through lines and switches. The propagation does not inspect branch activity. `enforce_ac_line_voltage_consistency()` then converts lines between sufficiently different nominal voltages into transformers, using a default tolerance of 0.1.

This makes the final device type depend on recovered metadata. Filling a bus voltage at this late stage also does not itself recompute previously converted line impedances, current limits, or control targets. It can improve consistency of one field while leaving other derived quantities based on earlier assumptions.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ACLineSegment`: `ACLineSegment.r`, `ACLineSegment.x` | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ac_line_segment.py#L17) | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ac_line_segment.py#L21) |
| `ConductingEquipment`: `ConductingEquipment.BaseVoltage` | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L18) | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L18) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |
| `PowerTransformerEnd`: `PowerTransformerEnd.ratedU` | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer_end.py#L23) | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py#L21) |
| `Switch`: `Switch.open` | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/switch.py#L16) | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/switch.py#L21) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Voltage propagation](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L185): `recover_bus_nominal_voltages()`.
- [Device reclassification](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L302): `enforce_ac_line_voltage_consistency()`.
- [Execution order](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034): both run at the end of `cgmes_to_veragrid()`.

## Request to ENTSO-e and acceptance criteria

Please clarify whether a conflict between ACLineSegment classification and its endpoint voltage metadata permits reclassification, requires rejection, or requires producer correction; provide an expected-result example.

Resolve nominal voltages before numerical conversion. Treat a voltage mismatch across an ACLineSegment as a conflict requiring an explained modeling decision. If reclassification is retained, preserve the original type and reference provenance and validate all affected quantities and linked instructions.

An open switch must not provide unqualified voltage evidence across disconnected sections. Reversing the input line order must preserve recovered values or expose a conflict. A repaired voltage must produce consistent impedance bases, ratings, and setpoints. A line changed to a transformer must remain traceable to its original CGMES object.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7, 2.10, 2.18, and 2.21. Automatic reclassification is an implementation policy to review, not a standard-mandated transformation.
