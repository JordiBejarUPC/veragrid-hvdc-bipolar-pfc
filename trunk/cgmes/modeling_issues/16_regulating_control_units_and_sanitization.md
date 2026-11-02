# Make regulating-control units explicit before sanitizing voltage targets

**Classification:** Unit interpretation and importer compatibility assumption. **Applies to:** Both versions.

## Problem and current workaround

`get_regulating_control_params()` treats voltage-mode `targetValue` as already expressed on the same engineering scale as nominal voltage. Its comment explicitly says no additional `targetValueUnitMultiplier` scaling is applied. The schema nevertheless carries a multiplier for the target.

The resulting per-unit setpoint is replaced with 1.0 when missing, non-finite, or outside [0.5, 1.5]. This protects numerical conversion, but can hide a scaling disagreement behind a plausible operating target. External-grid and HVDC paths also interpret targets, with separate fallback/clamping policies.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `RegulatingControl`: `RegulatingControl.mode`, `RegulatingControl.targetValue`, `RegulatingControl.targetValueUnitMultiplier` | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_control.py#L19) | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py#L18) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |
| `VsConverter`: `VsConverter.targetUpcc` | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/vs_converter.py#L27) | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/vs_converter.py#L27) |
| `EquivalentInjection`: `EquivalentInjection.regulationTarget` | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equivalent_injection.py#L29) | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equivalent_injection.py#L29) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Unit assumption and normalization](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L1107): `get_regulating_control_params()`.
- [Setpoint sanitization](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L25): `sanitize_voltage_setpoint()`.
- [Target/multiplier metadata](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py).
- [HVDC target clamping](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2449).

## Request to ENTSO-e and acceptance criteria

Please confirm the relationship between RegulatingControl.mode, targetValue, and targetValueUnitMultiplier, including worked raw-value and engineering-unit examples that exclude double scaling.

Establish one documented unit-normalization boundary, specifying whether parsed values are raw or normalized and when multipliers apply. Preserve the original value, multiplier, nominal-voltage source, and reason for any replacement. Do not blindly apply an extra multiplier without checking existing producer conventions.

Two supported encodings of the same physical target must give the same per-unit setpoint, without double scaling. An unsupported or contradictory scale must produce an explicit units error. A fallback to 1.0 must remain distinguishable from an intentional 1.0 target.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7 and 2.14. This draft identifies an implementation assumption; it does not independently adjudicate the normative encoding rules.
