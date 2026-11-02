# Make equipment endpoint cardinality explicit before numerical conversion

**Classification:** Exchange-model design and importer validation. **Applies to:** CGMES 2.4.15 and 3.0.0 import.

## Problem and current workaround

A numerical line needs two defined endpoints and a load needs one connection. The importer must first invert `Terminal.ConductingEquipment`, resolve each terminal through a node lookup, and then check the resulting bus count separately in each device converter. Missing references, disconnected terminals, and malformed terminal multiplicity can all become the same “Not exactly … terminals” diagnostic.

`normalize_terminal_bus_mappings()` can also collapse more than the expected number of mappings when they reach the expected number of distinct buses. This preserves some equipment, but endpoint cardinality and distinct-bus cardinality are different concepts: two legitimate terminals can belong to the same reduced bus.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ConductingEquipment`: `ConductingEquipment.Terminals` | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L21) | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L19) |
| `Terminal`: `Terminal.ConductingEquipment`, `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L26) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L28) |
| `ACDCTerminal`: `ACDCTerminal.connected`, `ACDCTerminal.sequenceNumber` | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_terminal.py#L22) | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_terminal.py#L22) |
| `PowerTransformer`: `PowerTransformer.PowerTransformerEnd` | [PowerTransformer](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer.py#L22) | [PowerTransformer](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer.py#L17) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Terminal indexing and bus resolution](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L426): `get_gcdev_device_to_terminal_dict()` and `find_associated_buses()`.
- [Normalization and pre-check](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L650): `normalize_terminal_bus_mappings()` and `validate_terminal_cardinality_consistency()`.
- [AC line conversion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3077): repair, import, or omission depends on the resolved count.

## Request to ENTSO-e and acceptance criteria

Please identify the applicable equipment-specific terminal cardinality constraints and provide conformance examples that distinguish physical endpoints, disconnected terminals, duplicate references, and reduced buses. Consider a direct endpoint contract for numerical exchange.

Define an explicit, typed endpoint contract per supported equipment class. Keep physical terminal count, connected-terminal count, resolution failures, and reduced-bus count separate. A future exchange representation could carry direct endpoint references while preserving terminal identifiers as metadata.

Acceptance examples: a two-terminal self-loop remains distinguishable from duplicate input; an unresolved endpoint is distinguishable from a deliberate disconnection; a three-winding transformer expects three ends. Permuting XML object order must preserve the endpoint assignment. These are proposed checks, not executed reproductions.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

*Re-thinking the Common Grid Model Exchange Standard (CGMES)*, §§2.1, 2.4, and 2.13. The implementation demonstrates the reconstruction burden; it does not establish that arbitrary terminal counts conform to the normative profiles.
