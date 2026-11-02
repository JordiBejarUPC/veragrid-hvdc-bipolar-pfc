# Separate tap electrical behavior from regulation enablement and class naming

**Classification:** Modeling mismatch and compatibility code. **Applies to:** Both versions where the corresponding tap classes are available.

## Problem and current workaround

The importer reads `stepVoltageIncrement` or `voltageStepIncrement` depending on tap class, translates a signed CGMES step interval to zero-based VeraGrid indices, and clamps imported positions to that interval.

For a non-regulating ratio tap, it temporarily changes the internal tap type to VoltageRegulation and recalculates the ratio before changing the type back. A disabled controller must still leave the physical off-nominal tap ratio in force; the temporary type change shows that electrical mechanism and controller state are coupled in the mapping.

The conversion loop processes ratio, symmetrical phase, and asymmetrical phase classes. Other represented phase-tap classes need an explicit support decision.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `TapChanger`: `TapChanger.lowStep`, `TapChanger.highStep`, `TapChanger.neutralStep`, `TapChanger.normalStep`, `TapChanger.step`, `TapChanger.controlEnabled`, `TapChanger.TapChangerControl` | [TapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/tap_changer.py#L19) | [TapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/tap_changer.py#L20) |
| `RatioTapChanger`: `RatioTapChanger.stepVoltageIncrement`, `RatioTapChanger.TransformerEnd` | [RatioTapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ratio_tap_changer.py#L18) | [RatioTapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ratio_tap_changer.py#L17) |
| `PhaseTapChangerNonLinear`: `PhaseTapChangerNonLinear.voltageStepIncrement` | [PhaseTapChangerNonLinear](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/phase_tap_changer_non_linear.py#L13) | [PhaseTapChangerNonLinear](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/phase_tap_changer_non_linear.py#L13) |
| `PhaseTapChanger`: `PhaseTapChanger.TransformerEnd` | [PhaseTapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/phase_tap_changer.py#L17) | [PhaseTapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/phase_tap_changer.py#L18) |
| `RegulatingControl`: `RegulatingControl.enabled` | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_control.py#L21) | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py#L21) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Increment-name normalization](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3811): `get_tap_step_voltage_increment()`.
- [Position normalization](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3839): `apply_ratio_tap_changer_table_points()`.
- [Supported loops and temporary type change](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3901): `get_transformer_tap_changers()`.

## Request to ENTSO-e and acceptance criteria

Please give a normalized electrical interpretation for each supported TapChanger subclass, separating tap position/ratio from enabled regulation and defining step coordinate conventions.

Specify the tap mechanism independently from whether its controller is enabled. Normalize position coordinates and increment units once, and diagnose out-of-range positions. Explicitly report unsupported tap subclasses rather than leave their omission implicit.

A fixed non-neutral tap must retain the same electrical ratio as an enabled tap at the same position. Intervals with negative, zero, and positive low steps must map correctly. Disabling regulation must not erase exact table ratios. Both versions should produce equivalent ratios for equivalent mechanisms.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.2, 2.7, and 2.11.
