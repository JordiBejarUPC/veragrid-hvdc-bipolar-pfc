# CGMES dynamic-model information sources in `trunk`

This index gathers the information sources available in VeraGrid's `trunk`
that inform CGMES Dynamics equations, RDF field mapping, source-format
interpretation, and conversion validation. It does not treat a similar model
name as evidence of equation equivalence. The user's local CGMES library is
included as an external source register because it contains machine-readable
Dynamics schemas missing from checked-in schema inputs. `SOURCES.md` holds
provenance metadata for the downloaded model-research archive.

## User-local CGMES document library

The external library at `/home/santi/Documentos/File formats/CGMES` was
inventoried on 2026-10-28. It contains 3,701 files across source archives and
their extracted contents. These files remain in the user's document library;
this repository index records their roles and principal documents without
copying the external collection into `trunk`.

### Core standards and implementation documents

| Local source | Contents and use |
|---|---|
| `2.4.15/57_1815e_DTS.pdf`, `2.4.15/57_1816e_DTS.pdf` | IEC CGMES 2.4.15 standard documents. |
| `2.4.15/info_iec61970-600-1{ed1.0}en.pdf`, `2.4.15/info_iec61970-600-2{ed1.0}en.pdf` | IEC 61970-600-1 and -600-2 editions used for CGMES exchange/profile requirements. |
| `2.4.15/140807_ENTSOE_CGMES_v2.4.15.pdf` | ENTSO-E CGMES v2.4.15 specification. |
| `2.4.15/160315_ImplementationGuide_CGMES_2_4_15.pdf` | CGMES 2.4.15 implementation guidance. |
| `2.4.15/CGMES_2_5_TechnicalSpecification_61970-600_Part 1_Ed2.pdf` | Later IEC 61970-600-1 technical specification edition. |
| `3.0.0/UNE-EN_IEC_61970-600-12021.pdf`, `3.0.0/UNE-EN_IEC_61970-600-22021.pdf` | CGMES 3.0 / IEC 61970-600 parts 1 and 2. |
| `Common Information Model _CIM_ Primer Eighth Edition.pdf` | CIM conceptual model and RDF background. |
| `2.4.15/CGMES_v2.4_FileHeaderGuidelines_v1.0.0.pdf` | CGMES file header conventions. |
| `2.4.15/ENTSOE_CGMES_v2.4_28May2014_PSTmodelling.pdf` | PST modeling supplement. |
| `2.4.15/HTML_EA/EARoot/EA2/EA8/EA4/EA16/EA1463.htm` | CGMES 2.4.15 Enterprise Architect `LoadMotor` description: `pfrac` allocates constant-P load to the motor, `lfac` is initial P divided by motor MVA base, and the text defines static-load remainder and reactive-capacitor behavior. It specifies composition semantics, not the motor's induction-machine equations. |
| `2.4.15/HTML_EA/EARoot/EA2/EA8/EA4/EA2/EA912.htm` | CGMES 2.4.15 `AsynchronousMachineEquivalentCircuit` notes provide formulas converting the two-cage equivalent circuit into the existing time-constant/reactance parameter form. |
| `2.4.15/HTML_EA/EARoot/EA2/EA8/EA4/EA1/EA880.htm` | CGMES 2.4.15 `SynchronousMachineEquivalentCircuit` notes provide d/q reactance and open-circuit time-constant conversions; they explicitly limit the conversions to zero Canay reactance. |

### Machine-readable profiles, schemas, and generated classes

| Local source | Contents and use |
|---|---|
| `2.4.15/ENTSOE_CGMES_v2.4.15_16Feb2016_RDFS.zip` and extracted `2.4.15/ENTSOE_CGMES_v2.4.15_16Feb2016_RDFS/` | Augmented 2.4.15 RDF profile schemas, including the Dynamics profile and 2016 equipment/topology/state profiles. The Dynamics RDF defines class/property contracts; it is not a source of differential equations. |
| `2.4.15/ENTSOE_CGMES_v2.4.15_7Aug2014_HTML.zip`, extracted `2.4.15/HTML/`, and `2.4.15/ENTSOE_CGMES_v2.4.15_7Aug2014_HTML_EA.zip`, extracted `2.4.15/HTML_EA/` | Human-readable profile documentation, diagrams, and Enterprise Architect model pages for the 2014 schema edition. The EA archive includes GovGAST3 and its separate exhaust-temperature diagram, the GovGAST4 block diagram at `HTML_EA/EARoot/EA2/EA8/EA4/EA3/EA924.png`, and the GovSteamCC two-machine diagram at `HTML_EA/EARoot/EA2/EA8/EA4/EA3/EA954.png` with its model notes in `EA1031.htm` and `EA953.htm`. |
| `python/2_4_15/` | Generated Python CIM/CGMES 2.4.15 classes, one module per class. Useful for cross-checking generated field definitions and serialization conventions. |
| `python/3_0/` | Generated Python CIM/CGMES 3.0 classes. |
| `CGMES3_APL_1_1_1/application-profiles-library_v1-1-1/application-profiles-library-main/CGMES/CurrentRelease/RDFS/` | CGMES 3.0 current-release RDF vocabularies and profile schemas. |
| `CGMES3_APL_1_1_1/application-profiles-library_v1-1-1/application-profiles-library-main/CGMES/CurrentRelease/SHACL/` | CGMES profile constraints and validation shapes, including Dynamics. SHACL constrains instance data; it does not define dynamic block equations. |
| `CGMES3_APL_1_1_1/application-profiles-library_v1-1-1/application-profiles-library-main/CGMES/CurrentRelease/RDFS/Beta_501_Ed2_CD/` | Draft IEC 61970-600-2 second-edition schema artifacts; treat as draft material, not the released schema. |

### Conformity, network-code, and process references

| Local source | Contents and use |
|---|---|
| `2.4.15/171016_CGMES_ConformityAssessmentScheme_DocumentList_v2.0.0.pdf` and `2.4.15/171016_CGMES_ConformityAssessment_ProceduresTemplates.zip` | Conformity assessment documents, procedures, report forms, and templates. |
| `2.4.15/SV_IOP_Report_2025.pdf` | State Variables interoperability report; implementation and interoperability evidence. |
| `application-profiles-library_v1-1-1.zip` and extracted `CGMES3_APL_1_1_1/` | ENTSO-E application-profile library release 1.1.1, including current-release RDFS and SHACL resources, notices, and release notes. |
| `NCP_v2-4-1_FullPackage.zip` and extracted `NCP_2_4_1/` | Network Code canonical extensions package v2.4.1, process specification, release notes, and RDFS comparison spreadsheets. |
| `CIM17-2_CGMES31v01_PROF-20v02_NC24v19_MS10v03_DES10v01_64bit.zip` | Combined CIM17-2 / CGMES 3.1 / profile and extension package. Inspect its release metadata before treating fields as compatible with CGMES 3.0. |
| `CGM_BUILDING_PROCESS_IMPLEMENTATION_GUIDE_AC_PART_1.3.pdf`, `CGM BUILDING PROCESS IMPLEMENTATION GUIDE DC PART 1.0 (clean).pdf` | AC and DC Common Grid Model building/exchange process guidance. |
| `QualityOfCGMESdatasetsAndCalculations_v3.3.pdf` | Dataset and power-system calculation quality checks. |
| `20191203_HVDC links in system operations.pdf` | HVDC operational context and use cases. |

### Inventory counts and interpretation

The 3,701 files include extracted documentation pages, images, generated
class modules, schema vocabularies, archives, and supporting assets; they are
not 3,701 independent normative standards. The count was obtained with
`find ... -type f | wc -l` on 2026-10-28 and includes extracted copies.
The source directory also has standalone conformity-assessment material:
`2.4.15/171016_CGMES_ConformityAssessmentScheme_DocumentList_v2.0.0.pdf`,
`2.4.15/171016_CGMES_ConformityAssessment_ProceduresTemplates.zip`, and the
top-level extracted `171016_CGMES_ConformityAssessment_ProceduresTemplates/`
forms. These are assessment references, not dynamic equation sources.
For dynamic-model work, use released Dynamics RDF/SHACL to establish canonical
class attributes and constraints, then use the equation/block-diagram sources
listed below to establish model behavior. Keep draft second-edition and 3.1
package content versioned separately from 2.4.15 and 3.0.0.

## CGMES standards and canonical schema inputs

| Source | Use |
|---|---|
| [`File_formats_docs/CGMES/2.4.15/57_1815e_DTS.pdf`](../../File_formats_docs/CGMES/2.4.15/57_1815e_DTS.pdf) | CGMES 2.4.15 profile and model definition reference. |
| [`File_formats_docs/CGMES/2.4.15/57_1816e_DTS.pdf`](../../File_formats_docs/CGMES/2.4.15/57_1816e_DTS.pdf) | Companion CGMES 2.4.15 profile/model material. |
| [`File_formats_docs/CGMES/2.4.15/ENTSOE_CGMES_v2.4.15_7Aug2014_PDF.pdf`](../../File_formats_docs/CGMES/2.4.15/ENTSOE_CGMES_v2.4.15_7Aug2014_PDF.pdf) | ENTSO-E CGMES v2.4.15 specification. |
| [`File_formats_docs/CGMES/2.4.15/140807_ENTSOE_CGMES_v2.4.15.pdf`](../../File_formats_docs/CGMES/2.4.15/140807_ENTSOE_CGMES_v2.4.15.pdf) | Earlier packaged ENTSO-E v2.4.15 specification copy. |
| [`File_formats_docs/CGMES/2.4.15/ENTSOE_CGMES_v2.4_28May2014_PSTmodelling.pdf`](../../File_formats_docs/CGMES/2.4.15/ENTSOE_CGMES_v2.4_28May2014_PSTmodelling.pdf) | PST modeling supplement. |
| [`File_formats_docs/CGMES/2.4.15/CGMES_v2.4_FileHeaderGuidelines_v1.0.0.pdf`](../../File_formats_docs/CGMES/2.4.15/CGMES_v2.4_FileHeaderGuidelines_v1.0.0.pdf) | Profile file-header and package conventions. |
| [`File_formats_docs/CGMES/3.0.0/UNE-EN_IEC_61970-600-12021.pdf`](../../File_formats_docs/CGMES/3.0.0/UNE-EN_IEC_61970-600-12021.pdf) | CGMES 3.0.0 exchange and profile requirements, part 1. |
| [`File_formats_docs/CGMES/3.0.0/UNE-EN_IEC_61970-600-22021.pdf`](../../File_formats_docs/CGMES/3.0.0/UNE-EN_IEC_61970-600-22021.pdf) | CGMES 3.0.0 exchange and profile requirements, part 2. |
| [`File_formats_docs/CGMES/Common Information Model _CIM_ Primer Eighth Edition.pdf`](../../File_formats_docs/CGMES/Common%20Information%20Model%20_CIM_%20Primer%20Eighth%20Edition.pdf) | CIM/RDF model and serialization background. |

Additional CGMES implementation and quality references in the same directory:

| Source | Use |
|---|---|
| [`CGM_BUILDING_PROCESS_IMPLEMENTATION_GUIDE_AC_PART_1.3.pdf`](../../File_formats_docs/CGMES/CGM_BUILDING_PROCESS_IMPLEMENTATION_GUIDE_AC_PART_1.3.pdf) | AC CGM building-process implementation guidance and exchange workflow. |
| [`CGM BUILDING PROCESS IMPLEMENTATION GUIDE DC PART 1.0 (clean).pdf`](../../File_formats_docs/CGMES/CGM%20BUILDING%20PROCESS%20IMPLEMENTATION%20GUIDE%20DC%20PART%201.0%20(clean).pdf) | DC CGM building-process implementation guidance and exchange workflow. |
| [`QualityOfCGMESdatasetsAndCalculations_v3.3.pdf`](../../File_formats_docs/CGMES/QualityOfCGMESdatasetsAndCalculations_v3.3.pdf) | CGMES dataset and calculation quality checks. |
| [`20191203_HVDC links in system operations.pdf`](../../File_formats_docs/CGMES/20191203_HVDC%20links%20in%20system%20operations.pdf) | Operational context for HVDC models and exchanged grid cases. |

### RDF/RDFS and association registries

These are the machine-readable schema sources used by the local CGMES class
generator. Preserve their exact class/property definitions when changing the
generated schema.

- CGMES 2.4.15: [`CGMES_v2.4.15_RDFSSerialisation.ttl`](../../code_generation/cgmes_py_generator/RDFS/cgmes_v2_4_15/CGMES_v2.4.15_RDFSSerialisation.ttl),
  [`cgmes_2_4_15_assoc_info.json`](../../code_generation/cgmes_py_generator/RDFS/cgmes_v2_4_15/cgmes_2_4_15_assoc_info.json),
  and the profile RDF files `EquipmentProfileCoreOperationShortCircuitRDFSAugmented-v2_4_15-4Sep2020.rdf`,
  `GeographicalLocationProfileRDFSAugmented-v2_4_15-4Sep2020.rdf`,
  `StateVariableProfileRDFSAugmented-v2_4_15-4Sep2020.rdf`,
  `SteadyStateHypothesisProfileRDFSAugmented-v2_4_15-4Sep2020.rdf`, and
  `TopologyProfileRDFSAugmented-v2_4_15-4Sep2020.rdf` in that same directory.
- CGMES 3.0.0: [`CGMES_v3.0.0_RDFSSerialisation.ttl`](../../code_generation/cgmes_py_generator/RDFS/cgmes_v3_0_0/CGMES_v3.0.0_RDFSSerialisation.ttl),
  [`cgmes_3_0_0_assoc_info.json`](../../code_generation/cgmes_py_generator/RDFS/cgmes_v3_0_0/cgmes_3_0_0_assoc_info.json),
  and the profile RDF files `IEC61970-600-2_CGMES_3_0_0_RDFS2020_EQ.rdf`,
  `IEC61970-600-2_CGMES_3_0_0_RDFS2020_GL.rdf`,
  `IEC61970-600-2_CGMES_3_0_0_RDFS2020_OP.rdf`,
  `IEC61970-600-2_CGMES_3_0_0_RDFS2020_SC.rdf`,
  `IEC61970-600-2_CGMES_3_0_0_RDFS2020_SSH.rdf`,
  `IEC61970-600-2_CGMES_3_0_0_RDFS2020_SV.rdf`, and
  `IEC61970-600-2_CGMES_3_0_0_RDFS2020_TP.rdf` in that same directory.
- Generator and schema tooling: [`cgmes_rdfs_graph.py`](../../code_generation/cgmes_py_generator/cgmes_rdfs_graph.py),
  [`cgmes_class.py`](../../code_generation/cgmes_py_generator/cgmes_class.py),
  and [`write_py.py`](../../code_generation/cgmes_py_generator/write_py.py).

## Dynamic-model equation and block-diagram references

- [`SOURCES.md`](SOURCES.md) is the exhaustive index of downloaded model-research
  sources under [`sources/`](sources/). It includes source URLs, technical
  purpose, byte counts, SHA-256 digests, retrieval timestamps, and failed
  retrieval notes. Relevant entries include:
  - `ieee_2013_turbine_governor_report.pdf` for governor models and equations;
  - `neplan_2015_turbine_governor_models.pdf` for hydro, steam, gas and PID
    governor diagrams and parameter definitions, including GovCT2/GGOV2's
    frequency-dependent fuel ceiling (printed p. 25) and GovGAST3's Gov33TGT
    block diagram and exhaust-temperature relation (printed pp. 29–30);
  - `nerc_2019_turbine_governor_application_guide.pdf` for model selection,
    operating points, and base conversion;
  - `File_formats_docs/PSSE docs/DOCS 35/PAGV2.pdf`, §17.7.8, for PTIST3's
    NAV averaging, ATHRES bypass/reset, NCL/NCR time-at-limit ramp, and
    digital/analog output limits; use it as implementation evidence alongside
    the IEC 61970-302 Figure 151, not as the CGMES class definition;
  - `powerworld_dynamic_model_block_diagrams.pdf` and the model-specific
    PowerWorld reference pages/diagrams for independent block-diagram checks;
  - `neplan_2015_exciter_block_diagrams.pdf` and
    `neplan_2015_stabilizer_models.pdf` for exciter and stabilizer families;
  - WECC, NREL, EPRI, PSERC, and Sandia documents for renewable and converter
    model equations, usage limits, and validation scenarios;
  - composite-load papers and simulator references for load models.
- [`HYDRAULIC_GOVERNORS.md`](HYDRAULIC_GOVERNORS.md),
  [`DEADBAND_GOVERNORS.md`](DEADBAND_GOVERNORS.md),
  [`GOVERNORS.md`](GOVERNORS.md), [`EXCITERS.md`](EXCITERS.md),
  [`STABILIZERS.md`](STABILIZERS.md), and [`RENEWABLES.md`](RENEWABLES.md)
  record equation interpretations and unresolved source ambiguities derived
  from that archive.
- The locally available IEC/ENTSO-E CGMES standards and profiles above define
  the CGMES class contracts. Detailed standard-model block diagrams are also
  cataloged by `SOURCES.md`; use the class RDF definition plus the applicable
  model diagram rather than treating profile schemas as equation definitions.

## Source-format manuals and native model implementations

PSS/E manuals describe source records and simulator model behavior. They are
comparison evidence, not a license to change canonical CGMES RDF fields.

- [PSS/E 33 MODELS manual](../../File_formats_docs/PSSE%20docs/DOCS%2033/MODELS.pdf),
  [PAGV1](../../File_formats_docs/PSSE%20docs/DOCS%2033/PAGV1.pdf),
  [PAGV2](../../File_formats_docs/PSSE%20docs/DOCS%2033/PAGV2.pdf), and
  [WECC manual](../../File_formats_docs/PSSE%20docs/DOCS%2033/WECC.pdf).
- [PSS/E 35 Model Library](../../File_formats_docs/PSSE%20docs/DOCS%2035/ModelLibrary.pdf),
  [PAGV1](../../File_formats_docs/PSSE%20docs/DOCS%2035/PAGV1.pdf),
  [PAGV2](../../File_formats_docs/PSSE%20docs/DOCS%2035/PAGV2.pdf), and
  [WECC manual](../../File_formats_docs/PSSE%20docs/DOCS%2035/WECC.pdf).
- PSS/E raw-record descriptions for versions 30–36 are in
  [`File_formats_docs/PSSE docs/`](../../File_formats_docs/PSSE%20docs/),
  including `psse30_raw_objects.rst` through `psse36_raw_objects.rst` and the
  corresponding versioned DataFormats manuals. The 33/35 DYR model-library
  manuals above are the primary local dynamic-model references.
- PowerFactory dynamic-model references include
  [`DplReference_2025_en.pdf`](../../File_formats_docs/PF_TechRef2024/DplReference_2025_en.pdf),
  [`DslMacroReference_2024_en.pdf`](../../File_formats_docs/PF_TechRef2024/DslMacroReference_2024_en.pdf),
  and [`TechRef_SynDynModels.pdf`](../../File_formats_docs/PF_TechRef2024/TechRef/TechRef_SynDynModels.pdf).
- Native VeraGrid RMS templates are useful for equation comparison only. Keep
  `src/VeraGridEngine/Templates/Rms` unchanged while implementing CGMES-owned
  blocks; record proven equivalences and zero-time differences in the CGMES
  implementation plan.

### Complete source file index

The tables above summarize the sources by purpose. The complete repository
file inventory is checked in at [`CGMES_TRUNK_FILES.txt`](CGMES_TRUNK_FILES.txt).
It contains paths under `trunk/` for documentation, schemas, code, and data
sources whose names or parent directories indicate CGMES, CIM, PSS/E, dynamic
models, or model research. It excludes the wide PowerFactory TechRef library
and unrelated third-party source trees; those have too many unrelated files
to serve as a useful source list. The grouped rows above describe their
relevant dynamic-model documents and collections.

## Local cases and conversion evidence

These are data and validation inputs, not normative equation sources.

- [`trunk/cgmes/packages/`](../../cgmes/packages/) contains the local CGMES
  package examples: Belgovia, Britheim, the three Combination packages,
  DC-Espheim-Svedala, DC-Nordheim-Galia, Espheim, Galia, Jotunheim, Nordheim,
  Portheim, and Svedala, including the Svedala/DC-Espheim-Svedala combination.
- [`trunk/cgmes/Instance/`](../../cgmes/Instance/) contains expanded instance
  profile data and boundary packages for checking RDF references and profile
  composition.
- The expanded examples and packages are grid/profile data for parser and
  conversion checks; they are not sources of dynamic-model equations. The
  standards/schema and equation references above serve those roles.
- [`trunk/dynamics/Two_Areas_PSS_E/`](../Two_Areas_PSS_E/) contains the
  four-generator benchmark RAW cases and DYR files for generator, exciter,
  governor, and stabilizer conversion comparisons.
- [`trunk/dynamics/model_research/MODEL_COVERAGE.csv`](MODEL_COVERAGE.csv),
  [`PROGRESS.md`](PROGRESS.md), and [`HANDOFF.md`](HANDOFF.md) track reviewed
  source identifiers, implementation evidence, and unresolved items for the
  separate PSS/E model-import work. They are workflow records, not CGMES schema.
- [`trunk/cgmes/pandapower_comparison/`](../../cgmes/pandapower_comparison/)
  and [`trunk/cgmes/test_outputs/`](../../cgmes/test_outputs/) contain parser,
  round-trip, and export comparison artifacts.

## How to use this index

1. Read the canonical RDF/RDFS source for class names, attributes, types, and
   associations.
2. Read the applicable model equation reference from `SOURCES.md` and check
   its assumptions, signs, units, and limiter placement against the target
   class definition.
3. Use PSS/E/PowerFactory manuals and local cases as independent comparison
   evidence, keeping source-format aliases separate from CGMES class identity.
4. Compare with native RMS code read-only; reuse a graph only after verifying
   equations, parameter bases, signal ports, and zero-time branches.

## Information sources available in `trunk`

This section lists repository sources in `trunk` and the CGMES implementation
under `src/`. Paths are relative to the repository root.

### CGMES standard and schema inputs

| Trunk source | What it establishes |
|---|---|
| `trunk/File_formats_docs/CGMES/2.4.15/57_1815e_DTS.pdf`, `57_1816e_DTS.pdf` | IEC CGMES 2.4.15 requirements and profile definitions. |
| `trunk/File_formats_docs/CGMES/2.4.15/140807_ENTSOE_CGMES_v2.4.15.pdf`, `ENTSOE_CGMES_v2.4.15_7Aug2014_PDF.pdf` | ENTSO-E CGMES 2.4.15 specification copies. |
| `trunk/File_formats_docs/CGMES/2.4.15/ENTSOE_CGMES_v2.4_28May2014_PSTmodelling.pdf` | PST modeling supplement. |
| `trunk/File_formats_docs/CGMES/2.4.15/CGMES_v2.4_FileHeaderGuidelines_v1.0.0.pdf` | CGMES package and file-header conventions. |
| `trunk/File_formats_docs/CGMES/3.0.0/UNE-EN_IEC_61970-600-12021.pdf`, `UNE-EN_IEC_61970-600-22021.pdf` | IEC 61970-600 exchange and profile requirements for CGMES 3.0. |
| `trunk/File_formats_docs/CGMES/Common Information Model _CIM_ Primer Eighth Edition.pdf` | CIM/RDF concepts and serialization background. |
| `trunk/code_generation/cgmes_py_generator/RDFS/cgmes_v2_4_15/` | CGMES 2.4.15 serialisation, association metadata, EQ/GL/SV/SSH/TP profile schemas; no Dynamics RDF. |
| `trunk/code_generation/cgmes_py_generator/RDFS/cgmes_v3_0_0/` | CGMES 3.0 serialisation, association metadata, EQ/GL/OP/SC/SSH/SV/TP profile schemas; no Dynamics RDF. |
| `trunk/code_generation/cgmes_py_generator/{cgmes_rdfs_graph.py,cgmes_class.py,write_py.py}` | Tools used to generate Python classes from RDFS. |

**Schema gap:** neither checked-in RDFS directory contains the Dynamics profile
RDF. The user's local library has the augmented 2.4.15 Dynamics RDF at
`CGMES3_APL_1_1_1/application-profiles-library_v1-1-1/application-profiles-library-main/CGMES/PastReleases/v2-4/Original/RDFS/DynamicsProfileRDFSAugmented-v2_4_15-4Sep2020.rdf`,
the current-release vocabulary at
`.../CGMES/CurrentRelease/RDFS/61970-600-2_Dynamics-AP-Voc-RDFS2020.rdf`, and
the current-release 61970-457 Dynamics SHACL at
`.../CGMES/CurrentRelease/SHACL/RDF/61970-457_Dynamics-AP-Con-Complex-SHACL.rdf`.
RDF/RDFS provides the class/property contract; SHACL provides instance
constraints. Neither defines dynamic differential equations. These sources
are outside `trunk`, so retain their version identity when consulting them.

### Dynamic-model equations and research

| Trunk source | What it establishes |
|---|---|
| `trunk/dynamics/model_research/SOURCES.md` and `sources/` | Exhaustive archive catalog for the downloaded technical references, including URL, purpose, size, digest, and retrieval time. Consult this index for each local source file rather than duplicating the long file catalog here. |
| `trunk/dynamics/model_research/sources/[DIN EN IEC 61970-302 Entwurf_2023-06] ... Part 302_ CIM.pdf`, Figure 72, printed p. 185; Figure 179 and notes, pp. 554–555 | GovHydroWEH block diagram; LoadMotor mechanical and induction-machine diagrams; required `ls/lp/lpp`, one-cage conditions (`lpp=0`, `lpp=lp`, or `tppo=0`), `Pm=Pm0*speed**d`, motor-base definition, and the `vt/tv/tbkr` undervoltage sequence. These define equation structure and composition semantics; they do not define every initialization/electrical network transformation. |
| `trunk/dynamics/model_research/sources/doe_hydropower_modeling_gaps_pnnl_33836_2022.pdf`, PNNL-33836, Appendix A Figure A-2 (printed p. 48) | The GE PSLF HYGOV4 diagram gives the BGV blade curve, first-order `Tblade` servo, and `BMAX` adjustment `AF=PGF*(1+BLD/BMAX)/(1+BGF/BMAX)`. This is implementation-specific equation evidence, not a normative CGMES rule; use IEC 61970-302 for canonical parameter meanings. |
| `trunk/dynamics/model_research/HYDRAULIC_GOVERNORS.md`, `GOVERNORS.md`, `DEADBAND_GOVERNORS.md`, `DELAYED_ENGINE_GOVERNORS.md`, `GGOV1.md`, `sources/powerworld_ggov1_model_reference.html` | Equation interpretations, operating-point concerns, unresolved governor questions, and an independently rendered GGOV1/GGOV1D block diagram; used as the GovCT1 GGOV1 equation evidence. |
| `trunk/dynamics/model_research/sources/[DIN EN IEC 61970-302 Entwurf_2023-06] ... Part 302_ CIM.pdf`, Figures 47/48, printed pp. 135/138; `sources/ieee_2013_turbine_governor_report.pdf`, §3.1.2.3, pp. 3-6 | Shared GovCT1/GovCT2 acceleration limiter signal path and filtered-speed derivative interpretation; IEEE PES-TR1 documents the acceleration controller as an integrator and the low-value selector tracking behavior. GovCT2 adds its independent frequency-dependent ceiling. |
| `trunk/dynamics/model_research/EXCITERS.md`, `STABILIZERS.md`, `RENEWABLES.md` | Equation interpretations and source comparisons for excitation, stabilizer, and renewable model families. |
| `trunk/dynamics/model_research/CASCADED_BRUSHLESS_EXCITATION.md`, `COMPOUND_COMMUTATOR_EXCITATION.md`, `COMPOUND_PID_EXCITATION.md`, `CURRENT_LIMITED_FIELD_EXCITATION.md`, `FILTERED_COMPOUND_PI_EXCITATION.md`, `PARALLEL_CHANNEL_EXCITATION.md`, `PID_BRUSHLESS_EXCITATION.md`, `RATIONAL_FILTER_CONTROLS.md` | More focused block-equation research notes. |
| `trunk/dynamics/model_research/README.md`, `HANDOFF.md`, `PRIORITIES.md`, `PROGRESS.md`, `MODEL_COVERAGE.csv`, `LEGACY_WRAPPERS.md`, `update_coverage.py` | Research status, coverage bookkeeping, implementation priorities, and update tooling; these track evidence but are not standards. |

The principal local equation and diagram assets include the IEEE turbine
governor report, NERC governor application guide, NEPLAN governor/exciter/PSS
diagrams, PowerWorld model diagrams and model-specific pages, WECC renewable
specifications, EPRI/NREL/Sandia renewable references, and composite-load
papers. Their exact filenames and provenance are in `SOURCES.md`.

### Source-format manuals and comparison implementations

| Trunk source | Evidence type |
|---|---|
| `trunk/File_formats_docs/PSSE docs/DOCS 33/MODELS.pdf`, `PAGV1.pdf`, `PAGV2.pdf`, `WECC.pdf` | PSS/E 33 dynamic record and model behavior references. |
| `trunk/File_formats_docs/PSSE docs/DOCS 35/ModelLibrary.pdf`, `PAGV1.pdf`, `PAGV2.pdf`, `WECC.pdf`, `Vendor_Specific_Models.pdf` | PSS/E 35 model-library and record references. |
| `trunk/File_formats_docs/PSSE docs/` versioned RAW/DataFormats manuals and `psse30_raw_objects.rst` through `psse36_raw_objects.rst` | Network-record syntax and version differences; these are not CGMES schemas. |
| `trunk/File_formats_docs/PF_TechRef2024/DplReference_2025_en.pdf`, `DslMacroReference_2024_en.pdf`, `TechRef/TechRef_SynDynModels.pdf` | PowerFactory DSL and synchronous dynamic-model comparison evidence. |
| `trunk/dynamics/Two_Areas_PSS_E/` | Four-machine benchmark RAW/DYR cases for simulator model-import comparison. |

Treat these as comparison sources: matching PSS/E or PowerFactory names do not
override the canonical CGMES RDF class, fields, or associations.

### CGMES implementation and case evidence in `trunk`

| Trunk source | What it is useful for |
|---|---|
| `trunk/entsoe/load_cgmes_files.py`, `trunk/entsoe/cgmes_to_raw_conversion_comparison.py`, `trunk/entsoe/tuc17.py` | Existing CGMES loading and conversion/comparison workflows. |
| `trunk/code_generation/cgmes_py_generator/` | Existing schema-to-class generation logic and versioned inputs. |
| `src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/`, `cgmes_v3_0_0/` | Generated versioned CGMES device classes; implementation artifacts to compare against their source RDFS. |
| `src/VeraGridEngine/IO/cim/cgmes/dynamics/schema.py`, `dynamics/assets.py` | CGMES Dynamics metadata and parsed-model asset representation. |
| `src/VeraGridEngine/IO/cim/cgmes/dynamics/conversion.py`, `dynamics/model_mapping.py` | Dynamic model conversion and association logic; implementation targets, not normative sources. |
| `src/VeraGridEngine/IO/cim/cgmes/cgmes_data_parser.py`, `cgmes_create_instances.py`, `cgmes_circuit.py`, `rdfs_serializations.py` | RDF ingestion, object creation, circuit assembly, and serialization behavior. |
| `src/VeraGridEngine/Templates/InternationalStandardsCatalog/CGMES/` | CGMES-owned dynamic block equations and reusable template definitions. |
| `trunk/cgmes/packages/`, `trunk/cgmes/Instance/` | Local CGMES exchange packages and expanded profiles for instance relationships and profile composition. |
| `trunk/cgmes/pandapower_comparison/` | Parser comparison inputs and scripts, including the packaged EQ/SSH/SV/TP sample. |
| `trunk/cgmes/test_outputs/` | Previously generated export/round-trip artifacts; useful as conversion evidence, not equation references. |
| `trunk/File_formats_docs/CGMES/CGM_BUILDING_PROCESS_IMPLEMENTATION_GUIDE_AC_PART_1.3.pdf`, `CGM BUILDING PROCESS IMPLEMENTATION GUIDE DC PART 1.0 (clean).pdf`, `QualityOfCGMESdatasetsAndCalculations_v3.3.pdf`, `20191203_HVDC links in system operations.pdf` | Process, data-quality, and HVDC context for interpreting test cases. |

The adapter work is tracked in
`src/VeraGridEngine/IO/cim/cgmes/modeling_issues/38_dynamic_model_implementation_plan.md`.
The Dynamics RDF/SHACL files under the user's local library are not checked
into the repository; exact Dynamics schema generation therefore depends on
that external versioned source or a future approved repository copy.

### Native RMS equation implementations for read-only comparison

The following source-code collections are additional equation and signal-flow
references in `trunk`. They are comparison candidates only: do not edit these
files as part of CGMES work, and do not infer equivalence from a shared model
name. The full file set is indexed directly by the listed directories.

| Trunk source collection | Information available |
|---|---|
| `src/VeraGridEngine/Templates/Rms/international_standards/governors/` | Governor blocks for DEGov/DEGov1, GAST, GGOV1, GOVHYDRO4, GOVSTEAM1/EU, HYGOV/HYGOV2, IEEEG1/G2/G3, IEESGO, IVOGO, LCFB1, PIDGOV, TGOV1/TGOV3 families. |
| `src/VeraGridEngine/Templates/Rms/international_standards/excitation_systems/` | Excitation-system blocks including AC/DC, ESAC/ESDC/ESST, EXAC/EXDC/EXST, IEEE, ST, and rotating-exciter families. |
| `src/VeraGridEngine/Templates/Rms/international_standards/power_system_stabilizers/` | PSS blocks including IEEE2ST/IEEEST, IVOST, PSS1A/PSS2A/B/C/PSS3B/C/PSS6C, Kundur, and STAB families. |
| `src/VeraGridEngine/Templates/Rms/international_standards/synchronous_machines/` | GENROE, GENROU, GENSAE, GENSAL, and GENTRA machine equations. |
| `src/VeraGridEngine/Templates/Rms/international_standards/renewable_controls/`, `solar_pv_generation/`, `wind_generation/`, and `battery_energy_storage/` | Renewable plant/electrical controls, PV/wind converter models, and battery current-source model blocks. |
| `src/VeraGridEngine/Templates/Rms/international_standards/common/` and `excitation_limiters/` | Reusable exciter sub-blocks and excitation limiter equations. |
| `src/VeraGridEngine/Templates/Rms/international_standards/induction_machines/`, `protection_relays/`, and `voltage_compensators/` | Induction-machine, protection-relay, and voltage-compensator equation blocks. |
| `src/VeraGridEngine/Templates/Rms/` top-level Python modules | Additional RMS machine, governor, exciter, PSS, load, network, HVDC, VSC, and control implementations not organized under the international-standards subdirectories. |

For a model-by-model comparison, inspect the corresponding module in the
family directory and trace its inputs, outputs, limits, state equations, and
zero-time branches. The directory inventory is intentionally the source of
truth for the exact module list, so this document does not duplicate every
RMS Python filename. CGMES-owned equations remain under
`src/VeraGridEngine/Templates/InternationalStandardsCatalog/CGMES/`.
