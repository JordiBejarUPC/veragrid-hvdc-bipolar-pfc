# Define numerical readiness separately from RDF/profile conformance

**Classification:** Validation architecture and conformance examples. **Applies to:** Both versions.

## Problem and current workaround

The importer performs scalar/enum conversion, reference resolution, and missing mandatory-property diagnostics. Terminal cardinality is checked non-fatally before conversion, and later routines can omit equipment, supply defaults, or synthesize boundary devices. A Base.check() hook simply returns true in the reviewed base class.

These checks do not by themselves establish that the assembled network has usable voltage bases, a consistent island/control configuration, finite numerical parameters, or a faithful mapping of all injections. Conversely, graph cycles or missing solved results alone do not establish that a physical model is invalid.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `Terminal`: `Terminal.ConductingEquipment`, `Terminal.ConnectivityNode`, `Terminal.TopologicalNode` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L26) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L28) |
| `ConductingEquipment`: `ConductingEquipment.BaseVoltage` | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L18) | [ConductingEquipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L18) |
| `BaseVoltage`: `BaseVoltage.nominalVoltage` | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/base_voltage.py#L20) | [BaseVoltage](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22) |
| `PowerTransformerEnd`: `PowerTransformerEnd.ratedU`, `PowerTransformerEnd.r`, `PowerTransformerEnd.x` | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer_end.py#L23) | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py#L21) |
| `RegulatingControl`: `RegulatingControl.Terminal`, `RegulatingControl.mode`, `RegulatingControl.targetValue` | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_control.py#L17) | [RegulatingControl](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_control.py#L19) |
| `SvPowerFlow`: `SvPowerFlow.Terminal`, `SvPowerFlow.p`, `SvPowerFlow.q` | [SvPowerFlow](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/sv_power_flow.py#L16) | [SvPowerFlow](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_power_flow.py#L20) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Typing/reference/mandatory checks](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_circuit.py#L471): `find_references()`.
- [Base validation hook](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/base.py#L283): `Base.check()`.
- [Non-fatal endpoint pre-check](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L686).
- [Recovery and final model construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034).

## Request to ENTSO-e and acceptance criteria

Define separate reports for profile conformance, assembly completeness, numerical-model completeness, and solved-state consistency. Provide small examples that are structurally valid but numerically unusable, and usable unsolved models without SV results. Publish expected diagnoses alongside solved references where appropriate.

A missing essential voltage base, unresolved injection endpoint, contradictory controller assignment, or unsupported electrical class must prevent an unqualified numerical-readiness claim. Distinguish pre-solve structural/algebraic checks from Kirchhoff residual checks that require a state. SHACL and relational typing can support validation, but neither alone proves numerical correctness.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.1, 2.6, and 2.18. This refines the paper's validation critique without asserting that SHACL cannot express useful electrical constraints.
