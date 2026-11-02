# Give tap tables explicit ownership, coverage, and exact electrical semantics

**Classification:** Collection-model design and conversion coverage. **Applies to:** Ratio tables in both versions; phase tables where represented.

## Problem and current workaround

The ratio-table importer scans the complete RatioTapChangerTablePoint inventory and selects points by their table reference. It overlays exact `ratio`, `r`, and `x` values on arrays that were initialized from a linear approximation. Missing points therefore leave a mixture of exact and synthesized values; repeated step indices overwrite earlier entries.

The helper does not consume point `g` or `b`. Phase-table classes exist in the model, but the main tap conversion loop does not traverse PhaseTapChangerTabular. A parsed table is therefore not evidence that its electrical behavior survives conversion.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `RatioTapChanger`: `RatioTapChanger.RatioTapChangerTable` | [RatioTapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ratio_tap_changer.py#L19) | [RatioTapChanger](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ratio_tap_changer.py#L18) |
| `RatioTapChangerTable`: `RatioTapChangerTable.RatioTapChangerTablePoint` | [RatioTapChangerTable](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ratio_tap_changer_table.py#L19) | [RatioTapChangerTable](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ratio_tap_changer_table.py#L18) |
| `RatioTapChangerTablePoint`: `RatioTapChangerTablePoint.RatioTapChangerTable`, `RatioTapChangerTablePoint.step`, `RatioTapChangerTablePoint.ratio`, `RatioTapChangerTablePoint.r`, `RatioTapChangerTablePoint.x`, `RatioTapChangerTablePoint.g`, `RatioTapChangerTablePoint.b` | [RatioTapChangerTablePoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ratio_tap_changer_table_point.py#L16) | [RatioTapChangerTablePoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ratio_tap_changer_table_point.py#L16) |
| `PhaseTapChangerTabular`: `PhaseTapChangerTabular.PhaseTapChangerTable` | [PhaseTapChangerTabular](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/phase_tap_changer_tabular.py#L16) | [PhaseTapChangerTabular](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/phase_tap_changer_tabular.py#L16) |
| `PhaseTapChangerTablePoint`: `PhaseTapChangerTablePoint.PhaseTapChangerTable`, `PhaseTapChangerTablePoint.angle` | [PhaseTapChangerTablePoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/phase_tap_changer_table_point.py#L16) | [PhaseTapChangerTablePoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/phase_tap_changer_table_point.py#L16) |
| `TapChangerTablePoint`: `TapChangerTablePoint.step`, `TapChangerTablePoint.ratio`, `TapChangerTablePoint.r`, `TapChangerTablePoint.x`, `TapChangerTablePoint.g`, `TapChangerTablePoint.b` | [TapChangerTablePoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/tap_changer_table_point.py#L17) | [TapChangerTablePoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/tap_changer_table_point.py#L18) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Ratio table overlay](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3839): `apply_ratio_tap_changer_table_points()`.
- [Tap-class conversion loop](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3901).
- [Point fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ratio_tap_changer_table_point.py).
- [Bidirectional phase-table associations](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/phase_tap_changer_table.py).

## Request to ENTSO-e and acceptance criteria

Please specify table ownership, per-step completeness, duplicate-step handling, correction-factor meaning, and the required behavior when a table or subclass is unsupported by a consumer.

Define one owned, step-indexed table with validated coverage, uniqueness, units, and an explicit interpolation policy. Preserve every supported correction term and report unsupported ones. Distinguish unavailable tables from complete exact tables and partial approximations.

An irregular ratio table must survive import at every position. Duplicate and missing steps must be diagnosed deterministically. Table order must not change the result. A phase-table-only tap must either retain its phase/ratio behavior or generate a precise unsupported-model diagnostic. Verify non-regulating recalculation does not overwrite table values.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.11, 2.12, and 2.14.
