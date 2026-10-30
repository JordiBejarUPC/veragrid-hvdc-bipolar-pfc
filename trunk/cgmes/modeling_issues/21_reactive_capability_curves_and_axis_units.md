# Specify executable capability-curve examples with explicit axis units

**Classification:** Numerical interoperability and conversion coverage. **Applies to:** Both versions where capability curves are supplied.

## Problem and current workaround

Curve ordinate values obtain their meaning from a separate Curve object containing axis units and style. SynchronousMachine can reference InitialReactiveCapabilityCurve; converter capability curves use a related mechanism. A consumer must reconstruct membership, axis meaning, interpolation, and units before obtaining a feasible P/Q boundary.

The reviewed generator converter reads scalar `minQ` and `maxQ` and does not transfer InitialReactiveCapabilityCurve into a VeraGrid capability curve. The converter path likewise does not transfer its capability curve. Successful parsing therefore does not imply preservation of the feasible operating region.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `SynchronousMachine`: `SynchronousMachine.InitialReactiveCapabilityCurve`, `SynchronousMachine.minQ`, `SynchronousMachine.maxQ` | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/synchronous_machine.py#L18) | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/synchronous_machine.py#L16) |
| `Curve`: `Curve.xUnit`, `Curve.y1Unit`, `Curve.y2Unit`, `Curve.curveStyle`, `Curve.CurveDatas` | [Curve](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/curve.py#L18) | [Curve](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/curve.py#L18) |
| `CurveData`: `CurveData.Curve`, `CurveData.xvalue`, `CurveData.y1value`, `CurveData.y2value` | [CurveData](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/curve_data.py#L17) | [CurveData](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/curve_data.py#L18) |
| `VsConverter`: `VsConverter.CapabilityCurve` | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/vs_converter.py#L16) | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/vs_converter.py#L17) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Scalar generator limits](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2801): `get_gcdev_generators()`.
- [Converter construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2350): `get_gcdev_vsc_converters()`.
- [Curve axes and membership](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/curve.py) and [point ordinates](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/curve_data.py).

## Request to ENTSO-e and acceptance criteria

Publish capability-curve examples that define physical axis quantities, unit conversion, point order, interpolation, valid domain, and interaction with scalar limits. Require consumers to identify unsupported curves rather than silently imply full fidelity from scalar bounds.

An asymmetric P/Q curve should produce specified Q bounds at several P values, including endpoints. Equivalent supported unit encodings must yield identical physical limits. Missing units, duplicate abscissae, and scalar/curve conflicts need explicit expected outcomes. The implementation omission is separate from whether the format already specifies each rule.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.11 and 2.14. Curves do have unit metadata; the issue is preserving and applying it consistently, not asserting that it is absent.
