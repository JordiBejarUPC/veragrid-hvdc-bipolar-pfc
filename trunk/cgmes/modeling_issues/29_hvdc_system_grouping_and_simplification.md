# Define complete HVDC system boundaries and a verifiable two-terminal reduction

**Classification:** Cross-model grouping and approximation contract. **Applies to:** Both versions.

## Problem and current workaround

The simplified HVDC path reconstructs a pair of converters through DC terminal memberships and accepts only one DC line segment with exactly two associated converters. It derives transfer from `abs(first_converter.p)`, uses that converter's rated DC voltage, clamps AC voltage targets to [0.9, 1.1], and leaves the HVDC rating at the receiving device's default.

This is a restricted reduction of a graph, not a general representation of an HVDC system. Serial segments, DC switches, multiple poles, or more converters require another interpretation. Identifying an administratively separate HVDC model is also insufficient without its AC endpoint and control dependencies.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `DCLineSegment`: `DCLineSegment.resistance`, `DCLineSegment.length` | [DCLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_line_segment.py#L19) | [DCLineSegment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_line_segment.py#L15) |
| `DCLine` | [DCLine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_line.py) | [DCLine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_line.py) |
| `DCConverterUnit`: `DCConverterUnit.operationMode` | [DCConverterUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_converter_unit.py#L17) | [DCConverterUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_converter_unit.py#L19) |
| `ACDCConverter`: `ACDCConverter.p`, `ACDCConverter.ratedUdc`, `ACDCConverter.PccTerminal`, `ACDCConverter.DCTerminals` | [ACDCConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converter.py#L33) | [ACDCConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converter.py#L36) |
| `VsConverter`: `VsConverter.targetUpcc`, `VsConverter.pPccControl`, `VsConverter.qPccControl` | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/vs_converter.py#L27) | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/vs_converter.py#L27) |
| `FullModel`: `FullModel.DependentOn` | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L32) | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L32) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Two-converter graph reconstruction and reduction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2449): `get_gcdev_hvdc_from_dcline_and_vscs()`.
- [Detailed/simplified selection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034): `cgmes_to_veragrid()`.
- [DC grouping helper](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2611): `get_gcdev_branch_groups()`; it is not invoked by the reviewed top-level converter.

## Request to ENTSO-e and acceptance criteria

Provide a complete HVDC system grouping/dependency example and define the conditions for a two-terminal active-power equivalent, including endpoint orientation, losses, limits, outage state, and discarded controls.

Reordering converters must not reverse the physical transfer. A reversed dispatch must remain reversed. A two-segment link must not be duplicated or silently omitted. Multiterminal systems must retain their graph or be explicitly unsupported. The paper's claim that separate IGMs are mandatory needs process-specific evidence; this draft does not assume it.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.16, 2.17, and 2.19.
