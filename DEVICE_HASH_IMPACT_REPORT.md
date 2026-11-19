# What this repo does: device hashing impact assessment

VeraGrid is a power-system modeling application comprising a Python engine, desktop GUI, file converters, numerical solvers, service interfaces and tooling. Its editable device objects represent buses, branches, injections, equipment, areas and many other model elements. They are used as keys in transient and sometimes retained dictionaries and sets. This report assesses the consequences of changing their `__hash__`, motivated by numerical compilation performance, and separately examines the CGMES object model. It is not a general security or code-quality audit.

Assessment date: 2026-11-18. Source references describe the current working tree, which contains existing uncommitted work. No production hash implementation was changed for this assessment. An experimental copy was used for the limited comparison described below.

**Decision:** Do not merge a global hash change based on compilation timing or on the passing tests below. The current implementation has real correctness defects; changing it also changes duplicate-ID behavior across many workflows. The measured benefit of a global change remains unknown. Establish the intended identity rules, cover lifecycle and conversion boundaries, and measure a candidate on real models before deciding.

## Identity mechanisms and scope

| Object family | Implementation | Equality and hashing | Impact of changing `EditableDevice` |
|---|---|---|---|
| VeraGrid editable devices | `src/VeraGridEngine/Devices/Parents/editable_device.py:776-791` | Equality compares `idtag`; hash uses `repr`, which includes action, ID and name; `<` compares hashes. | Direct, across inheriting classes and every container holding them. |
| CGMES objects, including 2.4.15, 3.0 and NCP classes based on `Base` | `src/VeraGridEngine/IO/cim/cgmes/base.py:75-113,256-281` | Equality compares RDF IDs; hash derives from the separately stored normalized UUID, with a string-hash fallback and a special trailing `X` rule. `<` compares hashes. | Not inherited from `EditableDevice`; indirect impact when objects are converted into VeraGrid devices. |
| Legacy CIM16 objects | `src/VeraGridEngine/IO/cim/cim16/cim_devices.py:248-261` | Independent RDF-ID equality and UUID-based hash. | Independent, except after conversion into VeraGrid devices. |
| Other structures | For example `Devices/Associations`, profile arrays, line locations, admittance matrices, symbolic and optimization objects. | Several define their own equality or identity behavior. | Not automatically affected merely because they define equality; trace their members and inheritance before claiming otherwise. |

`parse_idtag` accepts ordinary strings as well as UUID-shaped IDs and normalizes some forms (`editable_device.py:103`). A proposal assuming every identifier is valid hexadecimal is incompatible with that API. String hashes are salted between Python processes; they are not persistent IDs. `__lt__` is coupled to the chosen hash, so changes can alter the order of devices sorted without an explicit key. The repository search found many sorts of indices, strings or explicit keys; it did not establish that every device sort is affected.

## Must fix before a global change

### 1. Equal devices do not necessarily hash equally — confirmed

**What this is:** `EditableDevice.__eq__` compares only `idtag`, while `__hash__` hashes action, ID and name through `repr`.

**Problem:** Two buses with the same ID but different names compare equal and normally have different hashes. In the current environment an actual `Bus` reproduction gave `equal: True`, `equal hashes: False`, a dictionary size of two, and `None` when looking up the second bus in a dictionary keyed by the first. The same applies when action differs. This breaks the expectation used by Python dictionaries and sets. Equality is also cross-type for any object exposing the same `idtag`, so the identity namespace and type policy require an explicit decision.

**Fix:** Specify and test the identity contract, including same ID across different device types, copies, diff objects and models. Equal keys must have equal hashes. Treat `hash(idtag)` as one candidate for evaluation, not as a validated one-line application-wide fix.

**If we skip it:** Lookups and deduplication may disagree with equality; replacing the hash can silently merge entries that were previously retained separately. A different problem can appear after the apparent fix: two distinct bus objects with the same ID can overwrite each other's numeric index.

### 2. Mutating a key makes it unreachable — confirmed

**What this is:** Name, action and ID participate in the current hash, and are mutable. The ID setter is at `editable_device.py:800-807`; `generate_uuid` and `new_idtag` also mutate IDs. Diff creation sets actions (`Devices/multi_circuit.py:3037-3090`), and device-list merging can generate new IDs (`Devices/assets.py:43-58`). Whole-model ID regeneration is available at `Devices/assets.py:10110` and called by `multi_circuit.py:3116`.

**Problem:** An actual bus inserted into a dictionary, then renamed, had a different hash and could no longer be retrieved by the same object in the observed run. Action and ID mutation create the same category of hazard. `hash(idtag)` eliminates the name/action triggers but **does not** make ID mutation safe. Existing dictionaries cannot automatically repair themselves when a key changes.

**Fix:** Define when identity may change and what happens to retained indexes, including `NumericalCircuit.bus_dict` (`DataStructures/numerical_circuit.py:568`). Rebuild or invalidate the affected containers at the appropriate owner boundaries, or prohibit ID changes during their lifetime. Test rename, diff/action change, ID regeneration, copy, merge and retained simulation state.

**If we skip it:** Existing keys can disappear from lookup, deletion or membership; a simulation or GUI may use stale mappings. This is a demonstrated container-level failure, not a claim that every UI action currently reproduces it.

### 3. Duplicate IDs and cross-model copies can change numerical connectivity — source-supported risk

**What this is:** Compilation constructs `{bus: index}` (`Compilers/circuit_to_data.py:3110-3115`) and uses bus objects for endpoints and control references (for example lines 439, 1133, 1574-1575). The updater also uses bus-object lookups for control buses (`Compilers/update_data.py:810,855,973`). `Assets.get_bus_index_dict` follows the same pattern (`Devices/assets.py:1915`).

**Problem:** With a consistent ID hash, different equal bus instances in the same dictionary coalesce; a later index can replace an earlier one. This could be correct deduplication or incorrect model collapse depending on the origin of the objects. A lookup through an equal-but-distinct object may start succeeding where it previously failed. No actual production model exhibiting a newly wrong result has been demonstrated here.

**Fix:** Audit duplicates at import, merge and model construction; distinguish accidental duplicates from intentional copies across separate circuits. Add a case with two same-ID buses with different names and another with a branch or injection pointing at an equal but nonidentical bus; compare both paths and diagnose duplicate IDs explicitly. Test all numerical arrays and topology, not just convergence.

**If we skip it:** A fast successful compile may connect devices to an unintended row. Existing tests using unique, shared object instances will not detect this.

### 4. CGMES has a separate reference and identity lifecycle — source-supported risk

**What this is:** CGMES objects do not inherit `EditableDevice`. `CgmesCircuit` maintains string-keyed RDF indexes and reference-recovery indexes (`IO/cim/cgmes/cgmes_circuit.py:23-113,311-338`). At lines 958-993 it canonicalizes and merges same-RDFID profile objects, prefers a more specific compatible type, and logs unrelated duplicate types. Reference lists are collected in a set of CGMES objects at lines 643-673. CGMES `Base` stores both `rdfid` and `uuid` as mutable attributes, with UUID initialized from RDF ID (`base.py:75-113`).

**Problem:** A change to editable-device hashing will not fix or alter the CGMES `Base.__hash__`; changing both at once would mix independent risks. Reference lookup primarily uses RDF strings, so it is incorrect to claim that all CGMES resolution is driven by device hashing. CGMES set membership *does* depend on CGMES object hashes. In conversion, mappings are frequently keyed by UUID strings and `deduplicate_buses_preserve_order` explicitly uses `bus.idtag` (`cgmes_to_veragrid.py:650-665`), but DC-node conversion also uses a set of VeraGrid bus objects (`cgmes_to_veragrid.py:2230-2265`). Export deduplicates IDs explicitly (`veragrid_to_cgmes.py:832`).

**Fix:** Keep CGMES and legacy CIM identity decisions separate. Test actual EQ/SSH/TP/SV merges, boundary and non-boundary objects, reference recovery and ambiguous tokens, same RDF IDs with compatible/incompatible classes, normalized ID spellings, trailing `X` and invalid/nonhex IDs, missing references, DC connectivity, NCP and dynamics. Check graph associations and numerical connectivity as well as logger messages. Test both CGMES versions and export/reimport.

**If we skip it:** A change can appear safe on a basic power flow while losing, merging or misrouting references on a boundary, multi-profile or DC case. The independent CGMES hash itself remains outside the scope of the isolated editable-device experiment below.

## Should fix or establish before acceptance

### 5. App-wide impact is broader than the compiler — mapped call sites

**What this is:** Object-keyed dictionaries and sets occur in multiple subsystems. The following are concrete starting points, not an exhaustive list of every dynamic Python use:

| Area | Evidence and consequence to validate |
|---|---|
| Core model and time series | `Devices/assets.py:1915,7747`, `Devices/multi_circuit.py:2079,2228`; grouping and indexing of buses, branches, substations and injections. Snapshot compilation and update share control-bus indexing; test edits between time steps and stale caches. |
| Power flow, three-phase and studies | `Simulations/PowerFlow/power_flow_worker.py:1331-1362`, `PowerFlow3ph/power_flow_worker_3ph.py:507`, `LinearFactors/linear_analysis.py:1248`, `ShortCircuitStudies/short_circuit_driver.py:508`, `InputsAnalysis/inputs_analysis_driver.py:95`. Ideal-switch recovery and bus associations need index-by-ID comparisons, plus electrical results. Contingencies, state estimation, NTC and other drivers may be indirectly affected through compilation. |
| OPF and planning | `Simulations/OPF/Formulations/linear_opf_ts.py:2247,3495`: facility objects key dispatch groups. Verify time-series and snapshot constraints, facility membership, investments, generation expansion and contingencies, including copied facilities and IDs. |
| RMS and EMT | `Simulations/Rms/problems/rms_problem_dae.py:729`, `rms_problem_dae_full_vectorized_numba_comp.py:924`, `Simulations/EMT/injection_operating_point.py:98-162`, `EMT/problems/emt_problem_dae.py:7917`. Bus objects index network and operating-point variables. Test initialization and time-domain results, including dynamic controls and events. |
| Topology | `Topology/detect_substations.py:65,136`, `Topology/GridReduction/ptdf_grid_reduction.py:94`, `di_shi_grid_reduction.py:261`. Check island membership, switches, reduction and mappings back to original buses. |
| RAW/PSS/E | `IO/raw/veragrid_to_raw.py:245-246,1349-1351,1501-1517`: bus-keyed numbering, including node-breaker information. Verify imported and exported identifiers, terminals, numbering and results, including duplicate IDs. |
| MATPOWER | `IO/matpower/veragrid_to_matpower.py:169-179,323,665-669`: object-keyed bus numbers, injections and controls. Verify lossless connectivity and power-flow roundtrips. |
| PowerFactory DGS | `IO/dgs/dgs_rms_preparation.py:154-159,371-417` uses bus-keyed union-find and references; `veragrid_to_dgs.py:1354` maps buses to terminals. Test both graphical and RMS import/export, reference speeds and disconnected islands. |
| UCTE | `IO/ucte/veragrid_to_ucte.py:287-328,1207-1212`: bus-keyed codes and aggregate data. Test country assignment, unique node codes and export/import results. |
| Other importers/exporters | Object-typed mappings also appear in `IO/others/pandapower_parser.py`, `pypsa_parser.py`, `anarede.py`, `IO/epc/epc_parser.py`, `IO/iidm`, `IO/sienna` and `IO/veragrid/pack_unpack.py`. Not every mapping is necessarily object-keyed; inspect each concrete mapping and run format-specific regression cases. |
| Native GSLV integration | `Compilers/Gslv/conversion.py` and `Compilers/Gslv/Devices/`: device maps translate buses, areas, substations, facilities and equipment. Check installed backend and numerical equivalence; backend was not tested here. |
| Desktop GUI and operators | `Gui/Diagrams/SchematicWidget/schematic_widget.py:3960,4838`, `Gui/OperatorsView/operator_schematic.py:733`, `Gui/Main/SubClasses/Model/data_base.py:610`: object maps and selections. Contrast `Gui/Diagrams/graphics_manager.py:85-116`, which keys graphics by device type and ID strings. Test rename, clone, merge, delete, undo, selection, diagrams, maps and open/save. |
| Server, web and MCP | `VeraGridServer/endpoints/circuits.py:81,152` and `file_management.py:333` load engine circuits. Risks may propagate through engine operations, even where endpoint and database keys are strings. MCP and web entry points can similarly delegate to the engine; no claim is made that all have direct device-object hash use. Exercise API serialization, session lifecycle, remote jobs and persistence. |
| Examples, benchmarks and external integrations | `examples`, `benchmarks`, `trunk`, packaged `src/dist` copies, external users and plugins can call the public engine API or use devices as keys. Source search cannot establish usage in third-party code. Check maintained integrations and releases; do not edit generated/distribution copies as a substitute for the source. |

**Problem:** Unit tests in just `Compilers` cannot establish that every caller's identity assumptions remain valid.

**Fix:** Build an explicit matrix of representative end-to-end cases for each row, record input versions and expected device/terminal/ID counts, and compare baseline and candidate semantically. Include retained containers and mixed-model inputs.

**If we skip it:** A change can pass a numerical compilation test and still affect export numbering, dynamic initialization, GUI operations or a remote workflow.

### 6. Equality, ordering and lifetime require an explicit design

**What this is:** Device equality accepts any object with the same `idtag`; `__lt__` orders by hash (`editable_device.py:784-791`). `parse_idtag` accepts non-UUID identifiers. Copies may retain IDs (`editable_device.py:1351`), and difference creation also deliberately retains IDs before assigning actions.

**Problem:** Identity by ID, by `(type, ID)`, by `(model, ID)` and by Python object identity have different consequences. `hash(idtag)` meets the equal-hash condition for current equality, but causes cross-type same-ID objects to collide and compare equal; object-identity hash is inconsistent with the existing ID equality. Different grids can intentionally contain same-ID copies. Ordering based on salted hashes can vary between runs and change with an implementation change; downstream effects depend on actual call sites.

**Fix:** Document the identity namespace, copying and ID reuse rules before choosing a hash. Audit comparisons, set/dictionary iteration, sorted object collections and any external contract for deterministic order. Use explicit order keys where order matters, with regression tests. Consider collision cases and process restarts.

**If we skip it:** A seemingly harmless speedup can change selection, merging or reproducibility in scenarios not represented by ordinary unique-ID models.

### 7. Performance benefit is not established

**What this is:** Previous GB Network profiling in this investigation counted approximately 16,850 editable-device hash calls per fresh compile over 12 sampled time steps. The profiler reported approximately 0.339 seconds cumulative for 202,200 calls, including nested work, while profiling was active. These numbers are not an uninstrumented speedup measurement and must not be subtracted from wall time as a predicted saving.

**Problem:** Fewer instructions per hash do not imply a material end-to-end improvement, and profile instrumentation affects timing. No baseline-versus-candidate compilation benchmark was performed in this report. The earlier update-versus-full power-flow comparison measured a different change and cannot be attributed to hashing.

**Fix:** Benchmark the same current-tree code and a single-hash-change candidate in separate isolated processes on GB_Network and other representative grids. Warm imports, JIT caches and data, alternate order, repeat across processes, separate mapping construction, fresh compile and update, report distributions and CPU/memory, and verify all output arrays and simulation results. Measure the complete compilation phase, not import or Numba compilation time. Include normal IDs and realistic duplicate checks.

**If we skip it:** The project could accept wide compatibility risk for negligible compilation savings.

## Nice to have

### 8. Strengthen diagnostics before changing identity

**What this is:** The application already has ID-keyed indexes and some duplicate checks, while several object-keyed containers rely on implicit equality.

**Problem:** A duplicate or stale reference may present as a numerical or export symptom far from the source.

**Fix:** Add focused diagnostics at model import/merge and explicit tests for identity and container lifetime, if justified by the resulting design. Keep user-facing diagnostics about the affected device and IDs; avoid dumping internal implementation details.

**If we skip it:** Future identity problems will be harder to locate. This is not a recommendation to add global runtime checking to every hot lookup without measuring its cost.

## Tests and reproducible evidence

The tests below were run with the repository `.venv`, against the working tree. For the candidate comparison, `src/VeraGridEngine` was copied to `/tmp/veragrid-hash-audit/src` and only the copy's `EditableDevice.__hash__` was changed to `return hash(self.idtag)`. A fresh Python process inserted the copied source first in `sys.path` and printed the imported `editable_device.py` path to confirm the candidate was used. The test source and fixtures remained from this working tree. The candidate did not change CGMES `Base` or the repository source.

| Check | Baseline | Isolated candidate | Meaning |
|---|---|---|---|
| Equal-ID/different-name, rename and ID-change dictionary reproduction using `Bus` | Reproduced both contract violation and failed lookup after rename | Equal hashes and one dictionary entry; lookup survived rename but failed after ID change | Direct evidence for the observed runs; does not characterize every application workflow. |
| Four CGMES conversion test modules (AC lines, generators, transformers, external grids), CGMES 3 CAS load, compiler update, time-series PF and time-series OPF tests | 70 passed in 64.87 s | 70 passed in 60.58 s, 1 warning | Same selected tests pass; timings include test setup and are not a performance benchmark. |
| CGMES utilities for lines, transformers and voltage; SVC/series compensator conversion; CGMES export-profile tests | 68 passed in 3.58 s | 68 passed in 0.14 s, 1 warning | Passing functional tests, not matched timing runs. |
| CGMES 2.4.15 import/PF, CGMES 3 CAS power flows and Relicap | 6 passed, 1 warning | 6 passed, 2 warnings | Public cases exercise import and power flow; they do not establish all boundary or duplicate-ID behavior. |
| CGMES-to-CGMES, CGMES-to-RAW, RAW-to-CGMES and IEEE 14 CGMES roundtrips | 4 passed, 8 warnings | 4 passed, 9 warnings | Export files were written to separate temporary directories. The cases do not cover every profile, version or duplicate-ID scenario. |
| Grid dependency rebinding, topology, switches, three-phase shunt compilation, facility OPF, short-circuit indexing and contingency filters | 120 passed | 120 passed, 1 warning | Representative cross-subsystem checks; not exhaustive tests for these subsystems. |
| CGMES dynamics | 401 passed, 1 expected failure | 401 passed, 1 expected failure, 1 warning | Dynamic model tests; not a complete RMS/EMT simulation campaign. |
| RMS operating-point and shunt cases; EMT injection operating point | 15 passed | 15 passed, 1 warning | Selected dynamic initialization cases only. |
| DGS merge regressions; UCTE and MATPOWER roundtrips; RAW roundtrips | 10 passed, 5 warnings | 10 passed, 6 warnings | The RAW tests write to a fixed repository output path; both runs overlapped, so their RAW portion is not a clean isolated comparison. |
| CGMES test discovery | 505 test cases collected in `src/tests/FileFormats/CGMES` | Not applicable | Collection is not execution; the selected comparisons above are a subset. |
| Entire existing `src/tests/FileFormats/CGMES` suite | 504 passed, 1 expected failure, 9 warnings | 504 passed, 1 expected failure, 10 warnings | All 505 collected cases executed in each run, including the tests listed above. They remain limited by the fixtures and assertions they contain. |

Reproduction for the observed baseline, using the project interpreter:

```python
from VeraGridEngine.Devices.Substation.bus import Bus

first = Bus(name="First", idtag="a" * 32)
second = Bus(name="Second", idtag="a" * 32)
print(first == second, hash(first) == hash(second))
print(len({first: 1, second: 2}), {first: 1}.get(second))
lookup = {first: 1}
old_hash = hash(first)
first.name = "Renamed"
print(old_hash != hash(first), lookup.get(first))
```

Observed output was `True False`, `2 None`, `True None`. Hash values and bucket placement can vary across processes; the example demonstrates the run, and a test should assert the contract rather than rely on a particular collision or dictionary bucket.

**Test artifact incident:** The PSS/E RAW roundtrip tests use the fixed `src/tests/data/output/raw_export_result` directory. They were inadvertently run against that shared output location in the baseline and candidate processes, which may have overwritten pre-existing generated files there. The affected paths are `IEEE 14 bus.raw`, `IEEE 30 bus.raw`, `IEEE_14_v35_3_nudox_1_hvdc_desf_rates_fs_ss.raw`, and `IEEE 14 bus.rawx` in that directory. No prior copies were captured by this assessment, so their earlier contents cannot be restored from the test results. Other CGMES roundtrips used separate temporary output locations.

## Acceptance plan

1. Agree on ID scope, equality across device classes and models, intentional copies, and when IDs may change. Inventory all live maps held across editing, import, merge and simulation boundaries.
2. Add contract and lifecycle tests: equality symmetry/transitivity and equal hashes; same/different IDs and types; name/action mutation; ID regeneration after insertion; copying, diffing, merging and retained numerical maps. Include duplicate IDs and collision cases without relying on a particular hash seed.
3. Add CGMES cases for both schema versions and NCP, profile merge, canonical object identity, boundary references, aliases and ambiguous references, missing references, DC equipment and dynamics. Compare references, identifiers, logger diagnostics, topology and power flow; cover export/reimport and independent CIM16 semantics.
4. Run the subsystem matrix above with isolated outputs. For each format compare IDs, connectivity, model counts and numerical outputs; for GUI test actual interaction and save/reload; for services test session and persistence. Include RMS/EMT, topology, GSLV and external supported integrations where available.
5. Benchmark the candidate separately from correctness testing using realistic large models, warm runs, alternating process order and numerical equivalence. Report fresh compilation and update individually and the relevant end-to-end workload.
6. Review failures and compatibility with external API consumers before deciding whether a global change, a localized optimization or no change is justified.

## Verdict

The existing hash/equality mismatch and key mutation hazard are real, but `hash(idtag)` is not a complete identity or lifecycle solution. The isolated candidate passes the selected tests run against both implementations; this provides limited reassurance, not app-wide validation or proof of speedup. A global change should remain experimental until the identity policy and full regression matrix are resolved.

## Not checked

This report maps the major production surfaces by source searches and focused reading; it does **not** claim line-by-line inspection of every file, class, generated schema, plugin, fixture or external integration. The complete application test suite, all file-format roundtrips, the interactive GUI, server/web/MCP end-to-end workflows, native GSLV, full RMS/EMT suites, multiple Python versions/platforms, production-scale CGMES datasets and a matched hash-performance benchmark were not completed. The existing CGMES suite ran in full, but that does not cover every CGMES model or identity edge case.
