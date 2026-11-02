# Provide a faithful StaticVarCompensator load-flow mapping

**Classification:** Device-model reduction and consumer coverage. **Applies to:** Both versions.

## Problem and current workaround

StaticVarCompensator combines operating reactive power, physical capability quantities, an SVC control mode, a voltage setpoint, and an optional generic regulating control. VeraGrid imports it as a one-step ControllableShunt, uses operating `q` as B, and invents symmetric B bounds from |q| or ±9999 when q is zero.

The converter does not derive bounds from the supplied capacitive/inductive ratings or transfer the complete SVC slope behavior. It also obtains a remote controlled bus from the generic helper without passing it to the resulting shunt. Operating state therefore substitutes for capability in this approximation.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties                                                                                                                                                                                                                     | 2.4.15 definition                                                                                                                                                                                      | 3.0.0 definition                                                                                                                                                                                      |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `StaticVarCompensator`: `StaticVarCompensator.q`, `StaticVarCompensator.capacitiveRating`, `StaticVarCompensator.inductiveRating`, `StaticVarCompensator.slope`, `StaticVarCompensator.sVCControlMode`, `StaticVarCompensator.voltageSetPoint` | [StaticVarCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/static_var_compensator.py#L18) | [StaticVarCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/static_var_compensator.py#L18) |
| `RegulatingCondEq`: `RegulatingCondEq.RegulatingControl`                                                                                                                                                                                       | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_cond_eq.py#L15)         | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_cond_eq.py#L16)         |
| `RegulatingControl`: `RegulatingControl.Terminal`, `RegulatingControl.mode`, `RegulatingControl.targetValue`                                                                                                                                   | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_control.py#L17)        | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py#L19)        |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [SVC approximation](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L4419): `get_gcdev_static_var_compensators()`.
- [Physical and control fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/static_var_compensator.py).
- [Generic control location](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L1107): `get_regulating_control_params()`.

## Request to ENTSO-e and acceptance criteria

Provide a worked conversion to a numerical SVC model, distinguishing Q injection, voltage-dependent susceptance, physical limits, droop, and local/remote control. Define which reductions qualify for each supported study and require explicit disclosure of unsupported behavior.

A zero-Q operating point with nonzero SVC capability must retain that capability. Unequal capacitive/inductive ratings must not become symmetric by assumption. A remote voltage-control terminal must remain identifiable. Validate Q signs and voltage dependence at more than one voltage. These are observed limitations of this importer, not missing CGMES attributes.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7, 2.14, and 2.18.
