# Preserve converter technology and control equations in numerical mappings

**Classification:** Consumer model reduction and conformance examples. **Applies to:** Both versions.

## Problem and current workaround

The detailed converter path combines VsConverter and CsConverter inventories and creates a VeraGrid VSC for either class. It sets the same two controls for all converters: Pdc from the source `p`, and DC voltage magnitude of 1.0 p.u.

It does not map the source P/Q control kinds, DC targets, droop, loss coefficients, capabilities, or current-source firing/extinction-angle behavior in that constructor. Even the interpretation of AC-side `p` as a DC-side target needs a loss/sign convention. A successfully constructed object can therefore represent a different control problem from the source converter.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ACDCConverter`: `ACDCConverter.p`, `ACDCConverter.q`, `ACDCConverter.targetPpcc`, `ACDCConverter.targetUdc`, `ACDCConverter.idleLoss`, `ACDCConverter.resistiveLoss`, `ACDCConverter.switchingLoss` | [ACDCConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converter.py#L33) | [ACDCConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converter.py#L36) |
| `VsConverter`: `VsConverter.pPccControl`, `VsConverter.qPccControl`, `VsConverter.droop`, `VsConverter.targetQpcc`, `VsConverter.targetUpcc` | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/vs_converter.py#L23) | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/vs_converter.py#L23) |
| `CsConverter`: `CsConverter.operatingMode`, `CsConverter.pPccControl`, `CsConverter.targetAlpha`, `CsConverter.targetGamma`, `CsConverter.targetIdc` | [CsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/cs_converter.py#L23) | [CsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/cs_converter.py#L22) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Common VSC construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2350): `get_gcdev_vsc_converters()`.
- [Shared converter quantities](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converter.py).
- [Voltage-source control fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/vs_converter.py).
- [Current-source technology fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/cs_converter.py).

## Request to ENTSO-e and acceptance criteria

Publish small solved converter examples with explicit independent control equations, control targets, loss/sign conventions, and supported technology-specific constraints. Define mandatory reporting when a consumer substitutes one technology or control model for another.

Changing source control from DC-voltage regulation to fixed active power must change the receiving equation set. Paired converters must form a well-posed DC network with explicit voltage regulation. A CsConverter must retain its technology or be reported as an approximation. These omissions are in VeraGrid; the ENTSO-e request concerns interoperable reference mappings and conformance expectations.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.2, 2.7, 2.14, and 2.17.
