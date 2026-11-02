# Reconcile angle references and balancing capability per derived island

**Classification:** Topology and operating-state interpretation. **Applies to:** Both versions.

## Problem and current workaround

Slack candidates are gathered from SynchronousMachine `referencePriority=1` and TopologicalIsland `AngleRefTopologicalNode`. CN buses may inherit slack status through their TN, so several CNs can be marked from one supplied TN reference before reduction.

The bus builder checks whether any imported bus is slack and attempts a fallback mapping when none is found. It does not establish, in this conversion step, one coherent angle-reference policy for every island produced by VeraGrid's actual switch reduction. A supplied island partition can disagree with the imported physical connectivity. An angle reference also does not alone identify a device capable of balancing active power.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `SynchronousMachine`: `SynchronousMachine.referencePriority` | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/synchronous_machine.py#L39) | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/synchronous_machine.py#L38) |
| `TopologicalIsland`: `TopologicalIsland.AngleRefTopologicalNode`, `TopologicalIsland.TopologicalNodes` | [TopologicalIsland](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/topological_island.py#L16) | [TopologicalIsland](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_island.py#L17) |
| `TopologicalNode`: `TopologicalNode.TopologicalIsland` | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/topological_node.py#L27) | [TopologicalNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_node.py#L27) |
| `ConnectivityNode`: `ConnectivityNode.TopologicalNode` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py#L23) | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L24) |
| `ExternalNetworkInjection`: `ExternalNetworkInjection.referencePriority` | [ExternalNetworkInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/external_network_injection.py#L28) | [ExternalNetworkInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/external_network_injection.py#L28) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Machine reference lookup](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L215): `get_slack_id()`.
- [Candidate collection and CN/TN propagation](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1795): `get_gcdev_buses()`.
- [External reference-mode selection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2952): `get_gcdev_external_grids()`.

## Request to ENTSO-e and acceptance criteria

Please give expected angle-reference and balancing behavior for each derived island, including disagreement between supplied TopologicalIsland membership and switch-derived connectivity.

Carry angle-reference metadata separately from generator/external-grid balancing capability. Reconcile both after deriving electrical islands, preserving the origin of each candidate. Define a deterministic policy for absent or multiple candidates.

Two disconnected supplied islands must each receive a coherent reference decision. Splitting one TN through changed switch states must not leave an unexplained reference assignment. Multiple priority-one machines must be handled explicitly rather than depending on iteration order. These checks concern the importer contract; downstream solver behavior requires separate verification.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7, 2.18, and 2.21.
