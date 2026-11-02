# Make the DC voltage base and pole-to-pole versus pole-to-ground convention explicit

**Classification:** Numerical-base reconstruction and interoperability guidance. **Applies to:** Both versions.

## Problem and current workaround

DCTopologicalNode has no direct BaseVoltage member in the reviewed object definitions. VeraGrid creates every imported DC bus with the top-level default nominal voltage, currently 500 kV. The simplified HVDC path obtains `ratedUdc` from its first converter and substitutes 200 kV if absent.

Separate voltage assumptions can therefore coexist for the same DC system. The terminal-voltage utility explicitly cannot recover DC terminal voltage. Nominal pole voltage, pole-to-pole link voltage, converter rating, and a solved DC voltage are not interchangeable bases.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `DCTopologicalNode`: `DCTopologicalNode.DCEquipmentContainer`, `DCTopologicalNode.DCNodes` | [DCTopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_topological_node.py#L22) | [DCTopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_topological_node.py#L21) |
| `DCBaseTerminal`: `DCBaseTerminal.DCNode`, `DCBaseTerminal.DCTopologicalNode` | [DCBaseTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_base_terminal.py#L17) | [DCBaseTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_base_terminal.py#L19) |
| `ACDCConverter`: `ACDCConverter.ratedUdc`, `ACDCConverter.targetUdc`, `ACDCConverter.udc` | [ACDCConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converter.py#L23) | [ACDCConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converter.py#L24) |
| `ACDCConverterDCTerminal`: `ACDCConverterDCTerminal.polarity` | [ACDCConverterDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converterdc_terminal.py#L18) | [ACDCConverterDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converterdc_terminal.py#L17) |
| `DCConverterUnit`: `DCConverterUnit.operationMode` | [DCConverterUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_converter_unit.py#L17) | [DCConverterUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_converter_unit.py#L19) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [DC-bus construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1795): `get_gcdev_buses()`.
- [Simplified-link voltage default](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2449).
- [DC voltage lookup limitation](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L752).
- [DC node definition](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_topological_node.py) and [converter rated voltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converter.py).

## Request to ENTSO-e and acceptance criteria

Specify a direct, reproducible way to derive each numerical DC-bus base from CGMES objects, with polarity and voltage convention. Supply monopolar and bipolar examples and distinguish nominal bases from operating targets and solved values. Conflicting converter ratings must be handled explicitly.

A ±320 kV system must have an explained 320/640 kV interpretation at every converted quantity. Detailed and simplified representations must use consistent physical voltages. Missing base data must not masquerade as a supplied 500 or 200 kV value. The defaults are VeraGrid policy, not asserted CGMES rules.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.5, 2.7, 2.14, and 2.17.
