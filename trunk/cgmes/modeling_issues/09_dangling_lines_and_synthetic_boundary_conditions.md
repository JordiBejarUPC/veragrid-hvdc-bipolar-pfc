# Require explicit boundary conditions for one-ended AC lines

**Classification:** Boundary-model design and compatibility workaround. **Applies to:** Both versions.

## Problem and current workaround

When an ACLineSegment resolves to one bus, the importer can create a synthetic second bus and attach a PQ external grid with `P=0` and `Q=0`. It copies the internal bus's initial voltage and angle and tries to obtain a boundary voltage from available data.

The default boundary-placeholder policy is `Always`; `KnownBoundaryOnly` and a blocking policy also exist. A missing endpoint does not establish either that this is an intentional boundary or that zero interchange is correct. Creating a PQ device supplies a chosen injection model; it does not impose a voltage reference.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ACLineSegment`: `ACLineSegment.r`, `ACLineSegment.x` | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ac_line_segment.py#L17) | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ac_line_segment.py#L21) |
| `Terminal`: `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L27) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L29) |
| `ACDCTerminal`: `ACDCTerminal.connected` | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_terminal.py#L22) | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_terminal.py#L22) |
| `EquivalentInjection`: `EquivalentInjection.p`, `EquivalentInjection.q`, `EquivalentInjection.regulationTarget` | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equivalent_injection.py#L30) | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equivalent_injection.py#L30) |
| `ConnectivityNode`: `ConnectivityNode.BoundaryPoint` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py); not declared here: `BoundaryPoint` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L21) |
| `BoundaryPoint`: `BoundaryPoint.ConnectivityNode` | Class not present in reviewed schema | [BoundaryPoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/boundary_point.py#L32) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Synthetic bus and PQ external grid](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L893): `ensure_dangling_boundary_bus_and_external_grid()`.
- [Policy gate and one-ended-line path](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3077): `get_gcdev_ac_lines()`.
- [Default import policy](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034): `cgmes_to_veragrid()`.

## Request to ENTSO-e and acceptance criteria

Please specify how an intentional dangling boundary connection is distinguished from a missing dependency or disconnected terminal, and where its required electrical boundary condition is represented.

Represent intentional external termination with an explicit boundary identity and a supplied electrical equivalent or interchange condition. Distinguish it from a missing file, unresolved reference, and disconnected terminal. Mark every generated bus and injection as synthetic and identify the assumption used.

A missing remote bus must not imply zero scheduled interchange. A known boundary with supplied P/Q must preserve it. A deliberately disconnected terminal must not trigger this repair. Strict and permissive policies must report the same source defect, with permissive mode additionally reporting its approximation.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.13 and 2.15. These code paths support the issue without assuming that every one-ended input is standard-conformant or physically impossible.
