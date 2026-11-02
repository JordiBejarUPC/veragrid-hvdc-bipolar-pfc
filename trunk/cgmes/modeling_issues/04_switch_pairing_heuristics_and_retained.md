# Replace global switch-pairing heuristics with explicit topology rules

**Classification:** Compatibility workaround requiring review. **Applies to:** Pairing heuristic in 2.4.15; retained-switch handling in both versions.

## Problem and current workaround

The presence of an EquivalentInjection without terminals or an ACLineSegment with one terminal enables a dataset-level switch-pairing assessment. The importer scores CN-first and TN-first mappings by counting valid pairs, chooses a preference, and may try the opposite preference when conversion fails. An unrelated malformed device can therefore influence switch interpretation.

Imported switches also preserve `retained` as metadata but are always forced reducible. This is an intentional VeraGrid topology policy, yet its relationship to the supplied TN partition needs to be explicit.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `Switch`: `Switch.open`, `Switch.retained` | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/switch.py#L16) | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/switch.py#L21) |
| `Terminal`: `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L27) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L29) |
| `ConductingEquipment`: `ConductingEquipment.Terminals` | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L21) | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L19) |
| `EquivalentInjection`: `EquivalentInjection.p`, `EquivalentInjection.q` | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equivalent_injection.py#L30) | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equivalent_injection.py#L30) |
| `ACLineSegment`: `ACLineSegment.r`, `ACLineSegment.x` | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ac_line_segment.py#L17) | [ACLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ac_line_segment.py#L21) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Pathology detection and scoring](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1657): `has_v2_4_15_terminal_pathology_for_switch_merge()`, `detect_switch_terminal_pairing_preference()`, and `score_switch_pairing_mode()`.
- [Pair fallback and forced reduction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L4506): `get_gcdev_switches()`.

## Request to ENTSO-e and acceptance criteria

Please provide a local, object-based interpretation of Switch.retained and endpoint associations that makes dataset-wide pair-count heuristics unnecessary.

Define endpoint resolution from local associations and the selected topology authority. If a compatibility heuristic remains necessary, record which switches it changes and why. Document the mapping of retained switches to VeraGrid's reduction policy.

Adding an unconnected EquivalentInjection must not change the endpoints of an otherwise unchanged switch. Reordering switches must preserve the derived network. A retained closed switch and its supplied TN membership must have an explained, reproducible result after reduction.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7 and 2.21. The code supports documenting a vendor interpretation burden; it does not establish which policy the normative standard requires.
