# Provide an unambiguous nominal-voltage source for each electrical connection

**Classification:** Exchange-model design and recovery policy. **Applies to:** Both versions.

## Problem and current workaround

Nominal voltage can be reached through a node's BaseVoltage, a container's VoltageLevel/BaseVoltage, equipment BaseVoltage, a shunt's `nomU`, or connected-terminal hints. Several helpers traverse different paths. `build_terminal_voltage_hints()` keeps the first positive hint per node without checking competing hints.

The conversion burden is more than dereferencing a scalar: it includes identifying what kind of container was supplied and deciding which redundant voltage source to trust. A contradiction can affect per-unit impedances, current-to-MVA ratings, and control targets.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ConductingEquipment`: `ConductingEquipment.BaseVoltage` | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L18) | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L18) |
| `Equipment`: `Equipment.EquipmentContainer` | [Equipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equipment.py#L17) | [Equipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equipment.py#L23) |
| `ConnectivityNode`: `ConnectivityNode.ConnectivityNodeContainer` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py#L22) | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L23) |
| `TopologicalNode`: `TopologicalNode.BaseVoltage`, `TopologicalNode.ConnectivityNodeContainer` | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/topological_node.py#L28) | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_node.py#L28) |
| `VoltageLevel`: `VoltageLevel.BaseVoltage` | [VoltageLevel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/voltage_level.py#L18) | [VoltageLevel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/voltage_level.py#L19) |
| `Bay`: `Bay.VoltageLevel` | [Bay](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/bay.py#L17) | [Bay](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/bay.py#L18) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |
| `ShuntCompensator`: `ShuntCompensator.nomU` | [ShuntCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/shunt_compensator.py#L21) | [ShuntCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/shunt_compensator.py#L22) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Terminal voltage hints](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L347): `build_terminal_voltage_hints()`.
- [Node-voltage access paths](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L786): `get_nominal_voltage()` and `get_nominal_voltage_for_cn()`.
- [Tolerant container and terminal traversal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L997): voltage-recovery helpers.
- [Shunt-specific access paths](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L665): `get_voltage_shunt()`.

## Request to ENTSO-e and acceptance criteria

Please document the valid voltage access paths, their applicability by equipment/container type, and the required response to conflicting BaseVoltage references.

Define an authoritative nominal-voltage quantity at the normalized connection, with units and provenance. Check every alternate supplied value against it and report conflicts before numerical conversion. A future format could use a direct scalar or a strictly typed reference with one prescribed access path.

A node receiving 220 kV and 400 kV hints must be diagnosed identically regardless of terminal order. Consistent redundant sources must normalize to one value. A Bay or VoltageLevel container must follow an explicitly supported path.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.2, 2.3, 2.5, and 2.10. The actual code follows containers to BaseVoltage; it does not support repeating the paper's suggestion that EquipmentContainer itself must contain a BaseVoltage object as its runtime type.
