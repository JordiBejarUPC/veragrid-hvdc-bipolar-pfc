# Specify canonical identity and collision-safe cross-model reference rules

**Classification:** Serialization compatibility and identity semantics. **Applies to:** Both versions.

## Problem and current workaround

References can arrive as RDF fragments, UUID URNs, hyphenated or compact IDs, and class-prefixed tokens. The importer generates alternative spellings, indexes rdfid/uuid/mRID, tries model and boundary stores, and tracks ambiguous aliases. XML parsing separately strips underscores and fragment markers; internal UUID conversion removes hyphens and underscores.

This is extensive recovery for a fundamental relational key. Identity normalization must not equate distinct resources, and an mRID match must have a defined relationship to RDF subject identity and modeling authority. The strict path and tolerant aliases also need consistent collision handling.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `IdentifiedObject`: `IdentifiedObject.mRID` | [IdentifiedObject](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/identified_object.py#L20) | [IdentifiedObject](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/identified_object.py#L18) |
| `FullModel`: `FullModel.modelingAuthoritySet`, `FullModel.DependentOn` | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L29) | [FullModel](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L29) |
| `Terminal`: `Terminal.ConductingEquipment`, `Terminal.ConnectivityNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L26) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L28) |
| `BoundaryPoint`: `BoundaryPoint.ConnectivityNode` | Class not present in reviewed schema | [BoundaryPoint](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/boundary_point.py#L32) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [XML subject/reference extraction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py#L26): `find_id()`.
- [Internal ID conversion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/base.py#L48): `rfid2uuid()`.
- [Candidate aliases and ambiguity index](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L198): reference normalization/index helpers.
- [Main/boundary lookup precedence](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L335): `resolve_reference_token()`.

## Request to ENTSO-e and acceptance criteria

Publish canonical identity examples spanning RDF about/ID/resource, UUID URNs, mRID, and cross-model/boundary references. State which alternate encodings are equivalent and which are invalid; require a diagnostic when recovery uses a noncanonical alias.

Equivalent supported references must resolve to one object. Distinct resources that normalize to the same token must be reported rather than arbitrarily merged. A same-mRID collision across two model authorities needs a specified outcome. These recovery paths show interoperability burden, not proof that every spelling is standard-conformant.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.1, 2.7, and 2.16.
