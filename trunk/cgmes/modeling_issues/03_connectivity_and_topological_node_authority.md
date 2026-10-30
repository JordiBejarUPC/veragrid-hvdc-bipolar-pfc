# Define one authority for physical connectivity and derived topology

**Classification:** Exchange-model design and compatibility policy. **Applies to:** Both versions, with different default lookup paths.

## Problem and current workaround

The importer creates buses from ConnectivityNodes (CNs), TopologicalNodes (TNs), or an automatic selection. When several CNs reference one TN, each CN gets a bus, but `calc_node_dict[tp_uid]` is overwritten as those CNs are visited. A lookup through that TN therefore selects one representative CN bus.

CGMES 3.0 bus resolution prioritizes CN references. The normal 2.4.15 path uses TN references, while loads explicitly request CN priority. Mixed resolution can attach equipment to different representatives of the same imported topology. This requires a clearly stated interpretation before switch reduction.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ConnectivityNode`: `ConnectivityNode.TopologicalNode`, `ConnectivityNode.ConnectivityNodeContainer` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py#L23) | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L24) |
| `TopologicalNode`: `TopologicalNode.ConnectivityNodes`, `TopologicalNode.BaseVoltage` | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/topological_node.py#L29) | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_node.py#L29) |
| `Terminal`: `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L27) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L29) |
| `Switch`: `Switch.open`, `Switch.retained` | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/switch.py#L16) | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/switch.py#L21) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Bus creation and TN aliases](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1795): `get_gcdev_buses()`.
- [Version-dependent endpoint resolution](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L590): `find_associated_buses()`.
- [CN-first resolver](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L160): `find_terminal_bus_connectivity_priority()`.
- [Load-specific preference](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2682): `get_gcdev_loads()`.

## Request to ENTSO-e and acceptance criteria

Please state the authority and consistency rules among Terminal.ConnectivityNode, Terminal.TopologicalNode, and ConnectivityNode.TopologicalNode when both physical and derived topology are supplied.

Specify whether CN connectivity or supplied TN topology is authoritative for each import mode. Represent TN membership as a mapping to a collection of physical nodes, rather than an arbitrary representative. Diagnose disagreements with topology derived from switch states.

A fixture with two CNs sharing a TN must yield the same equipment attachments after CN order reversal. Opening the intervening switch must separate the appropriate equipment. Equivalent 2.4.15 and 3.0 inputs should produce equivalent reduced networks under the same selected policy.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.4, 2.10, and 2.21. The issue concerns reproducible connectivity, without assuming that either exchange view is intrinsically unusable.
