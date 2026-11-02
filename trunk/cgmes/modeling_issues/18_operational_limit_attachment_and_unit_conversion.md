# Normalize limit attachment without requiring a terminal traversal for every rating

**Classification:** Exchange representation and conversion gap. **Applies to:** Both versions.

## Problem and current workaround

Obtaining a branch rating requires CurrentLimit → OperationalLimitSet → Terminal → ConductingEquipment and a separate terminal-voltage traversal. The imported current is converted to MVA using nominal voltage and √3, then stored at equipment level.

The schema also represents `OperationalLimitSet.Equipment`, but `build_cgmes_limit_dicts()` follows the Terminal path. Equipment-attached sets therefore lack an equivalent explicit handling path in this helper. DC-terminal voltage recovery reports that it cannot obtain a nominal voltage, and the AC three-phase conversion would not be a suitable generic DC rule anyway.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `CurrentLimit`: `CurrentLimit.value` | [CurrentLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/current_limit.py#L13) | [CurrentLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/current_limit.py#L14) |
| `OperationalLimit`: `OperationalLimit.OperationalLimitSet`, `OperationalLimit.OperationalLimitType` | [OperationalLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/operational_limit.py#L16) | [OperationalLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit.py#L19) |
| `OperationalLimitSet`: `OperationalLimitSet.Terminal`, `OperationalLimitSet.Equipment` | [OperationalLimitSet](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/operational_limit_set.py#L19) | [OperationalLimitSet](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit_set.py#L18) |
| `Terminal`: `Terminal.ConductingEquipment` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L26) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L28) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Limit traversal and conversion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L280): `build_cgmes_limit_dicts()`.
- [Terminal-voltage recovery](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L752): `get_voltage_terminal()`.
- [Two attachment fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit_set.py).
- [Separate switch-rating traversal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L4506): `get_gcdev_switches()`.

## Request to ENTSO-e and acceptance criteria

Please specify the supported OperationalLimitSet.Terminal and OperationalLimitSet.Equipment attachment cases, with AC/DC quantity-specific examples and expected terminal-to-equipment reduction.

Normalize a limit into its equipment, optional end/terminal, quantity, units, and applicability before applying a solver-specific rating conversion. Handle both attachment forms supported by the relevant profile explicitly. Keep current limits available in their original units; a nominal-voltage MVA equivalent is an approximation for current enforcement away from nominal voltage.

Equivalent supported terminal- and equipment-attached limits must reach the same device. Missing voltage must not create an unqualified rating. AC and DC rules must be distinct. End-specific limits must retain their attachment and provenance.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.5, 2.6, 2.7, and 2.14.
