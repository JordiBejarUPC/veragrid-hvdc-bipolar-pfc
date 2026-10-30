# Make shunt section values, indexing, and state precedence explicit

**Classification:** Representation mismatch and numerical mapping guidance. **Applies to:** Both versions.

## Problem and current workaround

Linear shunts specify per-section admittance and section counts. Nonlinear shunts reference separately stored points keyed by `sectionNumber`. The importer sorts points, multiplies their admittances by nominal voltage squared, treats the results as cumulative, and differences adjacent values to form VeraGrid's incremental steps.

CGMES section count is mapped to a zero-based step using `sections - 1`. The nonlinear zero-section path also clears B/G and marks the device inactive. Linear and nonlinear zero-section handling differ. SvShuntCompensatorSections is represented, but this conversion reads the shunt's `sections` directly.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `ShuntCompensator`: `ShuntCompensator.sections`, `ShuntCompensator.maximumSections`, `ShuntCompensator.normalSections`, `ShuntCompensator.nomU` | [ShuntCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/shunt_compensator.py#L27) | [ShuntCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/shunt_compensator.py#L26) |
| `LinearShuntCompensator`: `LinearShuntCompensator.gPerSection`, `LinearShuntCompensator.bPerSection` | [LinearShuntCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/linear_shunt_compensator.py#L16) | [LinearShuntCompensator](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/linear_shunt_compensator.py#L14) |
| `NonlinearShuntCompensatorPoint`: `NonlinearShuntCompensatorPoint.NonlinearShuntCompensator`, `NonlinearShuntCompensatorPoint.sectionNumber`, `NonlinearShuntCompensatorPoint.g`, `NonlinearShuntCompensatorPoint.b` | [NonlinearShuntCompensatorPoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/nonlinear_shunt_compensator_point.py#L16) | [NonlinearShuntCompensatorPoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/nonlinear_shunt_compensator_point.py#L16) |
| `SvShuntCompensatorSections`: `SvShuntCompensatorSections.ShuntCompensator`, `SvShuntCompensatorSections.sections` | [SvShuntCompensatorSections](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/sv_shunt_compensator_sections.py#L17) | [SvShuntCompensatorSections](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_shunt_compensator_sections.py#L16) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Linear and nonlinear section conversion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L4248): `get_gcdev_controllable_shunts()`.
- [Admittance scaling](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L713): `get_values_shunt()`.
- [Section fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/shunt_compensator.py) and [nonlinear points](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/nonlinear_shunt_compensator_point.py).

## Request to ENTSO-e and acceptance criteria

Publish exact examples distinguishing cumulative from incremental point values, physical section count from array index, and in-service equipment from zero energized sections. Clarify SSH versus SV section authority for input and solved snapshots.

Provide expected admittance for zero, one, and multiple active sections, unequal nonlinear increments, and any permitted fractional count. Missing/duplicate section numbers must be diagnosed. A zero-section device that remains in service must not become indistinguishable from an unavailable device. These are requests to verify the mapping against profile rules, not assertions that no such rules exist.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7, 2.11, 2.14, and 2.18.
