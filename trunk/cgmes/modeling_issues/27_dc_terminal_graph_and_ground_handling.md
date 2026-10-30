# Define a traversable DC connection graph without position-based terminal inference

**Classification:** DC graph reconstruction and compatibility workaround. **Applies to:** Both versions.

## Problem and current workaround

DC reconstruction combines DCLineSegment DCTerminals, ACDCConverterDCTerminals, DCNodes, DCTopologicalNodes, and DCGround objects. The importer associates a converter with a line-side DCTerminal by examining only positions zero and one in its DCNode's terminal collection. Ground-connected terminals/nodes are recorded for exclusion.

Terminal collection order is not a reliable statement of electrical role. A converter node with more than two connected objects, a different collection shape, or reordered membership can break the inferred connection. Ground exclusion also deserves an explicit study-model explanation rather than being treated as an incidental parsing detail.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `DCBaseTerminal`: `DCBaseTerminal.DCNode`, `DCBaseTerminal.DCTopologicalNode` | [DCBaseTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_base_terminal.py#L17) | [DCBaseTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_base_terminal.py#L19) |
| `DCTerminal`: `DCTerminal.DCConductingEquipment` | [DCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_terminal.py#L17) | [DCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_terminal.py#L18) |
| `ACDCConverterDCTerminal`: `ACDCConverterDCTerminal.DCConductingEquipment`, `ACDCConverterDCTerminal.polarity` | [ACDCConverterDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converterdc_terminal.py#L17) | [ACDCConverterDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converterdc_terminal.py#L16) |
| `DCNode`: `DCNode.DCTerminals`, `DCNode.DCTopologicalNode` | [DCNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_node.py#L19) | [DCNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_node.py#L20) |
| `DCGround` | [DCGround](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_ground.py) | [DCGround](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_ground.py) |
| `DCLineSegment`: `DCLineSegment.resistance` | [DCLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_line_segment.py#L19) | [DCLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_line_segment.py#L15) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [DC association reconstruction and ground exclusion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L458): `get_gcdev_dc_device_to_terminal_dict()`.
- [DC-node mapping](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2228): `get_gcdev_dc_connectivity_nodes()`.
- [Converter DC terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converterdc_terminal.py), [DCNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_node.py), and [DCGround](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_ground.py).

## Request to ENTSO-e and acceptance criteria

Publish DC graph-traversal examples based on explicit equipment/node associations, with terminal roles and polarity, including grounded and multiterminal arrangements. Define the conditions under which ground elements may be reduced without losing the intended model.

Permuting node terminal order must preserve converter-to-line connectivity. A node with three or more DC connections must have a deterministic result or an explicit unsupported-topology diagnostic. Ground-return and metallic-return examples must retain their relevant physical distinctions. The first-two-terminal restriction is an importer limitation.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.1, 2.4, 2.7, and 2.17.
