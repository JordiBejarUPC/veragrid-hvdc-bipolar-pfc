# PSS/E files: purpose, parsing and conversion

This directory handles the PSS/E network and its auxiliary files. A file being
parsed successfully does **not** mean that every record has an equivalent in
VeraGrid or that the resulting study reproduces PSS/E execution.

The boundary is explicit: PSS/E documents, version information and conversion
diagnostics belong to `PsseCircuit` and the `IO/raw` layer. `MultiCircuit` and
native devices receive native equipment, parameters, contingencies, diagrams
and dynamic templates. They do not carry PSS/E import-report attributes.

## What each file does

| File    | Purpose                                                                                                                                                                    | Relationship to the network                                                                                                         |
|---------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|
| `.raw`  | Text power-flow network: buses, generators, loads, shunts, branches, transformers, controls and other network equipment.                                                   | Establishes the working case and equipment identities used by auxiliary files.                                                      |
| `.rawx` | JSON representation of PSS/E network data.                                                                                                                                 | Alternative network input/output; it is not a container for the auxiliary documents below.                                          |
| `.sub`  | Named subsystem selections: buses selected by number, area, zone, owner, voltage and other criteria, with unions, intersections, exclusions and participation information. | Supplies reusable selections referenced by monitoring and contingency definitions. It is not a second set of native areas or zones. |
| `.mon`  | Monitored elements, interfaces, voltages and their limits/ratings.                                                                                                         | Defines what the study checks and reports, rather than which equipment fails. Selections can reference `.sub` names.                |
| `.con`  | Explicit contingency events and directives for generating contingencies automatically.                                                                                     | Defines what changes during each scenario. Can reference subsystems rather than listing every affected device.                      |
| `.dyr`  | Dynamic model assignments and model parameters: machines, governors, exciters, stabilizers and other library or user models.                                               | Attaches dynamic behavior to equipment identified in the network. Parameter order and signal conventions are model-specific.        |
| `.seq`  | Sequence and fault-study data, including machine, line, transformer, shunt and converter fault representations.                                                            | Supplements positive-sequence power-flow data for short-circuit calculations. Includes unit/base and connection information.        |
| `.rop`  | Optimal-power-flow data: dispatch groups, limits, costs, adjustable controls, reserves, interfaces and additional constraints.                                             | Describes an optimization problem on top of the working case; it is not simply a list of generator costs.                           |
| `.gcp`  | Generator reactive capability curves relating active power to reactive limits.                                                                                             | Supplements or replaces applicable fixed generator reactive limits according to source operating mode.                              |
| `.loc`  | Bus and branch locations, coordinate conventions, drawing scale and substation/node offsets.                                                                               | Supplies GIS positions or schematic geometry. Cartesian drawing coordinates and node offsets are not geographic coordinates.        |

## SUB, MON and CON form one study definition

For a contingency study, these three files must be interpreted together against
the same network:

1. Resolve `.sub` definitions into equipment/bus selections.
2. Resolve `.con` events and automatic contingency directives using those selections.
3. Resolve `.mon` definitions to determine what is checked, with which limits,
   when the scenarios are evaluated.

For example, a subsystem can select an area, a CON directive can request single
branch outages inside it, and MON can select its tie lines for loading checks.
The monitored set does not have to equal the outaged set.

PSS/E's DFAX activity builds a distribution-factor data file from the SUB, MON
and CON inputs; contingency analysis then uses that study data. See POM 33.10,
chapter 8, especially sections 8.1.2–8.1.5. DFAX construction is not currently
implemented here.

The current converter resolves SUB first, then MON and CON using shared subsystem
lookups. It creates supported native contingencies and branch monitoring flags.
**This is partial study conversion:** a native outage list and loading flags do
not represent every PSS/E interface, voltage criterion or rating override.

## Parsing status

Each auxiliary format has its own `parse_*` and `read_*` entry points:

| Format | Parser module | Parsed representation and boundaries |
| --- | --- | --- |
| SUB | [sub_parser.py](sub_parser.py) | Typed subsystem operations, selections and participation data. Resolution against the network happens later. |
| MON | [mon_parser.py](mon_parser.py) | Typed monitoring definitions, selectors, limits, groups and interfaces. Parsing a criterion does not imply native monitoring support. |
| CON | [con_parser.py](con_parser.py) | Typed events, explicit contingencies, automatic-generation directives, categories and exclusions. Unsupported syntax remains available with diagnostics. |
| DYR | [dyr_parser.py](dyr_parser.py) | Source records, model identities and parameters. Explicit schemas name constants for reviewed standard models; other records remain inspectable without inventing a native binding. |
| SEQ | [seq_parser.py](seq_parser.py) | Ordered, section-tagged fault records, options and converter tables/references. Optional numeric omissions remain distinguishable from zero. |
| ROP | [rop_parser.py](rop_parser.py) | Ordered records across sixteen OPF sections, including referenced tables and continued/member records. Record validity is separate from the OPF `STATUS` field. |
| GCP | [gcp_parser.py](gcp_parser.py) | Capability curves, source points, change mode and legacy implicit-origin information. Parsing does not interpolate or apply limits. |
| LOC | [loc_parser.py](loc_parser.py) | Locations with coordinate-system metadata, scales and branch-layout conventions. Supports decimal and documented DMS forms; does not invent a projection or infer ambiguous endpoint roles. |

The parsers retain source text/locations and diagnostics. Invalid or unsupported
input must not silently become valid native equipment. Network-dependent defaults,
reference matching, impedance-base changes and native object creation belong to
conversion, not lexical parsing.

RAW and RAWX use [raw_parser_writer.py](raw_parser_writer.py) and
[rawx_parser_writer.py](rawx_parser_writer.py). Their network conversion is handled
by [raw_to_veragrid.py](raw_to_veragrid.py) and
[veragrid_to_raw.py](veragrid_to_raw.py).

### Version support and evidence gaps

Auxiliary documents have explicit classes under `versioned/v33`, `v34`, `v35`
and `v36`, with shared grammar/record code under `versioned/base`. Select the
source version explicitly; do not infer it from the number of fields. Owning a
document in `PsseCircuit` checks its version against the network's `REV`.

Important distinctions:

- **SEQ 35 has a minor-version boundary.** 35.0/35.1 use legacy converter fault
  curves; 35.2 uses named tables and references. `REV=35` cannot distinguish them.
  Select `Sequence35Layout.V35_0` for the legacy layout; the default is `V35_2`.
- **ROP changes field order.** Adjustable-shunt `CTYP,STATUS` in 33/34 becomes
  `STATUS,CTYP` in 35/36. Nested member terminators and counted cost points also
  require format-aware parsing.
- **GCP 34 is provisional.** It currently inherits the legacy 33 profile and is
  marked `FeatureSupport.UNVERIFIED`; the supplied manuals did not establish a
  separate 34 specification. Versions 35/36 use a revision/change header and
  explicit points, unlike legacy 33.
- **LOC branch layouts in 34/35 are provisional.** Optional endpoint conventions
  follow the documented legacy layout and are marked unverified. Version 36
  explicitly requires branch endpoints. Parsing points cannot resolve their roles
  when the source layout itself leaves them ambiguous.
- **DYR library coverage is model-specific.** Recognizing a model name or parsing
  its numeric payload does not establish equation equivalence. A native binding
  requires reviewed constant order, units, ports, structural variants and initialization.

The detailed manual paths, version differences and evidence are maintained in
[versioned/auxiliary_formats.rst](versioned/auxiliary_formats.rst). Primary manuals
are under [trunk/File_formats_docs/PSSE docs](../../../../trunk/File_formats_docs/PSSE%20docs).

## Current conversion to native objects

[psse_to_veragrid](raw_to_veragrid.py) builds the native network first, then calls
[PsseAuxiliaryConverter](auxiliary_to_veragrid.py) for owned auxiliary documents.
Equipment matching uses RAW identities, including leading-zero machine IDs,
branch circuit IDs and substation/node identifiers. Ambiguous matches must not
select an arbitrary native device.

| Format | Native conversion implemented | Remaining limits |
| --- | --- | --- |
| SUB | Resolves bus selections for MON/CON; records named membership and participation weights on the source report. Preserves native RAW area/zone membership. | Node selectors, power-dependent exclusions and unresolved participation references need further mappings. Named selections are not fabricated as native areas. |
| MON | Resolves explicit branches and supported endpoint/subsystem selections to native `monitor_loading` flags, including supported exclusions. | No complete interface/voltage-monitor translation. Ownership/kV filters, three-winding selections and source-specific rating semantics are not a complete native study definition. |
| CON | Creates native `ContingencyGroup` and `Contingency` objects for supported branch/machine OPEN/CLOSE operations, representable bus operations and ordinary SINGLE branch outages with exclusions/categories. Leaves base-case equipment state unchanged. | Unsupported events reject the entire explicit group. Bus outages involving loads/shunts, other automatic directives and more complex event semantics need additional mappings. Reliability metadata may remain source-only. |
| DYR | Installs connected native generator RMS assemblies using the reviewed bindings listed below. | No automatic model-name-to-template matching. Unsupported/invalid neighboring models block host activation rather than create an incomplete controlled plant. |
| SEQ | Converts machine sequence impedances and neutral impedances to native bases; applies line zero-sequence fields, fixed-shunt data and supported simple two-winding zero-sequence connections. | Included machine GSUs, complex transformer neutral/core equivalents, three-winding equivalents and additional fault representations remain unsupported/partial. Simple connection codes supported are 1/2/4 and 11/12/14 without separate neutral networks; reverse-grounded 3/13 lacks a native connection representation. |
| ROP | Applies supported hard normal bus voltage bounds, independent generator dispatch limits and polynomial fuel costs with the fuel multiplier. | No full OPF constraint translation: shared dispatch coupling, soft/emergency limits, reserves, interfaces and non-polynomial costs remain reported. Table-only UPDATE records require explicit generator-dispatch rows to reapply the affected native limits/costs. |
| GCP | Populates native reactive capability curves, inserts documented implicit origins and orders motor points for native interpolation. Respects non-conventional operating-mode restrictions on activating curves. | UPDATE points with omitted ordinates are not guessed. A stored curve does not override operating modes whose limits follow another source rule. |
| LOC | Applies bus GIS coordinates and unambiguous geographic line paths; creates native Cartesian schematics and station-local node-offset diagrams. | Drawing inches map to 96 scene units. Physical SCALE remains source information. Ambiguous legacy branch endpoints and missing node identities cannot be turned into invented geographic paths. |

REPLACE/UPDATE behavior is handled only for reviewed mappings; it is not a claim
that every PSS/E working-case default has a native equivalent. In particular,
SEQ/GCP replacements reset their supported native fields, while supported
updates retain omitted values. See the ROP and GCP limits above before relying on
incremental auxiliary files.

### Reviewed DYR bindings

[dyr_to_veragrid.py](dyr_to_veragrid.py) uses existing VeraGrid RMS template
builders and equations. Bindings explicitly map source constants and controller
signals, including machine/system MVA bases. Catalogue templates themselves are
not modified by import.

| Model | Native role | Relevant restrictions/behavior |
| --- | --- | --- |
| GENCLS | Classical synchronous machine | Converts inertia, damping and RAW machine impedance; zero-inertia variants are not substituted. |
| GENROU | Round-rotor synchronous machine | Uses the native six-state model, with reviewed saturation and reactance conversions. |
| GENSAL | Salient-pole synchronous machine | Uses the native five-state machine with an explicit network bridge; it is not replaced by GENROU. |
| TGOV1 | Turbine governor | Converts droop, power limits and damping to the connected machine/system bases. |
| HYGOV | Hydraulic governor | Connects machine-base internal signals to the native host with explicit scaling and equilibrium initialization. |
| SEXS | Simplified exciter | Maps the source lead-lag ratio to the native parameters and connects the voltage reference. |
| EXST1 | Static exciter | Supports reviewed zero-lag cases by using algebraic equations instead of arbitrary small time constants. |
| ESST3A | Static exciter | Only the reviewed `TA=0` structure is activated; the adapter supplies the required regulator limits and current scaling. |
| EXAC1 | AC exciter | Explicitly binds live field-current terms and initialization to the host machine. |

There are additional parsed constant schemas without activated native bindings,
including IEEET1, ESDC2A and IEEEX1. These must not be advertised as converted.
User-model records are data, not permission to execute external model code.

### PSS/E library mapping inventory

This is the mapping backlog, not a list of implemented VeraGrid bindings. It
covers **407 distinct model identifiers in the supplied PSS/E 35.2 main Model
Library**, plus **38 additional legacy identifiers in the supplied 33.10 library**:
**445 identifiers across those two main-library snapshots**. The nine reviewed
bindings are included in those totals. A native template may already exist for a
pending model; it still needs its PSS/E schema, parameter/base mapping, connections
and validation before moving to the reviewed column.

Sources:

- [PSS/E 35.2 ModelLibrary.pdf](../../../../trunk/File_formats_docs/PSSE%20docs/DOCS%2035/ModelLibrary.pdf), model families/data sheets, excluding the final Model Functions chapter.
- [PSS/E 33.10 MODELS.pdf](../../../../trunk/File_formats_docs/PSSE%20docs/DOCS%2033/MODELS.pdf), including names absent from the 35.2 inventory.
- [PSS/E 35.2 Vendor_Specific_Models.pdf](../../../../trunk/File_formats_docs/PSSE%20docs/DOCS%2035/Vendor_Specific_Models.pdf), listed separately below.

These are versioned documentation inventories, not evidence that every identifier
is available in every installed PSS/E release or license. No 34/36 Model Library
manuals are supplied here, so completeness for those releases remains unverified.
The 35.2 main library also documents supplied user-model interfaces such as
`USRMDL`; inclusion here does not mean the name always appears directly in the
simple `BUS, MODEL, ID, CON...` DYR grammar. Header/ICON layouts must be mapped too.

#### Main library: PSS/E 35.2

“Pending” means no reviewed active import binding, including records that can be
retained by the parser. “Schema only” marks the three additional named constant
schemas already implemented. Comma-separated variants are listed individually;
their different bus/owner/zone/area/all scopes must not be collapsed into one
unconditional per-device assignment.

| Model family | Reviewed bindings | Pending bindings |
| --- | --- | --- |
| Generator Models | `GENCLS`, `GENROU`, `GENSAL` | `CBEST`, `CDSMS1`, `CGEN1`, `CIMTR1`, `CIMTR2`, `CIMTR3`, `CIMTR4`, `CSMEST`, `CSTATT`, `CSVGN1`, `CSVGN3`, `CSVGN4`, `CSVGN5`, `CSVGN6`, `FRECHG`, `GENDCO`, `GENROE`, `GENSAE`, `GENTPJ1`, `GENTRA`, `PLBVF1` |
| Compensator Models | — | `CCOMP4A`, `COMP`, `COMPCC`, `IEEEVC`, `REMCMP` |
| Stabilizer Models | — | `BEPSST`, `IEE2ST`, `IEEEST`, `IVOST`, `OSTB2T`, `OSTB5T`, `PSS1A`, `PSS2A`, `PSS2B`, `PSS2C`, `PSS3B`, `PSS4B`, `PSS6C`, `PSS7C`, `PTIST1`, `PTIST3`, `ST2CUT`, `STAB1`, `STAB2A`, `STAB3`, `STAB4`, `STABNI`, `STBSVC`, `SYNAXBU1` |
| Minimum Excitation Limiter Models | — | `MNLEX1`, `MNLEX2`, `MNLEX3`, `UEL1`, `UEL2`, `UEL2C` |
| Maximum Excitation Limiter Models | — | `BASOELU2`, `MAXEX1`, `MAXEX2`, `OEL2C`, `OEL5CU1` |
| Excitation System Models | `ESST3A`, `EXAC1`, `EXST1`, `SEXS` | `AC1C`, `AC2C`, `AC3C`, `AC4C`, `AC5C`, `AC6A`, `AC6C`, `AC6C2`, `AC7B`, `AC7C`, `AC8B`, `AC8BBU2`, `AC8C`, `AC9C`, `AC11C`, `BBSEX1`, `BUDCZT`, `CELIN`, `DC1C`, `DC2C`, `DC3A`, `DC4B`, `DC4C`, `EMAC1T`, `ESAC1A`, `ESAC2A`, `ESAC3A`, `ESAC4A`, `ESAC5A`, `ESAC6A`, `ESAC8B`, `ESDC1A`, `ESDC2A` (schema only), `ESST1A`, `ESST2A`, `ESST4B`, `ESURRY`, `EX2000`, `EXAC1A`, `EXAC2`, `EXAC3`, `EXAC4`, `EXBAS`, `EXDC2`, `EXELI`, `EXNEBB`, `EXNI`, `EXPIC1`, `EXST2`, `EXST2A`, `EXST3`, `IEEET1` (schema only), `IEEET2`, `IEEET3`, `IEEET4`, `IEEET5`, `IEEEX1` (schema only), `IEEEX2`, `IEEEX3`, `IEEEX4`, `IEET1A`, `IEET1B`, `IEET5A`, `IEEX2A`, `IVOEX`, `OEX12T`, `OEX3T`, `REXSY1`, `REXSYS`, `SCRX`, `ST1C`, `ST4C`, `ST5B`, `ST5C`, `ST6B`, `ST6C`, `ST7B`, `ST7C`, `ST8C`, `ST9C`, `ST10C`, `URHIDT`, `URST5T` |
| Turbine-Governor Models | `HYGOV`, `TGOV1` | `BBGOV1`, `CRCMGV`, `DEGOV`, `DEGOV1`, `DEGOV1D`, `GAST`, `GAST2A`, `GAST2ADU`, `GASTD`, `GASTWD`, `GASTWDD`, `GGOV1`, `GGOV1D`, `GOVSTEAMEUU`, `HYGOV2`, `HYGOV2D`, `HYGOVD`, `HYGOVM`, `HYGOVR1`, `HYGOVT`, `HYG3`, `H6E1`, `IEEEG1`, `IEEEG1D`, `IEEEG2`, `IEEEG3`, `IEEEG3D`, `IEESGO`, `IEESGOD`, `IVOGO`, `PIDGOV`, `PIDGOVD`, `PWTBD1`, `SGT8HM1`, `SGT8HS1`, `SGT2E1`, `SITGT1`, `SHAF25`, `TGOV1D`, `TGOV2`, `TGOV3`, `TGOV3D`, `TGOV4`, `TGOV5`, `TURCZT`, `TWDM1T`, `TWDM2T`, `URCSCT`, `URGS3T`, `WEHGOV`, `WESGOV`, `WESGOVD`, `WPIDHY`, `WPIDHYDU`, `WSHYDD`, `WSHYGP`, `WSIEG1` |
| Turbine Load Controller Models | — | `LCFB1` |
| Load Characteristic Models | — | `ACMTBLU1`, `ACMTOWU1`, `ACMTZNU1`, `ACMTARU1`, `ACMTALU1`, `CIM5BL`, `CIM5OW`, `CIM5ZN`, `CIM5AR`, `CIM5AL`, `CIM6BL`, `CIM6OW`, `CIM6ZN`, `CIM6AR`, `CIM6AL`, `CIMWBL`, `CIMWOW`, `CIMWZN`, `CIMWAR`, `CIMWAL`, `CLODBL`, `CLODOW`, `CLODZN`, `CLODAR`, `CLODAL`, `CMLDBLU2`, `CMLDOWU2`, `CMLDZNU2`, `CMLDARU2`, `CMLDALU2`, `CMLDBLDGU2`, `CMLDOWDGU2`, `CMLDZNDGU2`, `CMLDARDGU2`, `CMLDALDGU2`, `EXTLBL`, `EXTLOW`, `EXTLZN`, `EXTLAR`, `EXTLAL`, `IEELBL`, `IEELOW`, `IEELZN`, `IEELAR`, `IEELAL`, `LDFRBL`, `LDFROW`, `LDFRZN`, `LDFRAR`, `LDFRAL` |
| Load Relay Models | — | `DLSHBL`, `DLSHOW`, `DLSHZN`, `DLSHAR`, `DLSHAL`, `LDS3BL`, `LDS3OW`, `LDS3ZN`, `LDS3AR`, `LDS3AL`, `LDSHBL`, `LDSHOW`, `LDSHZN`, `LDSHAR`, `LDSHAL`, `LDSTBL`, `LDSTOW`, `LDSTZN`, `LDSTAR`, `LDSTAL`, `LVS3BL`, `LVS3OW`, `LVS3ZN`, `LVS3AR`, `LVS3AL`, `LVSHBL`, `LVSHOW`, `LVSHZN`, `LVSHAR`, `LVSHAL`, `UVUFBLU1`, `UVUFOWU1`, `UVUFZNU1`, `UVUFARU1`, `UVUFALU1` |
| Line Relay Model | — | `CIROS1`, `DISTR1`, `DPDTR1`, `RXR1`, `SCGAP2`, `SLLP1`, `SLNOS1`, `SLYPN1`, `TIOCR1` |
| Auxiliary-Signal Models | — | `CHAAUT`, `CPAAUT`, `DCCAUT`, `DCVRFT`, `FCTAXBU1`, `HVDCAT`, `PAUX1T`, `PAUX2T`, `RBKELT`, `RUNBKT`, `SQBAUT` |
| Two-Terminal dc Line Models | — | `CDC1T`, `CDC4T`, `CDC6T`, `CDC6TA`, `CDC7T`, `CDCABT`, `CEEL2T`, `CEELRIT`, `CEELT`, `CHIGATT`, `CHVDC2U1`, `CMDWAST`, `CMDWS2T`, `CMFORDT` |
| Multi-Terminal dc Line Models | — | `MTDC1T`, `MTDC2T`, `MTDC3T` |
| VSC dc Line Models | — | `HVDCPL1`, `VSCDCT` |
| FACTS Device Models | — | `CSTCNT`, `SVSMO3T2` |
| Generic Renewable Generator Models | — | `DERA1`, `PVGU1`, `REGCA1`, `REGCAU2`, `REGCBU1`, `WT1G1`, `WT2G1`, `WT3G1`, `WT3G2`, `WT4G1`, `WT4G2` |
| Generic Renewable Electrical Control Models | — | `PVEU1`, `REECA1`, `REECB1`, `REECC1`, `REECDU1`, `WT2E1`, `WT3E1`, `WT4E1`, `WT4E2` |
| Generic Renewable Drive Train Models | — | `PANELU1`, `WT12T1`, `WT3T1`, `WTDTA1` |
| Generic Renewable Pitch Control Models | — | `IRRADU1`, `WT3P1`, `WTPTA1` |
| Generic Renewable Aerodynamic Models | — | `WT12A1`, `WT12A1U_B`, `WTARA1` |
| Generic Renewable Torque Control Models | — | `WTTQA1` |
| Generic Renewable Plant Control Models | — | `REAX4BU1`, `REAX3BU1`, `REPCA1`, `REPCTA1` |
| Switched Shunt Models | — | `ABBSVC1`, `ABBSVC2`, `CHSVCT`, `CHSVCT2`, `CSSCST`, `SVSMO1T2`, `SVSMO1T3`, `SVSMO2T2`, `SVSMO2T3`, `SWSHNT`, `SWSHNT2` |
| Branch Device Models | — | `CRANIT` |
| Machine and Wind Machine Protection Models | — | `LOEXR1T`, `MCREPWU1`, `NRCGP3U`, `VPERHZU1` |
| Two-winding Transformer Device Models | — | `OLPS1T`, `OLTC1T`, `VFT1` |
| Three-winding Transformer Device Models | — | `OLPS3T`, `OLTC3T` |
| Two-terminal dc Other Models | — | `DCTC1T` |
| Bus Other Models | — | `PLNTBU1`, `GetBusPhsVLTU`, `GetBusSeqVLTU` |
| Switched Shunt Other Models | — | `SWSAXBU1` |
| Miscellaneous Other Models | — | `FRQDCAT`, `FRQTPAT`, `SAT2T`, `SWCAPT`, `VTGDCAT`, `VTGTPAT` |
| Machine Other Models | — | `TSTGOV1`, `GetGenSeqCURU` |
| Branch Other Models | — | `GetBrnSeqCURU` |

The 35.2 composite-load chapter's overview names `CMLDOWDGU2`, while its contents
and some sheet headings repeat `CMLDOWU2` in that DER family. The inventory uses
`CMLDOWDGU2` from the overview and retains `CMLDOWU2` in the ordinary composite-load
family. Confirm the actual accepted spelling from a native export before binding
the DER owner-scoped model; do not silently treat this documentation discrepancy
as an alias.

#### Additional legacy names: PSS/E 33.10

These 38 names do not occur in the 35.2 main-library inventory above. They are
separate pending source identifiers. Similar modern names are not proof of an
alias or identical ICON/CON layout; any rename/equivalence must be established
from the applicable data sheets and source exports.

| Model family in 33.10 | Additional pending identifiers |
| --- | --- |
| Generator | `GENTPJU1`, `PLBVFU1` |
| Compensator | `CCOMP4U1` |
| Excitation System | `USAC6AU` |
| Turbine-Governor | `DEGOVIDU`, `GASTDU`, `GASTWDDU`, `GGOV1DU`, `HYGOV2DU`, `HYGOVDU`, `HYGOVRU`, `IEEEG1SDU`, `IEEEG3DU`, `IEESGODU`, `PIDGOVDU`, `PWTBDU1`, `TGOV1DU`, `TGOV3DU`, `WESGOVDU` |
| Load Characteristic | `CMLDALU1`, `CMLDARU1`, `CMLDBLU1`, `CMLDOWU1`, `CMLDZNU1` |
| VSC dc Line | `HVDCPLU1` |
| FACTS Device | `SVSMO3U2` |
| Generic Wind Generator | `REGCAU1` |
| Generic Wind Electrical | `REECAU1`, `REECBU1`, `REECCU1` |
| Generic Wind Mechanical | `WTDTAU1` |
| Generic Wind Pitch Control | `WTPTAU1` |
| Generic Wind Aerodynamic | `WTARAU1` |
| Generic Wind Auxiliary Control | `REPCAU1`, `REPCTAU1` |
| Switched Shunt | `SVSMO1U2`, `SVSMO2U2` |
| Machine Other Models | `WTTQAU1` |

#### Supplied vendor libraries: PSS/E 35.2

The separate vendor manual documents another **10 model identifiers**, all pending
native import bindings. Keep these distinct from the main-library count and from
arbitrary third-party DLL models. Availability and redistribution of a vendor
library cannot be inferred from a generic PSS/E model name.

| Vendor family | Pending bindings |
| --- | --- |
| General Electric | `GEWTGCU1`, `GEWTECU1`, `GEWTPTU1`, `GEWTARU1`, `GEWT2MU1`, `GEWTGDU1` |
| Vestas | `FCVWTU1`, `VIECPCU1`, `VIECPCU2` |
| AMSC | `CDVAR7U1` |

#### Model functions are a different backlog

Both main-library manuals also describe these **18 functions**: `BSDSCN`, `FLOW`,
`FLOW1`, `FLOW2`, `FLOW3`, `GENTMC`, `GENTMZ`, `GENTRP`, `LINESW`, `LINRCL`,
`LINTRP`, `PTOTOW`, `PTOTZN`, `PTOTAR`, `PTOTAL`, `RELAY2`, `RELAY3`, `VOLMAG`.
They are not additional DYR model bindings. Their channel, measurement, switching
or model-support semantics need separate review where a mapped model uses them.

### How the supplied ANDES checkout imports DYR

The reference inspected is `/home/santi/Descargas/andes-master`. Its relevant
files are [andes/io/psse.py](</home/santi/Descargas/andes-master/andes/io/psse.py>)
and [andes/io/psse-dyr.yaml](</home/santi/Descargas/andes-master/andes/io/psse-dyr.yaml>).
This local checkout has no Git metadata, so the observations refer to the supplied
snapshot rather than a pinned upstream commit.

ANDES separates record reading from explicit model mapping:

1. `_read_dyr_dict` joins slash-terminated records, extracts the quoted model name,
   groups records by model, and constructs numeric parameter data frames.
2. `psse-dyr.yaml` declares each source model's ordered `inputs`, its native
   `destination`, reference lookups in `find`, inherited network/model parameters
   in `get`, and assignments/transforms in `outputs`.
3. `sort_psse_models` orders mappings by their `find` dependencies so a controller
   can resolve a machine that already exists. `read_add` applies the mappings,
   adds native instances, links external parameters and warns about models outside
   the supported mapping set.

For example, GENCLS finds the static generator by `BUS` and `ID`, obtains its
rating/voltage/impedance and active status, and maps `M = 2*H`. Controller mappings
find the synchronous machine through the `SynGen` group. The useful pattern is an
explicit input layout plus dependency and parameter mappings, rather than assuming
that matching PSS/E and native names imply matching data or equations.

The YAML contains **39 PSS/E source-model entries**, plus ANDES-specific `Toggle`
and `Fault` entries. Those two event entries are not part of the PSS/E native
library inventory. The following table accounts for all 39 source mappings:

| Mapping in the supplied ANDES YAML | Source models |
| --- | --- |
| Same-name machine destinations | `GENCLS`, `GENROU` |
| Machine substitution | `GENSAL` → `GENROU` |
| Same-name voltage compensator | `IEEEVC` |
| Same-name excitation destinations | `IEEET3`, `ESST1A`, `ESAC1A`, `AC8B`, `EXAC1`, `EXAC2`, `EXAC4`, `EXDC2`, `IEEEX1`, `SEXS`, `EXST1`, `ESDC1A`, `ESDC2A`, `ESST3A`, `ESST4B`, `IEEET1` |
| Exciter substitutions | `ESAC6A`, `SCRX`, `EXPIC1` → `SEXS` |
| Same-name governor destinations | `GAST`, `TGOV1`, `HYGOV`, `IEESGO`, `IEEEG1` |
| Governor substitution | `GGOV1` → `TGOV1` |
| Same-name stabilizer destinations | `IEEEST`, `ST2CUT` |
| Same-name renewable/control destinations | `REGCA1`, `REECA1`, `REECB1`, `REPCA1`, `WTDTA1`, `WTARA1`, `WTPTA1`, `WTTQA1` |

**A YAML entry is not proof of exact model support.** The snapshot explicitly
marks GENSAL/ESAC6A and other substitutions with TODO comments. GENSAL fills
GENROU quadrature parameters from direct-axis constants; ESAC6A, SCRX and EXPIC1
only attach a SEXS destination to the machine; GGOV1 passes the machine reference
and droop to TGOV1. These mappings discard source-model structure/parameters.
VeraGrid must not copy these substitutions as exact conversions: its GENSAL binding
already uses the actual five-state model, and unsupported models must remain
reported until a reviewed equivalent exists. Same-name destinations also require
equation/initialization checks rather than automatic acceptance.

The ANDES loader evaluates YAML transform expressions with `eval`. Its mapping
structure is a useful reference, but VeraGrid should retain typed, explicit Python
bindings and should not execute expressions supplied by input files. No ANDES
code, dependency or substitution behavior is introduced by this documentation.

## Ownership, API and diagnostics

`PsseCircuit` owns the complete parsed documents in `sub_files`, `mon_files`,
`con_files`, `dyr_files`, `seq_files`, `rop_files`, `gcp_files` and `loc_files`.

- `read_raw(path, auxiliary_files=paths)` loads explicitly selected auxiliary
  files. There is no automatic discovery of neighboring files.
- `PsseCircuit.read_auxiliary_file(path)` parses and owns one auxiliary document.
- `PsseCircuit.add_auxiliary(document)` owns an already parsed document after
  checking its revision. Duplicate instances and revision mismatches are rejected.
- `psse_to_veragrid(psse_circuit, ...)` converts the network and supported auxiliary
  data. Keep the source circuit if the caller needs the conversion report.
- `PsseCircuit.auxiliary_logger` contains auxiliary load/parser diagnostics.
- `PsseCircuit.conversion_report` receives conversion outcomes and resolved
  subsystem membership. It also retains the original typed documents.

An outcome includes source, line, file format, target native idtags, an explanation
and one of `CONVERTED`, `PARTIAL`, `INVALID`, `UNRESOLVED` or `UNSUPPORTED`.
Non-converted outcomes also produce caller logger warnings. The report does not
live on `MultiCircuit` or its devices.

Documents retain insertion order within each format. Conversion applies formats
in dependency order, not arbitrary cross-format input order. Explicit bus-number
versus bus-name interpretation and SEQ minor-version choices remain caller inputs.

### Saving and round trips

RAW/RAWX exporters write network data and warn about auxiliary documents their
output omits. Auxiliary writers have not been implemented. A successful RAW
export therefore does not constitute an auxiliary-data round trip.

Converted native objects use their ordinary native persistence paths. Original
auxiliary documents and `PsseCircuit.conversion_report` are currently in-memory
source information, not a native project persistence extension. Retain the source
files when their unsupported semantics or provenance matter.

## Other PSS/E files to recognize

These are different file families, not alternative spellings of the supported
auxiliary text formats:

| File/family | Purpose | Status in this implementation |
| --- | --- | --- |
| `.sav` | Binary saved working case. | No new binary decoder; export a supported network representation from PSS/E. |
| `.snp` | Dynamic snapshot/restart state. | Not a DYR parameter file; snapshot import is outside this implementation. |
| `.out` / `.outx` | Dynamic simulation channel results. | Output/result handling is outside these network and auxiliary converters. |
| DFAX distribution-factor data | Derived study data built from the network and SUB/MON/CON definitions. | No DFAX builder or binary study-file conversion here. |
| `.sld` | PSS/E single-line diagram data. | No SLD conversion here; LOC is the supported location input. |
| `.idv`, Python scripts | Commands or automation that can change a case or run studies. | Not passive auxiliary documents; no script execution is introduced. |
| Reports and analysis-result files | Results of studies rather than definitions of network equipment. | Do not treat them as RAW or auxiliary input merely because they are text. |

## Validation and maintenance

The tests live in `src/tests/FileFormats/PSSe/`, especially
`test_psse_auxiliary_parsers.py`, `test_psse_versioned_auxiliary.py`,
`test_psse_numeric_auxiliary.py`, `test_psse_circuit_auxiliary.py` and
`test_psse_auxiliary_conversion.py`. They cover grammar boundaries, omissions,
source ownership, native values, atomic contingency handling, base conversions,
versioned common DYR bindings and dynamic equilibrium at a non-flat operating point.

The PSS/E suite passed **295 tests** after moving provenance exclusively to
`PsseCircuit`. Existing reused RMS-template tests also passed during conversion
development. These checks are not native PSS/E runtime equivalence evidence;
provisional version profiles still require verified source exports.

When extending support, update the relevant version profile or model schema,
the explicit conversion mapping, its boundary/equilibrium tests and this coverage
description together. Never infer equation compatibility from a matching library
model name, and never hide unsupported source semantics inside native devices.
