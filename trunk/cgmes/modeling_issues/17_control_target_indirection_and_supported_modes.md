# Preserve control location, mode, enablement, and deadband as separate quantities

**Classification:** Exchange-model indirection and conversion coverage. **Applies to:** Both versions.

## Problem and current workaround

To configure a generator or shunt controller, the importer follows equipment → RegulatingControl → Terminal → CN/TN → bus, then traverses voltage associations to normalize the target. Missing control location or unsuitable container information can disable regulation and restore a 1.0 setpoint.

The shared helper accepts voltage regulation only; other modes are reported and disabled. Shunt conversion maps enabled voltage control to Continuous without consuming `RegulatingControl.discrete` or `targetDeadband`. Tap conversion selects module/phase modes, but does not copy the complete target/deadband contract in that function.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `RegulatingCondEq`: `RegulatingCondEq.RegulatingControl`, `RegulatingCondEq.controlEnabled` | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_cond_eq.py#L15) | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_cond_eq.py#L16) |
| `RegulatingControl`: `RegulatingControl.Terminal`, `RegulatingControl.mode`, `RegulatingControl.enabled`, `RegulatingControl.discrete`, `RegulatingControl.targetDeadband`, `RegulatingControl.targetValue` | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_control.py#L17) | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py#L19) |
| `Terminal`: `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L27) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L29) |
| `TapChanger`: `TapChanger.TapChangerControl`, `TapChanger.controlEnabled` | [TapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/tap_changer.py#L26) | [TapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/tap_changer.py#L28) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Shared control traversal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L1107): `get_regulating_control_params()`.
- [Tap control mapping](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3901).
- [Shunt controller mapping](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L4248).
- [Declared controller fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py).

## Request to ENTSO-e and acceptance criteria

Please provide numerical mappings for local/remote control targets, enablement, discrete behavior, and deadband, and specify how consumers report unsupported modes.

Normalize controls into an explicit controlled location, physical target, supported mode, enablement, and discrete/deadband behavior. Keep unavailable location separate from a disabled controller. Report every unsupported control mode or discarded behavior.

A remote voltage controller must resolve to the same physical location in CN and TN views. Disabled control must retain the equipment's electrical state. A discrete shunt deadband must either be represented or explicitly reported as unsupported. A tap controller with a supplied target must not silently use an unrelated default target.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.2–2.4 and 2.7. Terminals also carry meaningful control-location semantics; simplifying them must preserve that information.
