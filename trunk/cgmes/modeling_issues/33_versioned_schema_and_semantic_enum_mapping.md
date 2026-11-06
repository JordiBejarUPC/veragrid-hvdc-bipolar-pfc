# Publish tested semantic migrations between CGMES versions

**Classification:** Cross-version consumer compatibility. **Applies to:** 2.4.15 ↔ 3.0.0.

## Problem and current workaround

The importer maintains two generated object families and uses common conversion routines. OperationalLimitType changes from `limitType: LimitTypeKind` to `kind: LimitKind`. A helper accepts either property name, but the rating builder compares the returned value only with LimitTypeKind members.

These are separate Python enums, so matching lexical values do not make their members equal. This is a concrete consumer failure mode: normalizing the attribute name without normalizing its semantics is incomplete. The parser also records the most recently detected version without a mixed-version consistency check in that load loop.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `OperationalLimitType`: `OperationalLimitType.limitType`, `OperationalLimitType.kind`, `OperationalLimitType.acceptableDuration` | [OperationalLimitType](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/operational_limit_type.py#L18); not declared here: `kind` | [OperationalLimitType](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit_type.py#L20); not declared here: `limitType` |
| `CurrentLimit`: `CurrentLimit.value` | [CurrentLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/current_limit.py#L13) | [CurrentLimit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/current_limit.py#L14) |
| `FullModel`: `FullModel.profile`, `FullModel.version` | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L26) | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L26) |
| `VsConverter`: `VsConverter.uf`, `VsConverter.uv` | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/vs_converter.py#L20); not declared here: `uv` | [VsConverter](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/vs_converter.py#L20); not declared here: `uf` |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Attribute compatibility helper and enum comparisons](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L259): `get_operational_limit_kind()` and `build_cgmes_limit_dicts()`.
- [2.4.15 limit type](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/operational_limit_type.py) and [3.0 limit type](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/operational_limit_type.py).
- [Enum definitions](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_enums.py#L537): LimitTypeKind; [LimitKind](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_enums.py#L1586).
- [Per-file version selection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py#L432).

## Request to ENTSO-e and acceptance criteria

Provide machine-readable semantic migration mappings and paired conformance datasets for renamed fields, changed enum types, association changes, and incompatible mixtures. Identify which changes preserve meaning and which require a modeling decision.

Equivalent permanent/temporary limits in each version must produce the same physical constraints. Mixed-version input must not be interpreted solely using the last recognized file. The enum comparison is a VeraGrid implementation defect; it must not be submitted as proof that CGMES 3.0 itself cannot express ratings.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7–2.9.
