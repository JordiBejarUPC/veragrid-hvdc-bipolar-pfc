# CGMES modeling issues for ENTSO-e consideration

This folder contains 36 separate technical issue drafts based on the CGMES 2.4.15 and 3.0.0 import implementation. Each draft names the CGMES classes and properties involved, links their version-specific definitions and the conversion code, explains the modeling consequence, and makes a concrete request with proposed acceptance cases.

For the short review list, start with [the seven top issues](top_issues/README.md).

## Evidence and submission scope

The implementation baseline is VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. All external code links use that commit, so copying an individual draft into an ENTSO-e issue preserves its references. The reviewed paper is Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), dated 31 May 2026; the local source read was `/home/santi/Git/GitHub/Rethinking-CGMES/rethinking_cgmes.pdf`.

Official artifacts are published by ENTSO-E through its [CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). The [archived CGMES 2.4 RDFS](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES/Original/RDFS) and [archived CGMES 3.0 RDFS](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES/RDFS) identify the versioned vocabulary packages. The object tables in these drafts cite VeraGrid's generated definitions, with inherited properties referenced at their declaring class. They do not substitute for the normative specification or establish that every locally represented class belongs to every CGMES profile.

The drafts deliberately separate an exchange-design proposal, a request to clarify an existing rule, and an observed consumer defect or coverage limitation. A workaround demonstrates implementation burden; it does not prove that CGMES permits the problematic input. Where the format already supplies the relevant information, the request is for a reference mapping, conformance example, or explicit consumer capability reporting. Issues 12 and 33 especially describe importer defects and must not be represented as demonstrated standard defects.

No numerical fixtures were executed for this documentation task, and the proposed acceptance cases are not claimed reproductions. Exact IEC clause numbers and SHACL constraint identifiers were not independently audited. No issues have been filed and no importer code has been changed.

Documentation validation passed: all 36 drafts have the required sections and index entries; 377 class/property references match the reviewed generated declarations; 458 source links resolve to existing local files with in-range line anchors where supplied. This checks reference integrity against the local checkout, not HTTP availability or normative equivalence of the generated schemas.

## Draft index

| ID | Issue draft | Submission character |
| --- | --- | --- |
| 01 | [Make equipment endpoint cardinality explicit before numerical conversion](01_equipment_terminal_cardinality.md) | Design / constraints |
| 02 | [Give associations stable collection types and one ownership rule](02_inverse_associations_and_collection_shapes.md) | Association contract |
| 03 | [Define one authority for physical connectivity and derived topology](03_connectivity_and_topological_node_authority.md) | Topology authority |
| 04 | [Replace global switch-pairing heuristics with explicit topology rules](04_switch_pairing_heuristics_and_retained.md) | Compatibility clarification |
| 05 | [Separate equipment service state, terminal connection, and solved switch state](05_equipment_terminal_and_solved_state_precedence.md) | State precedence |
| 06 | [Provide an unambiguous nominal-voltage source for each electrical connection](06_nominal_voltage_sources_and_polymorphic_containers.md) | Voltage-source contract |
| 07 | [Keep missing electrical data distinguishable from numerical defaults](07_missing_voltage_and_numerical_parameter_substitution.md) | Recovery policy |
| 08 | [Review voltage propagation and automatic line-to-transformer conversion](08_voltage_recovery_and_line_reclassification.md) | Recovery policy |
| 09 | [Require explicit boundary conditions for one-ended AC lines](09_dangling_lines_and_synthetic_boundary_conditions.md) | Boundary design |
| 10 | [Make boundary-set dependencies complete, versioned, and verifiable](10_external_boundary_set_dependencies.md) | Dependency contract |
| 11 | [Reconcile angle references and balancing capability per derived island](11_slack_reference_and_island_reconciliation.md) | Island/reference contract |
| 12 | [Specify the projection of solved TN voltages onto physical connectivity nodes](12_state_voltage_mapping_to_connectivity_nodes.md) | Importer defect / example request |
| 13 | [Bind transformer windings to buses through their explicit terminal association](13_transformer_end_to_terminal_assignment.md) | Winding mapping |
| 14 | [Separate tap electrical behavior from regulation enablement and class naming](14_tap_mechanism_vs_control_enablement.md) | Tap interpretation |
| 15 | [Give tap tables explicit ownership, coverage, and exact electrical semantics](15_tap_tables_and_exact_per_step_parameters.md) | Table semantics / coverage |
| 16 | [Make regulating-control units explicit before sanitizing voltage targets](16_regulating_control_units_and_sanitization.md) | Unit interpretation |
| 17 | [Preserve control location, mode, enablement, and deadband as separate quantities](17_control_target_indirection_and_supported_modes.md) | Control mapping / coverage |
| 18 | [Normalize limit attachment without requiring a terminal traversal for every rating](18_operational_limit_attachment_and_unit_conversion.md) | Limit attachment |
| 19 | [Define a loss-accounted numerical mapping for operational limits](19_limit_quantities_durations_and_direction.md) | Limit reduction / coverage |
| 20 | [Clarify allocation of generating-unit constraints to individual machines](20_generating_units_and_machine_limit_allocation.md) | Aggregation semantics |
| 21 | [Specify executable capability-curve examples with explicit axis units](21_reactive_capability_curves_and_axis_units.md) | Curve mapping / coverage |
| 22 | [Define complete load-flow mappings for power-electronics generation and storage](22_power_electronics_generation_and_storage_mapping.md) | Importer coverage / example request |
| 23 | [Define when load-response model reduction is acceptable](23_load_response_models_and_zip_approximation.md) | Approximation contract |
| 24 | [Make shunt section values, indexing, and state precedence explicit](24_shunt_sections_curves_and_operating_state.md) | Shunt interpretation |
| 25 | [Provide a faithful StaticVarCompensator load-flow mapping](25_svc_reduction_to_controllable_shunt.md) | Importer approximation / example request |
| 26 | [Distinguish external injection, voltage reference, and network equivalent semantics](26_external_network_equivalents_and_signs.md) | Equivalent mapping / verification |
| 27 | [Define a traversable DC connection graph without position-based terminal inference](27_dc_terminal_graph_and_ground_handling.md) | DC graph contract |
| 28 | [Make the DC voltage base and pole-to-pole versus pole-to-ground convention explicit](28_dc_voltage_base_and_polarity.md) | DC base-voltage contract |
| 29 | [Define complete HVDC system boundaries and a verifiable two-terminal reduction](29_hvdc_system_grouping_and_simplification.md) | HVDC reduction / grouping |
| 30 | [Preserve converter technology and control equations in numerical mappings](30_converter_technology_and_control_fidelity.md) | Importer approximation / example request |
| 31 | [Make profile assembly deterministic and reject conflicting snapshots](31_profile_merges_dependencies_and_conflicting_snapshots.md) | Assembly contract |
| 32 | [Specify canonical identity and collision-safe cross-model reference rules](32_rdf_identity_mrid_and_tolerant_reference_matching.md) | Identity contract |
| 33 | [Publish tested semantic migrations between CGMES versions](33_versioned_schema_and_semantic_enum_mapping.md) | Importer defect / migration examples |
| 34 | [Require object-level accounting for dropped or unsupported model content](34_unknown_objects_and_conversion_loss_accounting.md) | Consumer loss accounting |
| 35 | [Define numerical readiness separately from RDF/profile conformance](35_structural_validation_and_numerical_readiness.md) | Numerical-readiness contract |
| 36 | [Provide an explicit mapping of winding connection and grounding to sequence networks](36_winding_connections_grounding_and_sequence_fidelity.md) | Study-specific importer coverage |

## How the paper informed the drafts

| Paper section | Treatment in these drafts |
| --- | --- |
| 2.1 Non-relational foundations | 01, 03, 27, 32, 35: endpoint, graph, and identity contracts. |
| 2.2 Polymorphism overload | 06, 14, 17, 20, 22, 30: typed voltage, device, and control mappings. |
| 2.3 Pointer casting | 06, 20: actual container and machine/unit traversals. |
| 2.4 Terminals | 01–05, 13, 17, 27: connection, state, winding, and control-location information. |
| 2.5 Objects as primitive data | 06–07, 18–19, 28: voltage bases and numerical limit access. |
| 2.6 Circular references | 02, 18, 35: association ownership and validation; an inverse-reference cycle alone is not an electrical error. |
| 2.7 Undefined implementation details | Concrete interpretation requests throughout; no assumption that every observed difficulty is unspecified. |
| 2.8 Fragmented documentation | 10, 31, 33–35: assembly, migrations, and capability contracts. |
| 2.9 UML/code generation | 33–35 cover observable schema/consumer consequences. The paper's claim that the source UML cannot compile was not independently reproduced. |
| 2.10 Redundant properties | 03, 06, 08: topology and competing voltage sources. |
| 2.11 Collection ownership | 02, 13, 15, 21, 24: ends, tables, and curves. |
| 2.12 Repeated properties | 02, 15, 31: multiplicity and merge semantics; repeated RDF predicates are not inherently invalid. |
| 2.13 Electrical graph traversal | 01, 05, 09, 26–27: missing endpoints, outages, boundaries, DC traversal. |
| 2.14 Units | 16, 18–19, 21, 24–25, 28, 30: named physical quantities and normalization. |
| 2.15 Boundary nodes | 09–10, 26: explicit conditions and equivalent semantics. |
| 2.16 Boundary sets | 10, 29, 31–32: dependencies and identity. |
| 2.17 HVDC partitioning | 27–30: DC graph, voltage base, system grouping, converter controls. Mandatory separate-IGM claims are not assumed. |
| 2.18 Validation | 07–08, 11–12, 23–25, 35–36: numerical fidelity and study completeness. |
| 2.19 Profiles/files | 10, 29, 31: deterministic dependency assembly and update semantics. |
| 2.20 Dedicated extension | No separate electrical-model issue; recognized XML/ZIP packaging is discussed in 31. |
| 2.21 Topology processing | 03–05, 08, 11–12: authoritative connectivity versus derived state. |
| 2.22 Licensing/governance | Outside this electrical-model review; no legal or licensing defect asserted. |

The paper's generic container example has been corrected to match the actual code: equipment containers lead to VoltageLevel/BaseVoltage associations; they are not assumed to be BaseVoltage instances. Terminal state, phase, ordering, and control-location semantics are retained in the proposals. Curve unit metadata and existing CGMES device attributes are acknowledged rather than described as missing.
