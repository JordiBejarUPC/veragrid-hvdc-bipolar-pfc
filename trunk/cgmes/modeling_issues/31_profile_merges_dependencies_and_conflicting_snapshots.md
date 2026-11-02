# Make profile assembly deterministic and reject conflicting snapshots

**Classification:** Exchange packaging and merge semantics. **Applies to:** Both versions.

## Problem and current workaround

The parser reads XML/ZIP members in input order and merges class/ID/property dictionaries. A later unequal value overwrites an earlier value. Per-overwrite warnings default off. `sort_cgmes_files()` exists, but the reviewed `load_files()` does not call it or validate an entire model-dependency graph before merging.

FullModel metadata and DifferenceModel data are recognized, and headerless files may be imported as extension profiles. Header recognition is not equivalent to applying a difference model's update/removal semantics. Once merged, conflicting values can lose their per-file provenance, and values from different scenarios may appear to form one object.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `FullModel`: `FullModel.DependentOn`, `FullModel.Supersedes`, `FullModel.scenarioTime`, `FullModel.created`, `FullModel.version`, `FullModel.profile` | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L32) | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L32) |
| `Switch`: `Switch.open` | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/switch.py#L16) | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/switch.py#L21) |
| `SvSwitch`: `SvSwitch.open` | Class not present in reviewed schema | [SvSwitch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_switch.py#L17) |
| `SvVoltage`: `SvVoltage.v`, `SvVoltage.angle` | [SvVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/sv_voltage.py#L17) | [SvVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_voltage.py#L18) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Overwrite behavior](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py#L169): `merge()`.
- [Header routing](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py#L246): `process_cgmes_file_data()`.
- [Actual load order](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py#L432): `CgmesDataParser.load_files()`.

## Request to ENTSO-e and acceptance criteria

Provide a deterministic assembly contract for FullModel dependencies, scenario time, supersession, and DifferenceModel operations. Include an example of a complete standalone package and define the required behavior for contradictory profiles. Preserve the identity of the model and file contributing each property.

Permuting an equivalent complete file set must preserve the resulting network. Mixing incompatible scenario times must be rejected or explicitly selected, not resolved by ZIP order. A difference that removes equipment must remove it according to specified semantics. This draft does not claim the current merge implementation implements all CGMES difference semantics.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.8, 2.12, 2.16, and 2.19.
