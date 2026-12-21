# Specify the projection of solved TN voltages onto physical connectivity nodes

**Classification:** Concrete conversion gap exposed by dual topology views. **Applies to:** Both versions when importing CN buses.

## Problem and current workaround

`get_gcdev_voltage_dict()` keys solved voltage and angle by `SvVoltage.TopologicalNode.uuid`. The CN creation loop looks up this dictionary using the CN's own UUID. When CN and TN IDs differ, the CN bus receives the default `Vm0=1.0`, `Va0=0.0`, even when its associated TN has a supplied solved voltage.

The TN alias is created later in the bus dictionary and does not repair this initialization lookup. A model can therefore carry a state solution that is lost solely because the chosen import view uses physical nodes rather than reduced nodes.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `SvVoltage`: `SvVoltage.TopologicalNode`, `SvVoltage.v`, `SvVoltage.angle` | [SvVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/sv_voltage.py#L18) | [SvVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_voltage.py#L19) |
| `ConnectivityNode`: `ConnectivityNode.TopologicalNode` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py#L23) | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L24) |
| `TopologicalNode`: `TopologicalNode.SvVoltage`, `TopologicalNode.ConnectivityNodes` | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/topological_node.py#L25) | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_node.py#L25) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [State dictionary keys](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L399): `get_gcdev_voltage_dict()`.
- [CN initial-voltage lookup](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1795): `get_gcdev_buses()` uses `v_dict.get(cn_elm.uuid, None)`.

## Request to ENTSO-e and acceptance criteria

Please publish a CN/TN/SvVoltage mapping example with distinct identifiers and the expected initial voltage at each physical node. This case exposes a consumer mapping defect, not proof of a specification defect.

Define and implement the mapping of supplied state variables onto physical buses through their associated TN, with a conflict diagnostic if the supplied state and the derived topology disagree. Keep solved values optional as initialization/reference data rather than requiring them to invent missing connectivity.

For CN A associated with TN B, an SvVoltage on B must initialize A with the correct per-unit magnitude and radian angle. Multiple CNs in B should receive consistent initialization before reduction. Reordering CNs or choosing a TN import view must not lose the supplied state.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.18 and 2.21. This is a VeraGrid mapping defect to consider independently from the broader question of why both topology views are exchanged.
