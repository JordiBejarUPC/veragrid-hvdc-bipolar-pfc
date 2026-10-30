# Define a loss-accounted numerical mapping for operational limits

**Classification:** Interoperability guidance and conversion coverage. **Applies to:** Both versions.

## Problem and current workaround

The shared rating builder supports CurrentLimit with permanent limits and temporary durations of exactly 900 or 60 seconds. It takes the minimum supported rating per equipment and duration, warns for other kinds/durations, and warns that ActivePowerLimit and ApparentPowerLimit are unsupported. Limit direction is not used in that aggregation.

Branch converters substitute 9999 MVA when no supported rating is found, with default contingency and protection factors. Switch ratings follow another path that overwrites the previous current value without the same duration classification. The same source limit inventory can consequently have different interpretations by equipment class.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `CurrentLimit`: `CurrentLimit.value` | [CurrentLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/current_limit.py#L13) | [CurrentLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/current_limit.py#L14) |
| `ActivePowerLimit`: `ActivePowerLimit.value` | [ActivePowerLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/active_power_limit.py#L13) | [ActivePowerLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/active_power_limit.py#L14) |
| `ApparentPowerLimit`: `ApparentPowerLimit.value` | [ApparentPowerLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/apparent_power_limit.py#L13) | [ApparentPowerLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/apparent_power_limit.py#L14) |
| `OperationalLimitType`: `OperationalLimitType.limitType`, `OperationalLimitType.kind`, `OperationalLimitType.acceptableDuration`, `OperationalLimitType.direction`, `OperationalLimitType.isInfiniteDuration` | [OperationalLimitType](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/operational_limit_type.py#L18); not declared here: `kind`, `isInfiniteDuration` | [OperationalLimitType](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit_type.py#L20); not declared here: `limitType` |
| `OperationalLimitSet`: `OperationalLimitSet.Terminal`, `OperationalLimitSet.Equipment` | [OperationalLimitSet](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/operational_limit_set.py#L19) | [OperationalLimitSet](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit_set.py#L18) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Quantity/duration filtering](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L280): `build_cgmes_limit_dicts()`.
- [Branch fallback ratings](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3077): `get_gcdev_ac_lines()`.
- [Switch-specific aggregation](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L4506): `get_gcdev_switches()`.

## Request to ENTSO-e and acceptance criteria

Publish worked numerical examples for CurrentLimit, ActivePowerLimit, and ApparentPowerLimit, including direction, end attachment, infinite duration, and multiple temporary durations. Define what a consumer must report when its solver supports only a reduced limit model; absence of a supported limit must remain distinguishable from an explicit large rating.

Use a branch with unequal terminal limits, lower/upper directions, and 60/300/900-second temporary limits. Expected retained constraints and any permitted reduction must be explicit and independent of serialization order. VeraGrid's current omissions are implementation limitations, not evidence that CGMES lacks these fields.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.5, 2.7, and 2.14.
