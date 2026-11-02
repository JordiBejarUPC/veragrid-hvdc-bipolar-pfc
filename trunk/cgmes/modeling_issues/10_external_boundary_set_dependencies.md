# Make boundary-set dependencies complete, versioned, and verifiable

**Classification:** Exchange packaging and cross-model reference design. **Applies to:** Both versions.

## Problem and current workaround

Boundary objects are stored separately, materialized first, and pulled into the main object inventory when references resolve to them. Unused boundary objects can subsequently be removed. Boundary-context missing data receives different diagnostic severity from ordinary model data.

The parser classifies a file as boundary data from the presence of `Boundary` in a profile string. The inspected load path does not validate a complete model-dependency closure or match a supplied boundary release to each referring model before merging. A resolvable identifier alone is insufficient evidence that the selected boundary data belongs to the intended snapshot.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `FullModel`: `FullModel.DependentOn`, `FullModel.version`, `FullModel.scenarioTime`, `FullModel.profile` | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L32) | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L32) |
| `ConnectivityNode`: `ConnectivityNode.BoundaryPoint` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py); not declared here: `BoundaryPoint` | [ConnectivityNode](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L21) |
| `BoundaryPoint`: `BoundaryPoint.ConnectivityNode`, `BoundaryPoint.fromEndNameTso`, `BoundaryPoint.toEndNameTso` | Class not present in reviewed schema | [BoundaryPoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/boundary_point.py#L32) |
| `Terminal`: `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L27) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L29) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Profile-based routing](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py#L246): `process_cgmes_file_data()`.
- [Boundary resolution and materialization](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L471): `find_references()`.
- [Boundary-first object construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L1125): `CgmesCircuit.parse_files()`.
- [Boundary index used by placeholders](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L784): `build_boundary_uuid_index()`.

## Request to ENTSO-e and acceptance criteria

Please define the dependency/version matching contract between FullModel and boundary objects and publish complete, stale, missing, and conflicting boundary-set examples.

Package or identify the full dependency closure with stable model IDs, revisions, and snapshot information. Reject conflicting boundary definitions before object resolution. Keep the distinction between a complete standalone network and a deliberately partial model explicit.

Missing, stale, and incompatible boundary sets must produce distinguishable results. Loading the same complete dependency set in a different file order must preserve the network. A same-ID/different-voltage boundary collision must be reported with both sources.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.15, 2.16, and 2.19. Claims about external operational guidance need separate authoritative references before publication; these drafts rely on the local implementation.
