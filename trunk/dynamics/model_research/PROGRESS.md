# Research and implementation log

## 2026-10-29 — TGOV4 linear valve RMS component

Added a native TGOV4 valve bank for the Siemens-documented flow and inverse
demand laws. It solves each exponential curve from its independent source
80%-point (including the linear `0.8` case), and implements ordered demand
offsets, individual T3/TIV servos, UO/UC rate clipping, 0/1 position stops, and
normalized aggregate flow. Twelve focused tests pass, including multivalve
normalization, both curve calibrations, offset equilibrium, actuator stops, and
invalid settings. Steam/boiler equations, full operating-point initialization,
and the turbine host remain pending; this is not a full TGOV4 model or source
binding.

Added the TGOV4 steam-train component from the Siemens block diagram: calibrated
CV flow and boiler pressure drive the T4 HP lag; T5 tracks HP flow into bounded
reheat pressure; IV flow gates the T6 LP lag; and K1/K2/residual fractions form
mechanical power. Its three initial states are derived from solved input flow
areas and boiler pressure. Focused tests cover equilibrium, input response,
PRMAX, zero-time reductions, and invalid constants. Boiler/fuel states, speed
control, PLU/EVA relays, the connected machine host, and source binding remain
open; no coverage was promoted.

Added the native TGOV4 boiler path with the five source memories: PI integral,
TFuel, TFD1, TFD2 and drum pressure. It derives initial drum pressure from the
configured boiler pressure and steam flow, cascades the fuel lags, and integrates
fuel minus main-steam flow over Cb. The zero-PI configuration retains the
documented drum-pressure response. Focused valve, steam and boiler tests pass.
The Kb friction-drop product and pressure-reference initialization are
diagram-derived because the manual does not state their equations; they remain
provisional pending PSS/E comparison. No source binding or coverage promotion
was made.

Connected the TGOV4 CV/IV valve banks, steam train and boiler into one native
DAE component. Its CV/IV commands remain explicit inputs; the internal
steam/boiler feedback connections are substituted into the assembled equations.
A focused composite test checks all ten initial states and every algebraic
residual at the solved default point. Inconsistent component initial flow or
pressure values are rejected. The speed/droop controller, source-driven
operating-point solve, valve-close schedules, PLU/EVA and machine DYR connection
remain unimplemented; no binding was promoted.

Added the TGOV4 speed-control path to the composite: K times the T2/T1 speed
lead/lag is subtracted from the solved CV load reference, and the IV path uses
its own load reference plus Offset minus speed/R. The composite now exposes only
shaft-speed deviation and mechanical power. Focused tests verify nominal
equilibrium, overspeed closing direction, and all internal DAE residuals.
Source operating-point solution, valve-close logic, PLU/EVA, and DYR binding
remain open; coverage stays pending.

## 2026-10-29 — TGOV4/TGOV5 legacy and current source schemas

The supplied 33.10 Model Library has full TGOV4/TGOV5 sheets, matching the
35.2 field orders. Added 33.10 direct schemas for TGOV4 (3 ICONs/52 CONs) and
TGOV5 (linked `JBUS` plus character machine ID/49 CONs), and added TGOV5's 35.2
schema. Profiles 34/36 explicitly decline these layouts. Parser tests verify
TGOV5 leading-zero machine IDs and field order; all focused tests pass. Coverage
remains pending until their multistate valve/boiler dynamics and connected
machine hosts are implemented. See `STEAM_GOVERNORS.md`.

## 2026-10-29 — TGOV4 Release 35.2 record schema

Added the release-35 parser contract from Siemens PSS/E Model Library 35.2
section 7.45: three source ICONs and all 52 constants in table order. A focused
parser regression checks field names, values, truncation and release gates;
both cases pass. Coverage now exposes the v35 layout while TGOV4 remains pending
as a native import. Its 17 states and valve, boiler, fuel-delay, PLU and EVA
paths still need a connected implementation. No RMS solver/problem files changed.

## 2026-10-29 — restricted PSS/E 35.2 REECC1 binding

Connected the exact 35.2 REECC1 five-ICON/45-CON record to the existing
REGCA1 current-source and native battery SOC/current-limit stages. The adapter
supports local measurements, constant-Q, constant-PF and local-voltage control,
binary P/Q priority, positive discharge time, and no wind mechanical records;
other releases remain gated. PSS/E 35.3 Release Notes correct the 35.2 table's
`T<0` typo to `T>0`. The focused renewable importer, REECC1 schema and battery
tests pass (26). Coverage is now 188/445 reviewed bindings, 256 pending, with
180 catalogue entries. No solver files changed; no PSS/E trajectory comparison
is claimed.

## 2026-10-29 — WT2G1 source-state reconciliation

Downloaded the official PowerWorld block-diagram PDFs 17 and 18 to
`model_research/sources/` and pinned their sizes and SHA-256 in `SOURCES.md`.
PowerWorld's WT2G1 diagram lists four electrical states, while the PSS/E 35.2
§17.7 sheet lists `Eq'`, `Ed'`, and an unspecified internal state. The WT2E1
diagram confirms the three controller memories but does not settle the
WT2G1/WT2E1 resistance base or PSS/E hidden-shunt initialization. The existing
two-flux-state core and solved-Q shunt therefore remain useful native research
components, not a reviewed PSS/E binding. No source coverage was promoted.

## 2026-10-29 — PSS/E 33.10 MINS source layouts

The supplied 33.10 Model Library §§31.1–31.2 explicitly documents the
FRQTPAT and VTGTPAT MINS layouts: monitored bus, generator bus, quoted machine
ID, and four ordered thresholds/timers. Added release-33 schemas alongside
the existing release-35 layouts; release 34 remains gated because no reviewed
34 model-library sheet is available. Five focused parser cases pass and the
coverage ledger records v33 layouts. Import status remains pending because
remote measurement and generator trip action are not connected to the native
machine host.

## 2026-10-29 — FRQTPAT and VTGTPAT source-host review

The PSS/E 33.10/35.2 manuals define FRQTPAT and VTGTPAT as MINS records, not
DYR records. Added release-33 and release-35 typed parsing for the three user ICONs
(measurement bus, generator bus and machine ID) and four ordered CONs; v34
remains gated. Parser tests pass for both models and release gates, and the live
coverage ledger now records their layouts while leaving import status pending.
Added source-specific FRQTPAT/VTGTPAT RMS templates and editor catalogue
entries, reusing the shared band-pickup and breaker-delay equations with
configurable source thresholds and times. Catalogue and parser checks pass (11
tests); coverage now reports 180 native templates while keeping both imports
pending. Remote-bus routing and PSS/E generator-disconnection action remain
unconnected, so no source binding coverage was claimed.

## 2026-10-29 — PSS7C native template and restricted 35.2 binding

Added a 19-state PSS7C template with two limited/washout/transducer input paths,
M/N ramp tracking, four canonical phase states, output limiting and the
PSSON/PSSOFF machine-power latch. The PSS/E 35.2 `USRMDL` binding maps all 32
CONs and connects selectors 1/3/5. User-wrapper model-name resolution now
retains the PSS7C binding through generator assembly. Frequency,
accelerating-power, voltage-derivative and compensated-frequency selector 7
remain rejected; the allocated compensated-frequency washout is dormant for
the supported subset. Profiles 33/34/36 remain gated. Focused parser,
parameter, state-count, selector, transfer-function, persistence and connected
GENROU/AC6A equilibrium tests pass (14 tests). Coverage is 183/445 reviewed
with restrictions, 262 pending and 174 catalogue entries. No PSS/E trajectory
comparison is claimed.

## 2026-10-29 — OSTB2T native template and restricted source binding

Implemented the four-state 20-CON Ontario Hydro OSTB2T block from PSS/E 33.10
and 35.2. The template preserves the source's T1/T3 and T2/T4 ratio fields,
terminal-voltage path, LLIM/HLIM and VSMN/VSMX clipping, and S1 TSEAL/T-ON/T-OFF
logic. Connected the existing release-owned direct schemas to the reviewed
binding in both profiles; 34/36 remain gated. Integrated GENROU/SEXS checks
confirm speed-deviation, terminal-voltage and field-voltage wiring and
operating-point initialization. Template persistence, 20-constant mapping,
S1 sealing and timed transitions pass (20 focused template, parser and
connected-conversion tests). The adjacent RMS/PSS/E regression passes 859
tests. Coverage is 180/445 reviewed with restrictions, 265 pending and 171
catalogue entries. No PSS/E trajectory comparison is claimed.
See [STABILIZERS.md](STABILIZERS.md#ontario-hydro-ostb2t).

## 2026-10-29 — HYGOVR1 restricted 35.2 template and binding

Added the exact §7.20 26-CON schema, ten-state native governor, and a 35.2-only
DYR binding. The WRPC and PowerWorld block diagrams establish the speed filter,
four lead-lag stages, KP/s governor, optional Pelec feedback, rate-limited gate,
DB2 deadband and rigid-water-column equations. Import initialization is checked
at machine equilibrium for gate feedback and filtered Pelec, TRATE and MBASE,
and template/runtime graphs. The PSS/E DYR has no gate-curve fields: the source
binding uses the identity N_GV curve as an explicit inference. Nonidentity gate
curves cannot be represented. Positive PMIN above half the DB2 width is required
to avoid a singular hydraulic ratio. Profiles 33/34/36 remain gated. Thirteen
focused tests pass; no PSS/E runtime trajectory comparison or solver-file change.
See [HYGOVR1.md](HYGOVR1.md) for equations, restrictions and sources.

## 2026-10-29 — OSTB2T / OSTB5T source layouts

Added matching 33.10 and 35.2 schemas for both Ontario Hydro stabilizers and
focused checks for all 20 constants, truncation, and release gates. The sheets
provide separate first/second-order filter labels and a common S1 seal/on/off
logic description; the exact OSTB5T quadratic equations and timed switching
state transitions still need an authoritative realization before a native
template or import binding can be claimed. Profiles 34/36 remain gated.

## 2026-10-29 — OSTB5T native kernel reuse and connected binding

The 35.2 OSTB5T diagram confirms the same washout, two lead-lag sections,
voltage path and S1 switching as OSTB2T; its “quadratic” state labels refer to
the combined lead-lag path. Added an OSTB5T catalogue registration and a
restricted 33.10/35.2 source binding. The importer translates T1, T2, T3/T4
and T4 into the shared kernel's lead-lag numerator and denominator constants.
Tests check those conversions and connected GENROU/SEXS initialization in both
source profiles and stored/runtime forms. The focused Ontario suite passes 25
tests. Profiles 34/36 remain gated; no PSS/E trajectory comparison is claimed.
See [STABILIZERS.md](STABILIZERS.md#ontario-hydro-ostb5t).

## 2026-10-29 — BEPSST restricted PSS path

Added matching 33.10/35.2 five-ICON, 21-CON schemas, the six-state native PSS
path, and a restricted direct binding for selectors 1/3/5 with ITS=0. Both
measured inputs connect to local generator signals or reviewed remote bus
voltage; terminal-voltage supervision uses the frozen initial bus voltage. The
PSS path includes T3's documented zero-time numerator reduction, three output
lead-lags, clipping and the VCU/VCL voltage gate. The TEB trip/retreat branch
remains unsupported and nonzero ITS is rejected; 34/36 remain gated. Eight
focused schema, parameter, template and connected stored/runtime tests pass.
No PSS/E trajectory comparison is claimed.

## 2026-10-29 — PSS7C PSS/E 35.2 source layout

Added the exact 35.2 `USRMDL` schema from Model Library section 3.14:
`3,0,6,32,19,5`, six ordered input ICONs, 32 ordered CONs, 19 allocated
states and five allocated VARs. Focused tests check payload ordering, allocation
mismatch and release gating. The sheet identifies IEEE 421.5-2016 PSS7C and
labels state/VAR roles, but does not provide full equations or prove remote
measurement and compensated-frequency behavior; native template and import
remain pending.

## 2026-10-29 — CGEN1 direct-record schemas

Added matching 33.10 and 35.2 schemas for the exact 27-CON, no-ICON CGEN1
record, verified against PSS/E 33.10 Model Library pages 1-11–1-12 and 35.2
Model Library section 1.3, pages 7–9. Parser tests check every ordered field,
truncation, and release gating for 34/36. This is source-layout coverage only;
the eighth-order equivalent-circuit template and generator initialization are
not implemented, so CGEN1 remains pending import.

## 2026-10-29 — GAST2A direct-record source contract

Added matching 33.10 and 35.2 schemas for the exact 31-CON direct GAST2A
record, preserving the turbine, governor, delay and temperature-control fields
in source order. Focused parser tests cover field names/values, truncation and
the unreviewed 34/36 gates. The source sheet lists 13 states, including paired
states for the three explicit delays; native delay realization, operating-point
initialization and generator binding remain pending. The manual allocates these
states but does not define their equations or delay realization, so the proposed
Padé template was discarded rather than treating an approximation as PSS/E
compatibility. No solver files changed.

## 2026-10-29 — GAST2A equation diagram recovered

Read the GAST2A page in the already archived PowerWorld Block Diagrams 17 PDF
at full resolution. It supplies the missing transfer paths and turbine
functions: speed governor, fuel/valve feedback, temperature path, thermocouple,
radiation shield, turbine dynamics, and `f1`/`f2` equations. Added
`GAST2A.md` with the exact 31-CON contract, 13-state allocation, source
equations, and remaining implementation gates. The delay block realization
and machine operating-point initialization still need source-level review; no
native builder or binding has been added, and coverage remains pending.

## 2026-10-29 — GAST2A native RMS template

Implemented the 13-state GAST2A equations from the recovered diagram: bounded
droop/isochronous speed control, temperature low-value override, fuel feedback,
valve positioner, fuel system, radiation/thermocouple path, turbine functions,
and three paired-lag delay approximations. Registered GAST2A in the native RMS
factory and editor catalogue. Default equilibrium, control direction,
isochronous mode, zero-delay reductions and invalid-setting checks pass; the
native/template/schema/catalogue checks pass (16). Coverage now reports 182
native catalogue entries but remains 188/445 reviewed source bindings. DYR
binding remains gated on machine-derived initialization, delay/handover
validation and source trajectory comparison. The six RMS solver/problem files
were not edited.

## 2026-10-29 — CPAAUT auxiliary-record source validation

Matched the 33.10 and 35.2 Program Operation Manual auxiliary-device contract:
the target is a quoted DC/FACTS device name, DVTYP selects two-terminal DC,
multi-terminal DC, VSC DC or FACTS, and SGNDX is bounded by the corresponding
4/12/2/1 injection-slot capacities. The parser now rejects invalid names,
types and slot numbers, with release-focused regression coverage. This validates
the record contract only; no native DC/FACTS signal host exists, so CPAAUT
remains pending and no conversion binding is claimed.

## 2026-10-29 — ST10C restricted PSS/E 35.2 implementation

Added the exact five-ICON/25-CON §6.85 schema, a native AVR and terminal-fed
rectifier realization, catalogue/editor registration, and a restricted direct
binding for the all-summation/terminal-fed selector combination. Focused schema,
template and connected GENROU import checks pass (4 tests). Selector-dependent
parallel limiter/PSS paths, independent supply, and profiles 33/34/36 remain
unsupported; no source-simulator trajectory comparison is claimed. Coverage is
178/445 reviewed bindings, 267 pending, with 169 catalogue entries.

## 2026-10-29 — PSS/E 35.2 CIM load-motor record schemas

Added exact 35.2 direct DYR layouts for CIM5AL/AR/BL/OW/ZN, CIM6AL/AR/BL/OW/ZN
and CIMWAL/AR/BL/OW/ZN. Their IT ICON and ordered 19/23/21 CON fields are
covered across all scope suffixes; v33/v34/v36 are explicitly not inferred.
Three schema tests pass, including truncation and release gating. These
identifiers remain pending import until motor equations, initialization,
scope expansion and trip/breaker integration are implemented and validated.
Coverage was regenerated; parser availability does not promote binding status.

## 2026-10-29 — WECC REEC_C battery stage

Added a native battery component for the archived WECC REEC_C energy branch:
the `s7` state integrates generated active power over discharge time, reports
`SOCini-s7`, disables charge/discharge at the corresponding SOC boundaries,
and sums the auxiliary current into the active-current order. The component is
connected into the existing REGCA/REECA current-source chain behind an explicit
bidirectional setting. The focused battery/REECA tests pass (14). The broader
RMS terminal assembly file reports 281 passed and 10 failures in WT2 and
phasor-current-source initialization paths. PSS/E REECC1 selector and
initialization semantics remain unresolved; its printed negative-T constraint
also conflicts with the positive WECC discharge-time equation. The direct DYR
binding remains pending. Coverage is current at 162/445 reviewed, with REECC1
pending. No solver or RMS problem files changed.

## 2026-10-29 — PSS/E 33.10 Type 3 wind wrapper imports

Enabled the exact 33.10 WTDTAU1, WTARAU1, WTPTAU1 and machine-other WTTQAU1
wrappers in the connected REGCAU1/REECAU1 wind chain. REPCTAU1 now routes its
local active Pref through the required Type 3 WTTQAU1 path. Wrapper allocation
counts and payload positions are preserved; WTTQAU1 keeps IC=505 distinct from
renewable-torque IC=108. Conversion is limited to profile 33, the documented
local plant selectors and complete mechanical hosts; profile 36 remains gated.
The focused PSS/E renewable schema/import set passes (46 tests). Coverage is
161/445 reviewed, 284 pending and 166 catalogue entries. No solver files changed.

## 2026-10-29 — PSS/E 35.2 REPCTA1 Type 3 plant binding

Added the direct 35.2 REPCTA1 source binding to the local renewable assembly.
Its active plant Pref now routes through the required WTTQA1 torque controller
and its existing Type 3 connection to REECA1. Duplicate/missing source hosts,
nonlocal measurements, frequency response and unsupported profiles remain
rejected. The focused PSS/E renewable binding/schema suite passes (29 tests);
coverage is 156/445 reviewed, 289 pending and 166 native catalogue entries.
No solver files changed.

## 2026-10-29 — PSS/E 35.2 Type 3 wind mechanical import

Connected the existing WTDTA1 shaft, WTARA1 aerodynamic, WTTQA1 torque and
WTPTA1 pitch templates to the restricted REGCA1/REECA1 source assembly. The
35.2 direct records now map by named fields; WTTQA1 TFLAG is limited to its two
documented paths, REECA1 PFLAG=1 requires WTDTA1, and the torque/pitch/aero
records require their source hosts. The importer rejects duplicate controls,
unsupported pairings, the 33.10 wrappers and non-35 profiles. Four focused
source-binding and schema groups pass (25 tests). Coverage is 155/445 reviewed
bindings, with 290 pending and 166 catalogue entries. No solver files changed.
The broader selected renewable RMS/import run passed 53 checks and reproduced
one pre-existing phasor current-host power-base initialization failure outside
this importer change.

## 2026-10-29 — REECA1 local reactive selectors connected

The 35.2 `REGCA1`/`REECA1` current-source importer now accepts local direct-
power constant-Q, constant-PF, local-voltage and coordinated Q/V selections
within its existing `KHV=0`, no-remote-bus restrictions. The Q/V realizations
now include the source `TIQ` current-command lag; connected initialization
seeds its memory and both regulator memories from the solved operating point.
Importer coverage exercises each selector path. The focused PSSe/RMS set
passed 16 tests; the broader five-file run passed 314 and reproduced three
unrelated existing failures in WT2 phasor initialization and the generic
renewable-current-host phasor base check. No solver files were edited.

## 2026-10-29 — PSS/E 35.2 REECC1 battery record contract

Added the release-owned five-ICON/45-CON direct DYR schema for PSS/E Model
Library §18.4. Positional tests cover the four voltage-current capability
pairs, discharge time and SOC fields, reject truncated records, and confirm
that 33/34/36 are not promoted from this source sheet. Three focused schema
tests pass. REECC1 remains pending native battery and SOC equations, host
integration, and reviewed DYR binding; the CGMES `REECC` model is a separate
standard and is not reused.

## 2026-10-29 — REECC1 source-page reconciliation

Re-extracted PSS/E 35.2 Model Library §18.4, pages 678–680. The five ICON
meanings, seven state names, four ordered V-I pairs, SOC limits and discharge
time are all on the REECC1 pages; the prior claim that the next REECA1 page
was part of its table was an extraction-boundary error. The source still has
no REECC1 block diagram or state equations for battery energy, residual-energy
power limits, or `Paux`, and does not completely specify flag routing. Updated
`RENEWABLES.md` with the corrected evidence and explicit implementation gate.
The parser-only schema remains unchanged and no DYR binding was enabled.

## 2026-10-29 — ST8C source contract reviewed

Checked PSS/E 35.2 Model Library §6.83 and its block diagram. ST8C has 24
CONs, four ICONs, five listed states, an `IFDREF` output, a field-current PI,
two rectifier supply channels and a separate field-current feedback filter.
The manual defines limiter selector positions 1/2 only; position 3 stays
unsupported. This is a distinct model from ST9C and needs an explicit `IFD`
host measurement and independent-source port. The source contract is recorded
in `EXCITERS.md`. A five-state template and restricted 35.2 binding now exist.
Both rectifier channels use their own `KC*IFD/source` loading and voltage cap,
and field forcing is `VA*VB1+VB2`. SW1 1/2, documented OEL/UEL 1/2, and unused
SCL values 1–3 are mapped. Six native tests, three schema/import tests and the
international catalog test pass. A generic importer equilibrium helper does
not resolve the machine's state-dependent terminal-current phasors, so a full
imported operating-point residual remains unverified; profiles 33/34/36 and
trajectory equivalence are also pending.

## 2026-10-29 — AC3C native template and catalog registration

Added a native AC3C entry with the 28 constants printed in PSS/E 35.2 §6.3.
The graph follows the plotted PID, lead-lag, field-rate feedback, and separate
OEL/UEL summation or takeover paths, reusing ESAC3A's rotating-field equations.
The parameter/state conflict in the PSS/E example and state table remains
unresolved, so this template is not enabled for DYR conversion. Focused AC3C,
AC9C, and full international-catalog checks pass (14 tests); coverage is
149/445 reviewed bindings, 296 pending, and 165 native catalogue entries.

## 2026-10-29 — AC3C documented record-length variants

The PSS/E 35.2 AC3C sheet's table defines 28 CONs while its sample record ends
at J+21. The parser now retains both documented lengths and names the parsed
prefix constants. Added parser coverage for the 22-CON sample. This does not
resolve which PID configuration PSS/E executes or the five-state versus PID
state discrepancy; AC3C remains unbound and coverage is unchanged.

## 2026-10-29 — CMLD 35.2 source parser contract

Added the ordinary CMLD bus/owner/zone/area/all DYR layouts from PSS/E 35.2
Model Library §9.6: all 133 named constants, target-load classification and
explicit/wildcard load IDs. Five suffix parser cases validate full order and
values; profiles 33/34/36 remain gated.

Added the native CMLD static branch component: remaining static fraction,
P1/P2 and Q1/Q2 voltage curves, and active/reactive frequency sensitivity.
Tests cover nominal equilibrium, voltage/frequency response, fraction
normalization and invalid settings.

Added a restricted source binding for all five ordinary CMLD records. It
expands exact bus/owner/zone/area/all scopes, handles explicit and wildcard
load IDs, checks solved voltage and source-vs-RAW power factor, and rejects
overlaps or existing load models. It attaches only when motor/electronic
fractions, shunt/feeder/transformer terms and frequency terms are zero, LTC is
disabled, and transformer ratios are unity. The coverage ledger records this
as reviewed with restrictions, not full CMLD support. The composite host,
electronic and motor branches, feeder/transformer, protections, and source load
MVA-base semantics remain continuation work. DGU2 variants and profiles
33/34/36 remain unsupported.

## 2026-10-29 — AC9C restricted 35.2 DYR binding

Added the direct PSS/E 35.2 AC9C excitation binding for both documented
thyristor and chopper stages and OEL/UEL selector positions 1/2. It maps the ordered 42 CONs
and four ICONs, including positional `VFWMIN`, both SW1 source choices, live
machine phasors and field current, and initializes the internal exciter voltage
from the solved machine field operating point. Initialization evaluates each
chopper threshold branch against the resulting PI output and seeds the matching
`VR` and regulator-integrator values. Stored/runtime equilibrium checks pass
for both power-stage modes. OEL/UEL position 3 and separate
external OEL/UEL attachments remain rejected because their source behavior or
initialized native path is not reviewed.
Profiles 33/34/36 remain gated. Stored/runtime equilibrium and unsupported-mode
checks pass. The focused AC9C component and PSS/E suite passes (55 tests). Coverage is now
149/445 reviewed bindings, 296 pending and 164 native catalogue entries.

## 2026-10-29 — AC11C native template and restricted 35.2 binding

Added the nine-state AC11C regulator, limiter and stabilizer paths, terminal-
fed and independent potential-source bridges, boost release and rotating
exciter. The source binding maps all 36 CONs/five ICONs, attaches live terminal
phasors and field current, routes supplementary voltage and limiter signals,
and seeds the internal exciter voltage from the machine's solved field voltage
and current. PSS/E 35.2 limiter positions (a), (b) and (c), both SW1 sources,
and stored/runtime operating-point equilibrium pass focused checks (14 tests).
The source's unused SCL ports remain inactive. Profiles 33/34/36 remain gated
without release-specific layouts. Coverage is now
149/445 reviewed bindings, 296 pending and 164 native catalogue entries. The
ledger was regenerated; its check uses a temporary in-memory alias for an
unrelated CGMES import mismatch.

## 2026-10-29 — AC9C seven-state native controller composition

Connected the terminal transducer, PID, documented OEL/UEL positions 1/2,
field-current PI, dual potential-source channels, bridge, freewheel feedback,
chopper/thyristor stage and rotating exciter into the seven-state public AC9C
catalogue entry. A connected nominal operating point checks all state and
algebraic residuals; terminal source and current source values reproduce the
documented `VCT=VB1*VB2` path. The focused AC9C component/controller and PSS/E
schema suite passes (47 tests).
PSS/E's third OEL/UEL selector position and machine initialization remain
unresolved, so no DYR source binding was added. Coverage stays at 148/445
reviewed, 297 pending, and now 164 native catalogue entries.

## 2026-10-29 — AC9C duplicate parameter label resolved by field position

Rechecked PSS/E 35.2 Model Library §6.14: the J+19 row explicitly describes
minimum freewheel feedback even though its symbol is printed `KE`; J+23 is the
exciter `KE`. The duplicate label therefore does not block positional binding.
OEL/UEL/SCL ICON position 3 remains undefined in the PSS/E notes, and the
connected machine initialization has not been implemented, so AC9C stays
pending as a source binding.

## 2026-10-29 — PSS4B three-band template and restricted source binding

Implemented the 32-state low/intermediate/high-frequency stabilizer from the
matching PSS/E 33.10 §3.11 and 35.2 §3.12 diagrams. The native graph preserves
the 75-CON parameter order, source notch and transducer transfers, six cascaded
lead-lag paths, three band limits and final VST limits. The importer connects
local rotor-speed deviation and electrical power on machine MBASE, then adds
VOTHSG to the exciter's supplementary-voltage sum. Focused parser/template and
stored/runtime equilibrium checks pass for both source releases (11 checks).
Profiles 34/36 remain gated without supplied layout evidence. The ledger now
counts PSS4B as reviewed with these release restrictions.

## 2026-10-29 — ST9C restricted 35.2 direct binding

Activated the section 6.84 direct layout for field-dynamic machines. The
converter maps all 18 CONs, converts THETAP from degrees, preserves the four
ICONs and maps SW1 positions A/B to terminal/independent supply. It connects
live machine phasors and optional stabilizer output, then seeds field voltage
and loaded supply from the solved operating point. External UEL/OEL assignments
are rejected because the native takeover gates are not represented; profiles
33/34/36 remain gated. The connected source-position, stored/runtime and
limiter-rejection checks pass along with the ST9C native tests (11 total).
Coverage is 147/445 reviewed with 298 pending and 162 catalogue entries. No
solver files were changed.

## 2026-10-29 — PSS1A native catalogue realization

Added a PSS1A catalogue template using the supplied 35.2 section 3.7 map into
the existing IEEEST kernel: A4/A5/A6 and voltage supervision are disabled, and
the two reset times both use TW. The focused parameter and catalogue check
passes. PSS/E documents PSS1A through an IEEEST DYR record, so no separate
PSS1A source binding or direct record schema was invented; source assignments
continue to use IEEEST.

## 2026-10-29 — MAXEX1 EFD-only source binding

Added matching 33.10 section 5.1 and 35.2 section 5.2 DYR layouts with ten
ordered EFD limiter constants and no ICON, following each sheet's explicit DYR
call syntax despite its separate status-ICON table. The importer maps MAXEX1 to
the shared inverse-time reset-integrator kernel in fixed EFD mode and connects
the field measurement and limiter output on AC6A/ESAC6A hosts. Parser layout,
parameter mapping, and both host assemblies pass within the combined limiter
suite (22 tests). The schema explicitly declines inherited 34/36 layouts; the
status ICON semantics beyond the documented call syntax and other exciter hosts
remain unreviewed. Coverage passes its freshness check at 144/445 using a
test-only in-memory alias for the unrelated CGMES import mismatch.

## 2026-10-29 — ST9C native source-parameter surface

Added a typed physical-parameter object for the existing ST9C native graph and
replaced its fixed defaults for all 18 PSS/E CONs, including the compound-source
phase angle in radians. The builder rejects nonfinite values, zero denominator
times and unordered regulator limits. The focused coefficient and compound
source checks pass (3) using a test-only in-memory alias for the unrelated
CGMES import mismatch. The DYR binding remains pending: ICON takeover routing
and the connected operating-point reference are not yet implemented.

## 2026-10-29 — MAXEX2 restricted source binding

Implemented the matching PSS/E 33.10 section 5.2 and 35.2 section 5.3 direct
records. The importer maps all ten CONs and the ICON selector (0=EFD, 1=IFD)
into the native contact/reset-integrator template, then connects its selected
measurement and voltage offset on AC6A/ESAC6A hosts. Both selector paths and
all imported assignments pass connected conversion checks. Other exciter hosts
and release profiles 34/36 remain unreviewed. The MAXEX2/OEL2C focused suite
passes (18), and the coverage generator check passes at 143/445 when run with
the same test-only in-memory alias. Ordinary project imports still hit the
unrelated CGMES schema mismatch; no solver or RMS problem files changed.

## 2026-10-29 — CCOMP4A linked-machine current-feedback binding

Added the restricted PSS/E 35.2 CCOMP4A source binding using the documented
BUS/ID links, K1–K4/Kc/Vmax/Vmin parameters and host exciter measurement path.
The importer resolves three exact peer machine identities, requires all four
machines to have native DYR machine templates and zero RAW GSU RT/XT, and uses
live terminal complex-current imaginary parts with conversion to the host
MBASE. CCOMP4A host assemblies are deferred until ordinary peer machine models
have been built; unresolved links reject the whole host assignment. A four
generator integration regression with differing machine MVA bases passes.
PSS/E 35.2 section 2.1 specifies the reactive terminal-current meaning, linked
identities, host attachment and zero-GSU requirement; releases 33/34 remain
unreviewed. Focused PSS/E auxiliary/schema and native compensator tests pass
(726). The coverage ledger now reports 141/445 reviewed and 304 pending. No
solver or RMS problem files changed.

## 2026-10-29 — TGOV2 importer initialization correction

The expanded PSS/E auxiliary conversion suite exposed an unbound local variable
in TGOV2 initialization. Removed the stray turbine-rating factor: TGOV2 uses the
machine MVA base, and the importer connects its output with the same machine to
system base ratio. The full focused auxiliary/schema/compensator suite passes.

## 2026-10-29 — ST6B four-state template and restricted source binding

Connected the native four-state ST6B realization to direct PSS/E 33.10 and
35.2 records. The source constants now drive the voltage lag, PI and filtered
KDA/TDA derivative, KG/TG field feedback and current limiter; the attached
machine path initializes at its solved operating point for stored and runtime
graphs. The connected regression combines the exciter with STABNI and retains a
zero residual; this checks initialization, not limiter response. Review of the
source diagram found separate HV/LV gates and two OEL entry positions, which
the native template does not model. Therefore external OEL2C and MNLEX1
compositions are rejected until the gate paths are implemented; UEL/OEL
disturbance behavior is unreviewed. The available-supply convention is
restricted to terminal voltage because the supplied DYR layouts have no supply
selector; profiles 34/36 remain unreviewed. Focused schema, equation and
connected-equilibrium/rejection checks pass (9);
coverage is 140/445 reviewed with 305 pending. The regenerated ledger passes
its freshness check. No solver or RMS problem files changed.

## 2026-10-29 — AC9C limiter selector boundary reconfirmed

Rechecked the AC9C direct sheet against the existing native component chain.
PSS/E 35.2 lists OEL/UEL/SCL ICON values 1 through 3 but names only positions
1 and 2; the connected native composite still exposes its limiter gate input
open. PowerWorld's independent 2016 diagram assigns value 3 to a second gate,
but that alone does not establish PSS/E's selector semantics. The terminal-fed
source equations and individual components remain tested; full limiter routing
and operating-point attachment are not. The focused native AC9C component and
PSS/E schema checks pass (41). AC9C remains pending and no source binding was
promoted.

## 2026-10-29 — AC3C 35.2 parser contract captured

Added a PSS/E 35.2 direct-record schema using section 6.3's complete 28-CON
parameter table, including the six PID values. The same sheet's sample record
still ends at J+21, so the 33/34/36 schemas and DYR-to-template binding remain
unreviewed. The focused parser checks confirm field order and release gating
(`2 passed`); coverage now records the 35.2 table layout while AC3C remains
pending. No RMS solver/problem files changed.

## 2026-10-29 — AC3C independent diagram reference archived

Archived PSCAD's 2016 AC exciter reference and added its exact URL, retrieval
time, size and SHA-256 to `SOURCES.md`. Its AC3C page independently lists the
PID constants present in the PSS/E 35.2 table, supporting that table's physical
interpretation but not resolving the shorter PSS/E record example or state
realization. No model binding or coverage promotion was made.

## 2026-10-29 — TGOV3D deadband and rating bindings

Implemented the 35.2 TGOV3D asymmetric deadband on the TGOV3 speed path and
converted positive TRATE from turbine-base pu through MW to machine/system
bases; zero TRATE uses machine MVA. Enabled the 35.2 direct TGOV3D record and
the separate 33.10 TGOV3DU wrapper contract on the shared six-state template.
Both source names have explicit bindings. Connected power-flow equilibrium
checks cover TGOV3 and the new TGOV3D direct path; focused TGOV3 tests pass
(24). The focused suite now also evaluates asymmetric deadband response above,
inside and below the thresholds. The shared turbine valve-chart approximation and out-of-record TI
default remain documented restrictions. PSS/E 34 remains unreviewed. No solver
or RMS problem files changed.

## 2026-10-29 — COMPCC second-machine identity correction

Rechecked the COMPCC `M` field against the PSS/E 35.2 record signature and the
PSS/E 32 Model Library sheet: `M` is the second machine identifier at the same
bus, not a second bus number. Corrected the v35 parser schema and its
character-ID regression; the existing parse-only layout was mislabeled. The
source binding remains pending because both COMPCC voltage outputs must feed
the two exact machine exciters with consistent initialization.

## 2026-10-29 — CCOMP4U1 legacy cross-current binding

Added the PSS/E 33.10 section 2.1 `CCOMP4U1` wrapper contract
(`2,0,6,7,0,5`) with six ordered bus/unit ICONs and seven `CCOMP4A` constants.
The importer preserves the source `USRMDL` record identity while assembling
the existing native CCOMP4A component, resolving all four generator currents,
and wiring both stored and runtime assemblies. Direct-35 and wrapper-33
cross-current regressions pass, along with wrapper layout/invalid-allocation
checks. The binding inherits the source restrictions: four distinct units,
exact identities, zero transformer impedance for every unit, and current
conversion to the host machine base. Profiles 34–36 remain unreviewed for this
wrapper. Coverage is regenerated from the release-owned binding and schema.

## 2026-10-29 — COMPCC direct 33.10 layout

The supplied 33.10 section 2.3 and 35.2 section 2.3 define the same direct
COMPCC record: one quoted machine-2 identifier at the host bus and four
system-base impedances. Added the 33.10 schema and reused the existing
restricted cross-machine import, including exact machine identities and both
stored/runtime SEXS reference rewrites. The linked-machine regression passes
for releases 33 and 35. Profile 34 is explicitly gated because its layout was
not reviewed; profile 36 inherits the reviewed 35 layout. No new native
equations were needed.

## 2026-10-29 — Renewable composite regression and base-mapping gate

A focused component run exposed two renewable test issues. The composite-chain
structural test checked the active current limiter against the reactive state
equation; corrected it to inspect the active-current equation, and the connected
polar-network regression now passes. The same run exposed a real phasor host
failure: with a 50 MVA generator on a 100 MVA system base, the current command
uses the default unity base ratio instead of `Snom/Sbase`, producing a factor-of-
two mismatch. Correcting this requires an RMS solver mapping change, which is
outside the authorized template scope, so the affected phasor path remains a
binding gate. No solver files were modified; converter DYR bindings remain
pending until this base conversion is resolved within scope.

## 2026-10-29 — REGCA1 moving LVPL target source clarification

The renewable research note previously treated the moving LVPL ceiling as
undefined. Rechecked the EPRI REGC_A diagram and PowerWorld's archived 2019
rate-limit note: LVPL is upstream of the `Tg` current lag, and `Rrpwr` limits
only the rate away from zero. A ceiling reduction therefore drives positive
`Ip` down through the ordinary lag without a sampled ceiling state. The existing
expression regression sets filtered voltage below its prior value and verifies
the resulting unrestricted negative state derivative. Connected time-domain
fault/recovery validation remains open; this clarification does not promote a
source binding.

## 2026-10-29 — REGCA1 state seed and REECA1 VDL curve domain

Connected phasor initialization at 0.888 pu exposed that REGCA1 seeded its
active-current lag at the unrestricted 1.126 pu power-flow command despite an
LVPL target of 0.413 pu. The seed now uses the same filtered-voltage-limited
target as the lag equation; a connected case and the isolated template
regression verify it. Separately, WECC Appendix B defines REECA1 VDLs as
piecewise-linear voltage/current pairs without a monotonic-current condition.
Removed the extra monotonic-current validation and tested a descending segment.
Focused REGCA1/REECA1 tests pass (17); the generated coverage check remains
130/445 because the complete converter/electrical/plant chain and source
bindings are still pending. No RMS solver files changed.

Follow-up composition audit found that `renewable_partial_chain.py` reset the
REGCA1 active-state seed to the raw PF command after adding the REECA limiter.
The composed initializer now substitutes the limiter output into the LVPL seed;
a structural regression verifies the raw command no longer bypasses that limit.
A connected phasor case additionally confirms that when both the PF command and
initial REECA limiter output exceed a depressed-voltage LVPL ceiling, the
attached REGCA1 state is seeded at the formula-derived ceiling. The combined
focused renewable tests pass (18).

## 2026-10-29 — REGCA1 LVPL-consistent active-state initialization

The PSS/E 35.2 state table identifies `Ip` as the converter lag state, and the
EPRI/PowerWorld REGC_A diagrams place the LVPL path before the `1/(1+s*Tg)`
lag. The template previously initialized that state from unrestricted
`IpCommand`, even when the filtered-voltage LVPL target was lower. Changed the
state initialization expression to the same LVPL-limited active target used by
the lag equation. A connected 100 MVA phasor case at 0.888 pu terminal voltage
has a 1.126 pu current command and a 0.413 pu LVPL ceiling; the attached RMS
model now seeds `Ip` at 0.413 pu. The eight focused REGCA1 template checks and
the connected initialization regression pass (9 total). At that checkpoint,
connected high-voltage time-domain behavior, zero-Tg hybrid limits, complete
REECA/REPCA assembly and all source bindings remained open. The moving-target
equation was subsequently clarified in the entry above. No solver files changed.

## 2026-10-29 — REGCA1 high-voltage characteristic correction

Replaced the earlier voltage-projection interpretation with the PSS/E REGCA1
current law: `KHV*max(V-VOLIM, 0)`, bounded by the available reactive current
above `IOLIM`. `ACCEL` remains in the source record as numerical iteration
metadata and does not change the converged physical output. The GE/WECC
Appendix A iterative procedure is documented as a distinct implementation.
Updated the connected phasor regression to assert the current law across
reactive-load perturbation and restoration. The focused REGCA1 suite passes
(9 tests), including rejection of nonnegative `IOLIM` as required by the PSS/E
35.2 field definition; the connected high-voltage regression also passes. No
RMS solver files were modified. Full DYR source binding remains pending along
with zero-TG behavior, complete REECA/REPCA wiring and time-domain converter
validation.

## 2026-10-29 — WESGOV native template and source bindings

Implemented WESGOV's separate speed and filtered-power sample holds, sampled
PI command update, per-sample ALIM bound, and sequential T1/T2 mechanical lags.
Connected the governor to the machine speed, electrical power, and mechanical
power ports with the documented machine/turbine base conversion. PSS/E 33.10
WESGOV and WESGOVDU and 35.2 WESGOV and WESGOVD conversion paths pass focused
template and runtime-clone checks. The 34/36 layouts remain unreviewed and
unsupported; no source-equivalence claim is made for unspecified event ordering.
Regenerated `MODEL_COVERAGE.csv` from the live bindings and release schemas:
130/445 reviewed bindings, 315 pending, and 159 native catalogue entries;
`update_coverage.py --check` passes.

## 2026-10-29 — Type 2 rotor-resistance equation boundary review

The Type 2 controller's `RrotPu` output remains wired to the generator-system
composite boundary as required by the CGMES interconnection diagram. The prior
attempt to turn it into a dynamic `Tpo` adjustment was removed after checking
the equation scope: IEC 61400-27-1 leaves the asynchronous-generator model
external, and the shared fifth-order induction block has no external rotor
resistance branch. Local EA912 defines the base circuit conversion to `Tpo`,
but does not define how the Type 2 controller signal modifies that generic
machine realization. Preserve the open machine-side mapping until an equation
source specifies the branch and bases. No RMS template or RDF class changed;
no tests were run.

## 2026-10-29 — asynchronous-machine nominal frequency mapping

The shared fifth-order induction equations use `FNomHz` in the electrical
angular-frequency terms, but their reusable builder defaults that event to
50 Hz. The CGMES importer now replaces it with the converted network `fBase`
for both `AsynchronousMachineTimeConstantReactance` and
`AsynchronousMachineEquivalentCircuit` records. This covers the 50/60 Hz
parameterization without changing the shared RMS template. Python compilation
and the whitespace check pass; dynamic residual/transient checks were not run.

## 2026-10-29 — UEL2 stabilizer signal association

IEEE 421.5-2005 §10.2 identifies UEL2 `Vf` as the excitation-system
stabilizing signal, while the canonical 2.4.15 graph links the exciter to its
`PowerSystemStabilizerDynamics`. The UEL2 composite now connects `VfPu` to the
associated, already-composed PSS `VsPu` output when present and exposes `VfPu`
as a root input otherwise. `VfbPu` is also exposed at the root: IEEE describes
it as implementation-dependent non-windup feedback, and the CGMES graph gives
no canonical feedback-output association. The UEL2 equation TODO was narrowed
accordingly; no RDF classes or RMS templates changed.

## 2026-10-29 — GNLD legacy `pt`/`qt` source reconciliation

Compared the 2016 2.4.15 Dynamics RDF, the released 2020 61970-600-2 Dynamics
RDF, and IEC 61970-302:2023-06 Figure 177/Table 616. The older RDF alone
declares `pt`/`qt`; the later schema/source omit them and define `P_T`/`Q_T` as
internal recovery states. Seeding those states from the old fields would make
the 2023 equations leave the documented solved `P0`/`Q0` point at `V=V0`.
Corrected the implementation plan to preserve the old RDF values without
assigning unsupported meanings, and removed the earlier claim that they are
component shares belonging to `LoadStatic`. No canonical RDF parser fields,
equations, or RMS templates were changed.

## 2026-10-29 — Type 1A/1B induction-machine operating-point seed

Extended the existing fifth-order induction operating-point solve and state
seeding to canonical `WindGenTurbineType1aIEC` and
`WindGenTurbineType1bIEC` associations. It uses the already converted
machine-base parameters, solved terminal `Vm/Va`, and generator-base P/Q, then
seeds speed, fluxes, stator current, electromagnetic/generator torque, and
machine P/Q. Type 2 remains excluded because its controller's absolute
`RrotPu` has no sourced consumer in the canonical CGMES asynchronous-machine
equations. The seeding change was syntax-checked; no model trajectory or
composed residual was run, so numerical consistency across the drivetrain is
still unverified.

## 2026-10-29 — Pss5 frequency-selector composition

For `Pss5.isfreq=false`, the imported equation expects absolute per-unit
`FrequencyPu`, but the RMS network has no solved bus-frequency state. The PSS
previously stayed standalone in this mode, breaking its associated generator
and exciter path. Its P/Q measurement and `VsPu` output now compose with the
physical generator and exciter. A unique associated `RemoteInputSignal` of
kind `remoteBusFrequency` keeps the absolute-frequency root input; kind
`remoteBusFrequencyDeviation` exposes a deviation root input and adds 1 pu
before the equation port. Missing, ambiguous, or unsupported associations
leave absolute `FrequencyPu` host-provided with a diagnostic. Rotor-speed mode
continues to bind machine speed directly; no rotor-speed proxy or synthetic
frequency equation was added.

## 2026-10-29 — MAXEX2 legacy 33.10 layout

Compared PSS/E 33.10 section 5.2 with the already parsed 35.2 section 5.3
record. Both specify mode ICON M followed by EFDRATED/IFDRATED, three
level/time pairs, desired level, KMX and VLOW. Added the exact 33.10 schema and
confirmed 34/36 remain explicitly unreviewed. The MAXEX2 parser checks pass
(`3 passed`); the source binding stays pending because its native graph is not
the documented reset-integrator/contact-position model.

## 2026-10-29 — WESGOV sampled-control equation reference

Archived the independent PowerWorld WESGOV/WESGOVD diagram and checked it
against PSS/E 33.10 §7.46 and 35.2 §§7.53–7.54. Both source diagrams show
separate control-speed and electrical-power sample/hold paths, filtered
electrical power, droop, PI, two sequential mechanical-power lags and an
ALIM change bound between control samples. WESGOVD adds speed deadband and
TRATE base conversion. The evidence clarifies the required signal chain but
does not specify the discrete integrator update or event ordering in enough
detail to claim source-equivalent sampled operation. No binding was enabled;
the existing periodic sample utility alone is insufficient.

## 2026-10-29 — UEL2C connected 35.2 binding

Completed the PSS/E 35.2 UEL2C binding to its documented ST7C feedback host.
The native equations now use live terminal voltage for the VTF filter, live
machine-base P/Q for the measured-power filters and KADJ expression, and the
source VBIAS normalization before the P-Q curve lookup. Corrected generated
UEL2C equations that had used an example P numerator, omitted the Q-filter
input, and left adjustable KADJ fixed at zero. The adapter maps the complete
35.2 DYR record, connects ST7C `Vref_FBs` to VFB, and seeds operating-point
filter states from machine signals. Template and runtime assembly both pass
GENROU/ST7C equilibrium residual checks; UEL2C parameter/curve and ST7C checks
pass (`36 passed`). Zero filter/lead-lag times and VBIAS=0 remain rejected;
profile 36 remains unreviewed. Coverage is updated from the live binding.

## 2026-10-29 — Type 4B aerodynamic input boundary

Checked the canonical Type 4B RDF association surface and the existing turbine
composition. `WindTurbineType4bIEC` links its power controller, generator, and
mechanical block, but defines no aerodynamic-model association. Kept raw
`PaeroPu` as a host disturbance input and made the importer diagnostic and
implementation inventory state why it cannot be sourced through the RDF graph.
`FwtPu` likewise remains external because the RMS phasor network has no
waveform-measurement association. No RMS template or canonical RDF class was
changed; no tests were run.

## 2026-10-29 — CGMES synchronous-machine excitation base conversion

Applied IEC 61970-457 `efdBaseRatio` at the machine equation boundary for the
full subtransient, Type F/J, and simplified detailed-machine branches, including
the inverse conversion in machine-derived Efd initialization. Archived NERC's
2018 synchronous-machine guide and used its `S1.0=(IFNL-IFAG)/IFAG` relation to
convert the machine's air-gap-line Ifd output for `ifnl`; `ifag` uses the native
base. Canonical typical values supply omitted Efd ratio and S1/S12. The importer
does not expose an unconverted Ifd output for `iffl` or `other`, whose needed
base conventions are not derivable from the imported fields. `py_compile` and
diff checks pass; composed exciter operating-point residuals remain open.

## 2026-10-29 — expose the ST7C UEL2C feedback signal

The supplied PSS/E 35.2 UEL2C diagram identifies a dedicated `VFB` input for
ST7C, and the ST7C diagram places its `Vref_FBs` VAR after the OEL/UEL gates.
The native ST7C template now exposes its gate-selected reference at that point
as a sixth output; ST7B retains its prior five-output interface. The focused
self-feedback equation and port checks pass (`23 passed`). UEL2C remains
unbound until its complete DYR parameter mapping, solved-point initialization,
and connected ST7C runtime behavior are implemented and checked.

## 2026-10-29 — preserve the IEEE UEL2 zero-voltage singularity

Removed the unsourced `1e-8` denominator substitution from UEL2's `P/V**k1`
table input. The CGMES template now represents the IEEE 421.5-2005 §10.2
equation directly and records that zero filtered voltage is outside its defined
domain. This avoids silently changing the standardized characteristic; callers
must provide an operating point where the equation is defined.

## 2026-10-29 — CGMES Type 2 rotor-resistance boundary

Inspected the canonical CGMES 2.4.15 Type 2 interconnection diagram: it routes
`Rrot` from `WindContRotorRIEC` into the Type 2 generator system. The composed
VeraGrid Type 2 root now exports `RrotPu` to represent that sourced association.
IEC 61400-27-1:2020 §7.4.1 explicitly leaves the asynchronous-generator module
unspecified, so consumption by the generic machine equations remains open until
the selected machine realization and resistance base are sourced. The research
article's wound-rotor example is not treated as a canonical mapping.

## 2026-10-29 — fixed-period procedural sample-and-hold

Added `PeriodicSampleLogic` for a declared positive sample interval. It samples
the initial value, holds it between ticks, requests exact sample boundaries
through the existing procedural event interface, supports block remapping, and
round-trips through procedural serialization. Isolated behavior and persistence
checks pass. This supplies the sample clocks WESGOV needs, but does not yet
implement its discrete PI update, turbine lag composition, or `ALIM` slew rule;
WESGOV remains parse-only.

## 2026-10-29 — WESGOV release-specific DYR layouts

Added the direct nine-CON WESGOV layouts from PSS/E 33.10 §7.46 and 35.2
§7.53, the 33.10 WESGOVDU wrapper allocation from §7.47, and the direct
twelve-CON WESGOVD layout from 35.2 §7.54. The legacy wrapper omits its zero
ICON allocation field; the generic DYR framing now recognizes this documented
case alongside TGOV3DU. A standalone parser self-check passed all four layouts,
truncation rejection, and release gates. Focused pytest and the generated
coverage check could not run because the shared worktree currently has a syntax
error in `PowerFlow3ph/Formulations/pf_basic_formulation_3ph.py`; that file was
left untouched. These remain parse-only because sample/hold and between-sample
ALIM behavior is not yet represented by a native governor. No coverage binding
was promoted.

## 2026-10-29 — MAXEX2 independent diagram archived

Downloaded and verified PowerWorld's one-page MAXEX2 diagram into `sources/`
and recorded its size and SHA-256 in `SOURCES.md`. The diagram confirms the
PSS/E record's EFD/IFD selection, `desired level - measured field` error,
`KMX/s` reset integrator with bounds `VLOW..0`, and the three-point inverse
time characteristic. This adds equation evidence for replacing the generated
catalogue graph; it does not define the contact/timer transition convention or
make MAXEX2 importable. Coverage remains 126/445.

## 2026-10-29 — GGOV1 proportional-only load limiter

The tracked load-output realization supports `KILOAD=0` without a singularity:
its integral-tracking term becomes zero while proportional error-rate response
and `RDOWN`/`RUP` slew limits remain active. The native builder and source
conversion now accept this branch, while retaining positive `KPLOAD` and
`TFLOAD` requirements and rejecting unsupported `KPLOAD=0`. Added direct slew
and PSS/E conversion checks for zero load integral gain. This broadens the
supported GGOV1 parameter region; model-level coverage remains 126/445 because
GGOV1 was already counted within its reviewed restrictions.

## 2026-10-29 — AC9C limiter-selector source reconciliation

The PSS/E 35.2 Model Library page 163 says the limiter ICON can be 1 through 3,
but documents only 1 as position (a) and 2 as position (b). The same page says
`VSCLCUM`, `VUELSCL` and `VOELSCL` are shown per IEEE 421.5 but are not used by
PSS/E. The archived PowerWorld AC9C parameter page assigns meanings to all
three values, but that independent implementation cannot fill the missing
PSS/E definition. No ICON routing or DYR binding was added; selector 3 remains
unresolved and AC9C stays unbound at 126/445 reviewed bindings, 319 pending,
and 159 native catalogue entries.

## 2026-10-29 — AC9C dual source network and field forcing

Composed the PSS/E 35.2 §6.14 potential-source equations through both loaded
rectifier channels: SW1 selects terminal-derived `y` or independent `KP`, each
channel applies its own `KC`/`VBMAX` characteristic, and the diagram forms
`VCT=VB1*VB2`. Wired that source network into the controller's power-stage
input and closed the feedback from exciter state `VE`. Following the source
diagram to the field circuit also exposed a missing summation: field forcing is
`VA+VR-VFE`, so the controlled bridge output is now added to the selected power
stage output before the exciter state. Tests cover both SW1 positions, dual
channel multiplication, and field forcing through the composed chain; all 39
focused AC9C checks pass. ICON limiter routing and machine operating-point
attachment remain unreviewed, so AC9C remains unbound. Coverage is 126/445
reviewed source bindings, 319 pending, 159 native catalogue entries.

## 2026-10-29 — AC9C loaded potential-source channel

Added the source-defined AC9C channel equation from PSS/E 35.2 Model Library
§6.14: `IN=KC*VFE/VE`, `VB=min(VBMAX,VFE*FEX(IN))`, using the shared
five-region rectifier characteristic and the existing finite zero-denominator
convention. The block represents one channel so the independently selected
`KC1/VB1MAX` and `KC2/VB2MAX` values remain separate. Tests cover loading,
the channel ceiling, collapsed `VE`, and invalid initial normalization;
AC9C rectifier/exciter composition checks pass (`9 passed`). The source-channel
combination, SW1 mapping, machine attachment, and DYR binding remain pending.
Coverage remains 126/445 reviewed bindings, 319 pending, 159 native entries.

## 2026-10-29 — AC9C zero-field FEX evaluation

The AC9C rotating-exciter template evaluated `KC*IFD/VE` directly, although
PSS/E permits `VEMIN=0` and the same FEX characteristic is evaluated with
`safe_divide` in the other native rotating-exciter implementations. Changed
the live loading ratio to the established zero-supply convention and reject a
zero initial `VE`, where the published initialization equations would require
undefined divisions. A focused zero-state test verifies finite field dynamics
and zero delivered field voltage; the AC9C exciter/controller composition
checks pass (`8 passed`). Coverage remains 126/445 reviewed bindings, 319
pending, 159 native catalogue entries.

## 2026-10-29 — AC9C source selector and CON-name correction

Re-read PSS/E 35.2 Model Library §6.14, including printed pp. 161–163 and the
source diagram. PSS/E defines nonzero `SCT` as the thyristor bridge and zero as
the chopper; the native power-stage selector now has a tested source-value
translation. The `J+19` CON table labels the freewheel lower bound `KE`, while
the diagram and independent parameter reference identify it as `VFWMIN`; the
35.2 parser schema now uses the physical `VFWMIN` name. AC9C remains unbound:
the complete potential-source products, current/voltage capability branches,
and machine operating-point signal mapping still need equation and host review.
Focused parser/power-stage checks pass (`8 passed`); coverage remains
126/445 reviewed bindings, 319 pending, 159 native catalogue entries.

## 2026-10-29 — PSS/E UEL1 native equations and binding

Replaced the generated UEL1 graph that used fixed terminal phasors with the
PSS/E 33.10/35.2 source equations and live terminal-voltage/current ports.
Added the release-specific 15-CON schema and parameter mapping, connected
field-voltage feedback and REFUEL through the existing underexcitation
attachment, and seeded the three documented states at the inactive operating
point. Native equation, phasor-frame, zero-time and invalid-limit checks pass;
the composed GENROU/ST1C fixture passes full algebraic and differential
residual checks. This does not yet verify negative-VUIMIN high-value-gate
initialization or every supported exciter insertion path.

## 2026-10-29 — CGMES canonical class registry recount

Recomputed the generated `DY_CLASS_DICT` and live CGMES template registry:
224 canonical RDF classes, 157 registry keys, 155 keys matching canonical
classes, and 69 canonical classes with no individual builder. The two
noncanonical registry keys are implementation aliases, not RDF classes. The
no-builder inventory accounts for two equivalent-circuit parameter adapters
and classifies the remaining 67 as abstract, data, composite, equipment, or
proprietary records. Corrected the implementation plan's stale registry count
and clarified the `WindProtectionIEC` electrical trip wiring and open Figure
40 measurement host signals. No equation or parser behavior changed.

## 2026-10-29 — TGOV3 fast-valving schedule component

Added a reusable native schedule for the PSS/E 33.10 Model Library §7.36
diagram: the intercept valve starts at 1 at `TI`, closes linearly to 0 over
`TA`, holds until `TI+TB`, then reopens linearly to 1 over `TC`. Focused tests
check event boundaries, both ramp midpoints and invalid interval ordering
(`4 passed`). This schedule is not a complete TGOV3 governor: the existing
catalogue graph still does not match the six documented states, and the source
valve-flow curve has no equation-level definition. TGOV3 remains unbound.

## 2026-10-29 — AC9C terminal-fed potential source

Added the two stateless AC9C potential-source voltage magnitudes from the
PSS/E 35.2 Model Library §6.14 primary diagram. The first is the magnitude of
the phase-shifted terminal voltage plus compound-current/reactance term; the
second is the `KI2`-scaled terminal-current magnitude with the diagram's
0.001 pu lower bound. A focused test checks both equations, zero-current floor
and invariance under a common phasor-frame rotation. This closes one native
AC9C component only; rectifier-channel composition, selector inputs, machine
attachment and the DYR binding remain pending. The focused AC9C RMS suite
passes 27 checks.

## 2026-10-29 — CGMES Type 1 machine scope correction

Re-read the supplied DIN EN IEC 61970-302:2023-06 draft, §5.3.5.1–5.3.5.3,
alongside IEC 61400-27-1:2015 §5.6.3.1. The CGMES asynchronous-machine class
is a generic rotor-flux model associated with `AsynchronousMachine`; for Type
1/2 use, the draft says to include rotor-flux transients and neglect stator
flux transients. IEC 61400-27-1 explicitly says it does not specify the
asynchronous generator model. The separate PSS/E WT1G1 saturation-curve and
initialization-shunt questions therefore do not define missing generic CGMES
equations. Corrected the plan and renewable-model research note to keep this
simulator-specific work out of the CGMES completion checklist. Type 1/2
solved-operating-point initialization, the Type 2 frequency host, and the
source-based `RrotPu` consumer remain open.

## 2026-10-29 — Synchronous equivalent-circuit CGMES importer association

Ran the focused EA880 regression for a complete round-rotor
`SynchronousMachineEquivalentCircuit` with zero Canay reactance. It verifies
the converted d/q synchronous, transient, and subtransient reactances, the
zero steady-state time constant, registration in `MultiCircuit.rms_models`,
and attachment to the matching physical generator. Result: `1 passed, 291
deselected`. The plan now records this association as verified; unsupported
Canay/circuit forms and incomplete required parameters remain explicitly
retained with diagnostics.

## 2026-10-29 — Exact CGMES governor speed-deadband boundaries

The shared intentional speed-deadband helper now expresses its strict pickup
and inclusive dropout thresholds with zero-tolerance heaviside conditions.
This prevents the symbolic comparison layer's general `1e-6` bias from moving
the `db1+eps` and `db1` boundaries. Focused GovHydro2 checks cover positive
and negative pickup/dropout equality plus values immediately beyond each
threshold: `1 passed, 291 deselected`. Retained-mode runtime trajectories for
all six users of the helper remain open. No RMS templates were changed.

## 2026-10-29 — GovHydro2 zero pilot, gate stops, and curve endpoints

Added a focused GovHydro2 equation check for the exact `tp=0` pilot bypass,
asymmetric `uo`/`uc` gate-rate saturation, and the supplied-curve extensions to
`(0,0)` and `(1,1)`. The test compares the seed-curve evaluator with the
explicit endpoint line equations and complements the existing composed
constant-power residual check. Focused edge check: 1 passed. Hysteresis/rate
transition trajectories and zero-time runtime trajectories remain open.

## 2026-10-29 — GovSteamEU composed residuals and ideal derivative

The GovSteamEU test's inline residual evaluator only gathered initial
assignments and omitted ordinary algebraic equations from composed bridge
blocks. As a result it could not resolve `MachineElectricalPowerPu` before the
governor's `gainChangeBase.y`, and it incorrectly reported unresolved initial
dependencies. The fixture now includes algebraic assignment equations and
seeds the composed nominal-frequency references at 1 pu. All eight composed
cases pass residual checks: normal and zero `tf`/`tw`, both `tdp` values, and
both positive and zero `tfp`. The zero-`tfp`, nonzero-`tdp` case verifies that
the derivative filter state is removed and a differentiated electrical-power
signal is present. Runtime convergence of that ideal-derivative branch remains
open.

## 2026-10-29 — Induction-machine source and boundary audit

Compared the shared fifth-order asynchronous-machine equations with the
archived induction-machine transient-stability paper (printed pp. 3–4).
Its Park-frame `E'`/`E''` derivatives, slip coupling, stator voltage equations,
mechanical torque balance, and injected P/Q signs agree with the unsaturated
CGMES adapter. The importer already maps live bus voltage to machine `Vd/Vq`,
returns stator current through the network boundary with machine/system MVA
scaling, uses the case frequency, and reuses rotor speed/torque in the
Type 1/2 drivetrain. This closes the equation-sign and electrical-boundary
review for the unsaturated fifth-order model. It does not establish WT1G1
saturation, its hidden reactive-shunt equilibrium, or initial machine states;
the official WT1G1 reference only publishes the four flux states and
parameter names. Those items remain open pending an equation-capable source.
The Type 2 `RrotPu` consumer and wind stator-frequency host are also open.

GovGAST3's plan row was corrected after checking the importer and its focused
fixture: solved-MW state seeding and composed residual assertions already cover
50/70/60 MW, nonzero `kac`, and five positive/zero-time lag reductions. Runtime
thermal/acceleration limit transitions remain open. A GovSteamEU residual
recheck did not resolve its initialized equation graph, including the
`GridFrequencyPu` host signal; its prior inventory claim of passing composed
residuals was withdrawn. Its zero-time equation reductions remain implemented,
but full residual and ideal-derivative timestep checks are still open.

## 2026-10-29 — Synchronous equivalent-circuit conversion evidence

Corrected the model inventory: `SynchronousMachineEquivalentCircuit` is a
concrete parameter-form record, not an abstract/data-only class. For complete
round-rotor data with zero Canay reactance, EA880 converts its circuit values
to the existing subtransient synchronous-machine equations. Import attaches
the converted template under the original RDF object's identity to its
generator and makes it available to the existing mechanical-load composition.
A focused importer regression checks the generator association, canonical RDF
template identity, converted d/q reactances, and `tc=0`; the paired async/sync
equivalent-circuit checks pass (`2 passed`). Incomplete, unsupported rotor, or
nonzero-Canay circuit forms remain parsed RDF data with a diagnostic because
the cited conversion equations do not cover them. Full machine/network
operating-point and excitation initialization remain separate open gates.

## 2026-10-29 — GovSteamFV4 valve-stop operating points

Extended the focused FV4 composition check to a zero-load point, a 50 MW point
at the control-valve upper stop, and a 92.36631016042782 MW point where both
control and intercept valves reach their upper stops. All three full composed
DAE residual checks pass; the zero-load
pressure integrator and valve initialize at their lower bounds, and both
high-load valve stops match the Figure 84 equilibrium without a
bound-infeasibility diagnostic. The IEC Figure 84 and Table 133 cross-check
also confirms `TAM`/`TCM` are opening/closing rate limits and `TY` is the servo
integrator time, matching the existing intercept-valve equation; no equation
change was needed. Other upper controller and actuator limit cases remain
open.

## 2026-10-29 — GovGAST3 lower-stop anti-windup and machine association

IEC 61970-302:2023-06 Figures 52/53 confirm the temperature summer is
`Tfe3 - 1` and `F1=(1-Kt)Kt`, with `Kt=DTC(1-KA)/TFEN`; the previous inversion
was wrong and remains reverted. The speed derivative, acceleration setpoint,
and temperature-integrator diagrams both have zero lower stops. The symbolic
Heaviside is zero at equality, so the former anti-windup product let negative
drives cross those stops. Both integrators now pass the raw drive above zero
and clamp negative drive at zero while retaining upward recovery. Focused
transient checks verify the droop-limited governor-integrator rate after a
0.99 pu speed input and the compressor-discharge lag rate after a fuel-control
step. Converted-machine checks at 50 MW with zero fuel feedback
and 70 MW with `kac=0.1` verify generator association, machine-nameplate MWBASE
fallback, power-reference and internal-state seeding, and zero initial
lower-stop states; both full composed DAE residual checks pass. A third 60 MW
case with `kac=0.05` and `ty=tac=tc=tsi=ttc=0` validates all five algebraic
zero-time reductions with a full residual check. These checks exposed
`Const(exhaust_gain)`, which nested the symbolic exhaust equation inside a
constant and prevented initial-state evaluation. Removing that wrapper lets
the lag memory resolve from the mapped parameters.
Composition checks also confirm both governor speed inputs are substituted by
the simplified machine's `omega` and `OmegaDerivativePu` signals; the
derivative signal therefore reaches the acceleration-reduction controller.

## 2026-10-29 — REGCA1 documented state order correction

PSS/E 35.2 Model Library section 17.3 lists REGCA1 states as converter lag
for `Ipcmd`, converter lag for `Iqcmd`, then the low-voltage voltage filter.
An earlier inspection recorded the two current memories in reverse order.
Reordered the native state, derivative, and equation lists, and changed PF
seeding and tests to follow the manual. The focused low-voltage and connected
chain checks pass.

## 2026-10-29 — ESAC6A direct 35.2 binding

The supplied PSS/E 35.2 Model Library sections 6.6/6.30 and the ESAC6A
diagram distinguish the original downstream lead-lag clip from AC6A's revised
output-tracking limiter. Bound all 23 source constants to the separate native
ESAC6A builder and connected the exciter to field current, terminal voltage,
stabilizer, and UEL paths. The full GENROU power-flow equilibrium check passes.
External OEL composition and release profiles 33/34 remain unreviewed.

## 2026-10-29 — REECA1 fault-flag threshold equality

PSS/E 35.2 Model Library section 18.2, Note 3, defines `voltage_dip=0` only
when `Vdip < Vt < Vup`; equality at either threshold remains a dip. The native
REECA1 voltage-support expression previously cleared the flag at equality
because its two strict heaviside branches both returned zero. It now expresses
the complement of the open healthy-voltage interval, and tests cover both exact
thresholds plus an interior healthy voltage. Focused REECA1 voltage-support,
current-limit and connected-chain checks pass.

## 2026-10-29 — GovGAST1 zero-time gain branch source correction

Compared the zero-lag branch with the archived PowerWorld GAST_GE block diagram
and IEC 61970-457:2021 parameter description. The generic diagram labels the
input transfer path `KA * (1+s*T4)/(1+s*T5)`. A subsequent check of the
canonical CGMES EA parameter note found a more specific rule: when `T5=0`, the
entire gain and lead-lag block is bypassed. The earlier inference to retain
`KA` for that reduction was incorrect and has been reverted. The plan now
records the canonical exception. `eps` stays approximate because no exact
hysteresis threshold transition is specified in the available notes. Python
compilation and `git diff --check` passed; tests were not run.

## 2026-10-29 — CGMES equation-shell and signal-source audit

Recounted the live CGMES model catalog and implementation inventory. The model
directory has no builder marked `equations pending`, and its only equation-model
TODOs are the IEEE UEL2 `Vf`/`Vfb` inputs and the singular `P/V**k1` expression
at zero filtered voltage. IEEE 421.5-2005 §10.2 says `Vf` is a regulator
stabilizing signal and that `Vfb` supports a chosen non-windup implementation;
it does not make either signal a universal PSS/exciter port. The canonical
CGMES class declares no associations for them, so they remain explicit host
inputs. Annex E likewise defines non-windup limiting alternatives but no
zero-voltage continuation for the UEL2 table input. No signal or limiting
behavior was inferred.

The per-model plan was corrected to record the empty-shell audit as a role
classification result rather than an implementation queue. `DiscExcContIEEEDEC2A`
is marked complete in the sourced equation/mapping/composition queue; its
discrete trigger and freeze threshold remain host inputs, and residual/transient
validation remains open. The active wind plan now records the IEC Figure 40
phase-estimator source, the `dfimax` `f_n/s` unit, and the matched same-bus
remote-frequency route for Type 2. The equation source review used IEEE Std
421.5-2005 §10.2/Fig.10-3 and Annex E; see the existing IEEE entry in the
CGMES implementation-plan source register. No model equations or canonical RDF
classes changed in this audit.

## 2026-10-29 — CGMES generic nonlinear load adaptive equations

Implemented the separate `loadAdaptive` active/reactive equations shown in
local CGMES EA1446, rather than leaving the canonical selector as a data shell
or aliasing it to exponential recovery. Both equation modes now use
`V/V0`; conversion supplies solved bus `Vm0`, while the associated physical
load and existing solver continue to supply `P0/Q0`. Positive recovery times
use separate state equations, and zero-time channels reduce to the stated
steady target. Updated the model plan. Python compilation and `git diff --check`
passed; tests were not run.

## 2026-10-29 — GovSteamFV3 fast-valving initiation input

Local CGMES EA notes define `ta/tb/tc` relative to fast-valving initiation,
while canonical `GovSteamFV3` has no `ti` property. Updated its equation block
to expose `FastValvingStartTimeSec` as a host input (default zero) and evaluate
the close/reopen schedule from elapsed time. This preserves the generated RDF
schema and makes event timing explicit for the runtime host. The converter has
no RDF association that can provide a nonzero event time. Updated the model
implementation plan; Python compilation and `git diff --check` passed, with no
tests run.

## 2026-10-29 — PTIST stabilizer tap-table equations

Reviewed IEC 61970-302:2023-06 Figures 150/151 and the archived PSS/E 35.2
Model Library §3.16. Both IEC figures carry the same 13-bin tap-selection
table. Added one shared CGMES symbolic expression and wired it into `PssPTIST1`
and `PssPTIST3`. Its values are the published tap ratios converted to
corrections around unity for the diagrams' `1 + tap` summing node. Corrected
`PssPTIST3` switch behavior: analog mode emits the limited signal; digital mode
multiplies terminal voltage by the selected ratio. Both tap-table host inputs
are now eliminated. Periodic sample delays remain unavailable in the RMS
runtime; `PssPTIST3` sampled averaging and limit-count stages are now implemented.
Additionally wired the canonical `PssPTIST3.pmin` output gate: the archived
PSS/E 35.2 Model Library §3.16 defines it on generator MBASE and forces zero
stabilizer correction below threshold. No tests were run.

## 2026-10-29 — Type 2 model source audit (IEC 61400-1/-2)

Reviewed the newly archived IEC 61400-1 and IEC 61400-2 documents against the
open Type 2 wiring. These design requirements do not provide the dynamic
equations or parameter-base definition needed to convert
`WindContRotorRIEC.RrotPu` into the RMS WT2G1 core's normalized resistance
fraction. The existing component research also records unsupported nonzero
saturation and an initialization-only reactive shunt, so connecting it now
would make a plausible but unsubstantiated machine. Updated the implementation
plan to preserve this boundary and the exact next evidence needed. No CGMES or
RMS code was changed and no tests were run.

The source inventory also contains the PowerWorld Type 2 overview: it
distinguishes WT2G1 `R_Rot_Max` as total rotor resistance from WT2E1's
`Rotrv_min`/`Rotrv_max` external-resistance range. This confirms that names
alone are insufficient to map the CGMES controller's `rmin`/`rmax` into the
WT2G1 core; their base and whether they include internal rotor resistance must
be read from the IEC 61400-27 parameter definition before conversion. The
reference is implementation-specific and is supporting evidence only, not a
replacement for that definition.

## 2026-10-29 — Type 2 resistance output integration review

Inspected the available WT2G1 unsaturated electrical core and the canonical
CGMES asynchronous-machine parameter forms. IEC 61970-302 §5.3.5.3 supports a
single-cage interpretation only when `xpp = xp`; the time-constant CGMES class
otherwise carries no direct rotor-resistance parameter. The RMS WT2G1 core
uses different equipment/equivalent-circuit settings, and its resistance input
is a normalized fraction while `WindContRotorRIEC.RrotPu` is bounded in the IEC
resistance base. The conversion is not yet demonstrated to preserve bases or
operating point, so I did not connect the two by name. Added an in-template TODO
at the open `RrotPu` output explaining that IEC 61400-27-1 leaves the generator
equation external. The CGMES implementation plan already records this as open.
No RMS template was edited; no tests were run.

## 2026-10-29 — Type 2 asynchronous-machine equation boundary

Cross-checked the open Type 2 rotor-resistance connection against the archived
IEC 61400-27-1:2020 sample and the supplied IEC 61970-302:2023-06 draft. IEC
61400-27-1:2020 §7.4.1 explicitly leaves the asynchronous-generator equations
to IEC 61970-301/-302 or the simulator. IEC 61970-302 Figure 34 defines the
asynchronous-generator signal boundary, Figure 37 defines its common mechanical
equation, and §5.3.5.3 states that equal transient/subtransient reactances mean
a single equivalent rotor winding. The IEC documents therefore establish the
composition contract and single-cage selector, but do not derive a dynamic
external-resistance electrical equation. The archived NREL 2011 report contains
third- and fifth-order induction-machine equations and a separate external
rotor-resistance equivalent circuit; it is a candidate equation source for a
CGMES-owned single-cage realization, subject to parameter/base mapping review.
Updated the plan and renewable notes to state the remaining `RrotPu` consumer
gap without treating the Type 2 composite class as an equation block. No RMS
template was edited; no tests were run.

## 2026-10-29 — Type 1/2 machine/drivetrain status reconciliation

Reconciled the implementation plan with the current CGMES conversion: Type 1b/2
now share the associated induction machine's speed state, route drivetrain shaft
torque into the machine mechanical input, and return electromagnetic torque
times speed to drivetrain air-gap power with rated-MVA to turbine-active-power
base conversion. Type 2 machine active power also feeds `WindContRotorRIEC`'s
power measurement. Corrected the importer diagnostic and inventory to record
the remaining gaps: network terminal-voltage/current injection, system
frequency, Type 2 rotor-resistance command consumption, and solved operating-
point initialization. The supplied IEC 61400-1/-2 design standards do not
resolve those grid-dynamic equations. `git diff --check` passed; no tests were
run. No RMS template was edited.

## 2026-10-29 — Type 1/2 induction-machine network and protection boundary

Connected Type 1/2 machine `Vd/Vq` to bus `Vm/Va` using the induction machine's
synchronous reference frame, and mapped its d/q stator currents to the phasor
solver's system-base `Ir/Ii` inputs using machine MVA divided by system MVA.
When the associated Figure 39 protection model is present, `FOCB` gates both
the stator voltage and injected current, and `UwtPu` follows bus voltage. The
network/protection bridge currently requires a valid positive machine/system
base as a whole; without it, the machine graph remains attached but these
boundary signals remain open. The IEC 61400-1/-2 design standards do not
resolve that base or the remaining rotor-resistance law. Updated the plan and
conversion diagnostic. Python compilation and `git diff --check` passed; tests
were not run. No RMS template was edited.

## 2026-10-29 — Type 3 plant reference to pitch control

Completed the single-turbine Figure 40 reference path through the Type 3 pitch
controller. `TurbineActivePowerReferencePu` now feeds both
`WindContPType3IEC.PwtRefPu` and `WindContPitchAngleIEC.PwtRefPu`, matching the
Figure 29 cross-coupling input. The composer requires the pitch port only when
the pitch component is present. Updated the model inventory and plan.

## 2026-10-29 — CGMES Q-controller zero-time freeze

Replaced both algebraic bypasses in `WindContQIEC` with the accepted-step
sample-and-hold specified by IEC 61400-27-1:2015 Figure G.6. When `FreezePu`
is raised, each zero-time P/U filter resamples its previous output; otherwise
it samples its input. Positive-time filters continue to freeze their continuous
state. The canonical RDF still has no `FreezePu` driver association, so Type 3
and Type 4 graphs retain that explicit host port. The inventory now records the
equation path as implemented. `py_compile` and `git diff --check` passed; tests
were not run.

## 2026-10-29 — Type 4 plant active-power reference wiring

Connected the IEC Figure 40 `WindPlantFreqPcontrolIEC` to single-turbine
Type 3B and Type 4A/4B composites. Generator `PagPu` now feeds plant active-power
measurement, and the plant controller's rate-limited turbine reference feeds
the turbine controller's `PwtRefPu`. Plant/turbine order outputs remain
available on the composite. Frequency deviation and operator plant reference
remain explicit host inputs; multi-turbine dispatch is not inferred. Updated
the model inventory and execution plan. Static syntax and diff checks are
recorded for this change; no tests were run.

## 2026-10-29 — IEC 61400 design-source review

Reviewed the supplied IEC 61400-1:2005+AMD1:2010 and IEC 61400-2:2013 PDFs
against the open CGMES wind-model work. Both are catalogued in `SOURCES.md`
and staged in git. They provide turbine design, safety, turbulence, and
design-load context, but do not specify IEC 61400-27-1 grid-dynamics equations
or close the remaining wind electrical-machine and host-reference bindings.
The CGMES implementation plan and model inventory now record this scope so
these standards are not used to infer dynamic behavior. No code or equation
templates changed in this source-review step.

## 2026-10-29 — IEC design-load scope cross-check

Rechecked both archived PDFs directly: IEC 61400-1 clause 1 defines engineering
integrity and turbine subsystem design; IEC 61400-2 clause 1 defines small-
turbine safety, and clause 7.5/Table 4 lists aeroelastic design-load simulation
cases. These constrain design verification scenarios and protection context but
do not specify CGMES/IEC 61400-27-1 electrical RMS block equations. Cross-linked
that distinction in the CGMES implementation plan and renewable-model research
note. No equations or code changed; PDFs and the existing hash records were
unchanged.

## 2026-10-29 — Wind protection ROCOF limiter

Verified Figure 40's order from the IEC diagram: cycle-average angle, take the
wrapped derivative, normalize by `2*pi*f_n`, rate-limit the per-unit frequency
estimate at `±dfimax`, moving-average over `tfma`, then add system frequency.
Changed `WrappedDerivativeLogic` to allow an unbounded estimate while preserving
its existing bounded behavior and serialization for other callers. The
WindProtectionIEC phase path now composes that estimate with the existing
accepted-step gradient limiter and moving average. Its absent-parameter default
converts IEC's recommended 5 Hz/s to the `f_n/s` base; explicit RDF `dfimax`
values remain unchanged. Updated the CGMES inventory and source note. Python
compilation and diff checks pass; no broad tests were run.

Use IEC 61400-27-1 and IEC 61970-302 for CGMES dynamic component equations and
associations; the two design-requirements PDFs remain context for turbine design
and load scenarios only.

## 2026-10-29 — Wind frequency-measurement host requirement

IEC 61400-27-1:2015 Figure 40 is the equation source for the `WindProtectionIEC`
frequency measurement module; the previously cited IEC 61400-1/-2 design
documents do not define it. Figure 40 applies a one-nominal-cycle moving average
to terminal-voltage amplitude and angle, limits the phase-angle derivative to
`±dfimax`, averages the selected frequency estimate over `tfma`, and adds the
global system frequency. `mzc=true` selects the zero-crossing measurement path;
otherwise the phase-angle path is used. The canonical RDF parameters provide
the settings and model association, but not a terminal-voltage waveform input.
The phase-angle branch may use a continuous bus-angle signal; the zero-crossing
branch requires waveform samples. The former has since been wired to the live
RMS `Va` reference, with wrapped phase differentiation, `dfimax` limiting,
frequency normalization, and the `tfma` moving average. `mzc=true` still takes
an explicit `FwtPu` host input; do not synthesize waveform zero crossings from
`Va`/`Vm`. The `dfimax` unit interpretation needs confirmation against a
complete normative copy before claiming strict edition conformance.

## 2026-10-29 — Type 1/2 induction-machine network boundary

Traced the Type 1/2 composite against the shared RMS induction realization and
the DAE bus-input aliasing path. The machine equations use `VdPu`/`VqPu` and
produce d/q stator currents, while the host path does not rotate bus phasors or
consume those currents as generator network injection. Added a turbine-level
boundary that transforms bus phasors into the induction synchronous frame and
rotates/scales its stator current into system-base `Ir/Ii`. The inherited
Figure 39 protection signal now follows bus voltage and gates stator voltage
and network current. This boundary currently requires valid machine/system MVA
bases; missing bases are diagnosed and leave these signals open. The Type 2
`RrotPu` association remains unresolved because the existing machine model has
no sourced matching external-resistance bounds. Updated the active plan. Python
compilation and `git diff --check` passed; tests were not run and no RMS
template was edited.

## 2026-10-29 — Standalone asynchronous-generator network boundary

Extended the same sourced d/q-to-phasor boundary to standalone asynchronous-
machine generator dynamics, rather than requiring a Type 1/2 wind
composite to own the machine. The importer now transforms bus `Vm/Va` into
machine `Vd/Vq`, scales the machine stator current by machine MVA/system MVA,
exposes generator `Ir/Ii`, and assigns the equation template to the physical
Generator when the required machine and system bases are valid. Missing or
invalid bases leave the parsed machine template retained and emit a diagnostic.
CGMES motor records also use this bridge: the equipment importer represents
them as negative-power Generator devices, while the induction template's motor
role reverses its power/torque reporting around the shared stator currents.
Solved-state initialization still needs work. Updated the implementation plan. Python
compilation and `git diff --check` passed; tests were not run and no RMS template
was edited.

Audited the current sign against the phasor solver initialization: at unity bus
angle, `Ir=-Iq_machine`, `Ii=Id_machine` yields its generator convention
`Ir=P/V`, `Ii=-Q/V`. Relaxed standalone current scaling to use equipment
`ratedS` alone because rated power factor is not needed for current-base
conversion. Python compilation and `git diff --check` passed; tests were not run.

## 2026-10-29 — Asynchronous-motor MechLoad1 association

Followed the canonical `AsynchronousMachineDynamics.MechanicalLoadDynamics`
association for negative-power asynchronous machines. The importer now
composes its sourced `MechLoad1` curve with the induction motor: machine speed
drives the shaft-load curve, and the curve's system-base mechanical power is
divided by speed and converted to machine-base torque at `TLoad0Pu`. The
physical motor's Generator device owns the composite. This does not alter the
canonical RDF model or any RMS template. Python compilation and
`git diff --check` passed; no tests were run. Composed DAE initialization and
transient checks remain open.

## 2026-10-29 — Asynchronous-motor operating-point seed

Added solved-state initialization for standalone CGMES asynchronous motors and
their associated `MechLoad1` curve. The fifth-order machine equations now solve
in motor sign convention against imported terminal voltage and P/Q, then seed
fluxes, currents, speed, and electromagnetic torque. For an associated
`MechLoad1`, the machine torque input stays connected; a model-local nominal
power event sets the curve coefficient so its unchanged RDF coefficient curve
supplies the solved damping-adjusted motor torque at slip speed. Motors without that
association receive a seeded torque input. Existing generator initialization
remains limited to uncomposed machines. Python compilation and whitespace
checks passed; no tests were run. Composed DAE residual and transient
verification remain open.

## 2026-10-29 — Asynchronous-machine governor shaft-power initialization

Enabled the canonical asynchronous-machine/governor composition for standalone
generators with an imported operating point. After the fifth-order induction
solver seeds machine speed and mechanical torque, the importer computes shaft
MW as `TmPu * OmegaPu * ratedS` and reruns the existing governor operating-point
initializer with that loss-adjusted power. `GovGAST`, `GovHydro1`, and
`GovSteam1` then compose through the existing live-speed power-to-torque bridge.
The zero-power path remains supported, while missing or invalid machine state,
ambiguous device association, and motor-sign operation do not compose. Python
compilation and whitespace checks passed; composed nonzero-P/Q DAE residual and
transient verification remain open.

Extended that association dispatch to `GovGAST1`, `GovGAST2`, `GovHydro2`,
`GovSteam0`, `GovSteamIEEE1`, `GovSteam2`, `GovSteamFV2`, `GovSteamFV3`,
`GovSteamSGO`, `GovHydroIEEE0`, and `GovHydroIEEE2` after inspecting their
runtime ports. These expose only shaft speed/reference inputs and mechanical
power outputs, so the shared initializer can seed them from machine shaft MW
and the existing live-speed bridge connects their output without leaving
electrical-power signals open. Runtime inspection confirmed that all fourteen
supported builders seed each remaining reference input locally. Models with
electrical-power, speed-derivative, or other external ports remain outside this
composition path. Python compilation and whitespace checks passed; composed
residual and transient verification remain open.

## 2026-10-29 — Type 1/2 inventory reconciliation

Reconciled the implementation plan's earlier Type 1/2 status with the
current importer: stator voltage/current now map to the phasor network,
Figure 39 protection gates the boundary, and associated motor `MechLoad1`
power drives machine torque. Removed the stale statement that the turbine
graph lacks asynchronous electrical equations. The remaining listed wind gaps
are host frequency/reference signals, Type 2 rotor-resistance consumption, and
operating-point initialization.

## 2026-10-29 — Type 4A Type 3A current-boundary verification

Added a canonical CGMES 3.0 Type 4A fixture selecting the inherited
`WindGenType3aIEC` alternative, with its associated Type 4A power controller,
Figure 36 current limiter curves, PLL frame, and `PowerElectronicsConnection`.
The focused check confirms the composite is assigned to the physical
generator, exposes system-base `Ir/Ii`, and retains `IqCmdPu` as a host input
when no reactive-current controller is associated. An initial full-residual
attempt correctly exposed that open host command; the test now verifies the
boundary and host port directly instead of treating the incomplete fixture as
a closed operating point. This supplements the existing 2.4.15 Type 3A
equipment association test. Focused check: 1 passed. No RMS template changed.

## 2026-10-29 — Type 4A Type 3A Q-current composition

Extended that fixture with the canonical `WindContQIEC` and required
`WindContQLimIEC` association. With both available, the Type 4A composite
consumes `WindGenType3aIEC.IqCmdPu` and preserves Figure 35 `FreezePu` as an
explicit host input because CGMES provides no driver association. The valid
fixture exposed a `bool_expr`/`boolexpr` keyword mismatch in the Figure 35
UVRT timer's `pickup_dropoff` call; corrected it to match the shared helper.
Focused Type 4A/Type 3A composition check: 1 passed. The earlier host-port
note above remains applicable when no Q controller is associated.

## 2026-10-29 — Type 1/2 pitch-power measurement wiring

Connected IEC Figure 28 `WindPitchContPowerIEC.UwtPu` to the live terminal-bus
voltage in the Type 1B/2 composite, and replaced `PinitPu` with a fixed
algebraic signal seeded from the controller template's solved load-flow active
power. This keeps initial power fixed for the controller's UVRT selection while
terminal voltage tracks the network. Both bindings are enabled when the
induction machine/system MVA boundary is available. Updated the model inventory
and renewable research notes. Python compilation and `git diff --check` passed;
tests were not run.

## 2026-10-29 — IEC rotor-resistance bases verified

Checked IEC 61400-27-1:2015 Table 18 against the open `WindContRotorRIEC`
conversion. The standard defines `rmin` and `rmax` in `Zbase`, `Kprr` in
`Zbase/Sbase`, `Kirr` in `Zbase/Sbase/s`, and `prr(Δω)` in
`Sbase/Ωbase`; Figure 30 outputs `rrot`, an absolute rotor resistance. The
existing WT2G1 core's `RotorResistanceFraction` is a normalized fraction
between machine resistance bounds, so it cannot consume `RrotPu` directly.
No CGMES Type 2 machine parameter currently supplies the matching external
rotor-resistance bounds to convert the standard output into that fraction.
Updated the wind-model plan to preserve the standard bases and to require a
sourced machine consumer before making this connection. Sources: [IEC
61400-27-1:2015 full-text preview](https://previewnorm.com/iec/IEC%2061400-27-1-2015%20PDF.pdf), Table 18 and Figure 30; see also the archived source index. No model or RMS equation changed.

## 2026-10-29 — CGMES LoadMotor frequency base

The CGMES asynchronous-machine generator adapter already used circuit `fBase`,
but the same shared induction equations behind `LoadMotor` retained the 50 Hz
default. Added an explicit nominal-frequency argument to the LoadMotor adapter
and passed `veragrid_model.fBase` from import conversion. The focused frequency
checks passed for both induction adapters: **2 passed, 269 deselected**. Python
compilation and whitespace checks passed. No RMS template was changed. Motor
allocation across aggregate load, capacitor initialization, and UV breaker
events remain open.

## 2026-10-29 — asynchronous equivalent-circuit conversion

Implemented the local EA912 conversion from `AsynchronousMachineEquivalentCircuit`
into the existing fifth-order time-constant induction equations. The importer
uses circuit frequency and maps `statorResistance`, `inertia`, and `damping`; it
retains the canonical equivalent-circuit RDF object and does not add a standalone
model class. Invalid or incomplete conversion inputs leave the source record
without an under-specified runtime template. A focused 60 Hz integration check
passed for the five derived values and generator association. The focused
induction-frequency selection passed **3 tests, 269 deselected**; Python
compilation passed. RMS templates were not changed. Saturation behavior and
wind drivetrain torque/base coupling remain open.

## 2026-10-29 — AVR1/AVR2 moving regulator bounds

Replaced static output clipping in ExcAVR1 and ExcAVR2 with the diagram's
lead-lag memory realization. The regulator memory now has the dynamic bounds
`VRMN/VRMX - KA*EV*(TB/TA)` with anti-windup; `TA=TB=0` reduces to the bounded
algebraic gain. Focused equation/RDF and zero-time checks passed: **2 passed,
270 deselected**. Python compilation passed. The detailed machine-association
checks still fail for AVR1 and AVR2; the AVR3 association check fails on the
same fixture path, so that composition issue remains open and is not counted as
verified here. No RMS template files changed.

## 2026-10-21 — priority restart

Baseline: 55 reviewed DYR bindings and 122 native catalogue entries. The previous
batch passed 1,839 broad regression tests plus two separate field-stop checks.
Those results do not validate this batch.

## Completed implementation

The first research batch reached **60/445** bindings and **124 native entries**.

- PSS2A/PSS2B: replaced the fixed generated realization with a typed shared
  ramp-tracking kernel; M/N allocate the actual denominator memories. Reviewed
  six-ICON/17-or-23-CON parsing, selected measurement connections, optional zero
  stages, raw input/output clipping and steady initialization. Existing three-port
  catalogue interfaces remain available; the import adapter selects two inputs.
- IEEEG1: replaced the generated realization with explicit speed compensation,
  valve rate/position stops, four steam stages and separate shaft outputs.
  Character header IDs preserve leading zeros. Import supports single-shaft
  records; unreviewed cross-compound operation inhibits both named machines.
- IEEEG1D: added a native asymmetric-deadband variant and reviewed the direct 35
  layout, including turbine-rating conversion. Older wrappers remain pending.
- LCFB1: added a native measured-power/frequency-biased outer load controller and
  connected it to a single-shaft IEEEG1 assembly. Electrical-power setpoint and
  mechanical valve reference are separate; nonunit stage fractions are handled
  explicitly. Power-disabled operation and other governor hosts remain pending.
- Added independent frequency-response, structural, limit/recovery, initialization,
  versioned parsing, connected assembly and persistence checks.

## Research archive

Downloaded 21 public specifications/reports/papers. SOURCES.md pins their URLs,
bytes, SHA-256 and retrieval timestamps. PRIORITIES.md ranks model families by
engineering impact. RENEWABLES.md, GOVERNORS.md and STABILIZERS.md record equations,
release boundaries and unresolved questions. No third-party implementation code
has been copied into native models.

## Validation evidence

- Multistage steam governor native tests: 40 passed.
- Steam-governor import/version checks: 32 passed.
- Load-controller, selected source conversion, catalogue and persistence checks:
  101 passed, 636 deselected. This is a focused selection, not the full suite.
- Broad RMS/PSSe/catalogue/symbolic regression: **2,105 passed in 319.17 s**.
  Command: `.venv/bin/python -m pytest -q src/tests/RMS
  src/tests/FileFormats/PSSe
  src/tests/DynamicCatalog/test_international_standards_catalog.py
  src/tests/Base/test_symbolic.py --tb=short` (one shell command).
- Two additional load-to-governor perturbation checks: **2 passed, 619 deselected**.
  Command: `.venv/bin/python -m pytest -q
  src/tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py
  -k outer_load_correction --tb=short` (one shell command).
- Final focused rerun after test type annotations: **10 passed, 611 deselected**
  (`outer_load_correction or ramp_tracking_stabilizer_versioned_binding`).
- Archive checks: all 21 PDFs have valid PDF headers, matching documented bytes
  and SHA-256 hashes, and readable page counts through `pdfinfo`. All local links
  in the research Markdown resolve. Explicit binding registry count checked: 60.
- `git diff --check` and `git diff --cached --check` passed. New files staged;
  no commit created. Unrelated workspace files were excluded.

No source-simulator runtime comparison is available. Independent equations and
native tests establish implementation evidence, not vendor runtime equivalence.

## End-of-first-batch backlog (updated by continuation below)

Renewable REGC/REEC/REPC chains require a genuine converter/network host and a
review of moving LVPL limits and algebraic high-voltage management. Accel is a
network iteration aid, not an RMS time constant. GGOV1 requires replacement of
several existing control paths before a source binding is defensible; see
GOVERNORS.md. Remaining inventory: 385 identifiers, with scope restrictions on
some reviewed bindings as documented in the IO coverage table.


## 2026-10-21 — tracked fuel-governor continuation

Current coverage: **62/445 reviewed bindings**, **125 native catalogue entries**;
383 source identifiers remain pending. GGOV1 is a replacement of an existing
native implementation; GGOV1D is one new native catalogue entry.

Completed:

- Replaced the flawed GGOV1 helper with explicit typed physical settings and
  structural droop/fuel enums. Removed the unused duplicate helper.
- Implemented selected-command tracking, PID speed control, supervisory power
  reset, temperature/fuel measurement, turbine response, both signs of Dm,
  separate valve rate/travel stops and rate limits on the total load PI output.
- Added the asymmetric shaft-speed deadband variant and native/editor registry.
- Added explicit signed-ICON schema fields and direct-35 GGOV1D override without
  relaxing unrelated integer headers or aliasing legacy user-model records.
- Connected electrical measurements, mechanical operating point, power setpoint
  and turbine/machine/system base conversions. Unsupported delay, acceleration
  and degenerate load settings reject the entire assembly.
- Archived the public model-reference HTML alongside 21 existing PDFs. New
  GGOV1.md records the equation derivation, interfaces, provenance and limitations.

Checks so far: **244 passed, 771 deselected** in focused native/import/parser/
catalogue/persistence checks. Command: `.venv/bin/python -m pytest -q
src/tests/RMS/test_native_tracked_fuel_governor.py
src/tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py
src/tests/FileFormats/PSSe/test_psse_versioned_auxiliary.py
src/tests/DynamicCatalog/test_international_standards_catalog.py
src/tests/RMS/test_native_control_persistence.py
-k 'fuel or deadbands or native_control_graph or catalog' --tb=short`
(one shell command).

Broad regression: **2,294 passed in 390.57 seconds**. Command:
`.venv/bin/python -m pytest -q src/tests/RMS src/tests/FileFormats/PSSe
src/tests/DynamicCatalog/test_international_standards_catalog.py
src/tests/Base/test_symbolic.py --tb=short` (one shell command).

Archive validation confirmed 21 readable PDFs and one HTML source snapshot,
matching recorded hashes/bytes and resolved local Markdown links. The HTML
artifact has local Git attributes disabling text conversion, and its staged hash
matches the exact downloaded bytes. Both working and staged whitespace checks
passed. All new files are staged; no commit was created.

Remaining model-specific work: source acceleration override, nonzero delay,
zero/degenerate source load gains, changing the fixed load cap during simulation,
older GGOV1DU wrappers and source-runtime comparisons. This is restricted reviewed
coverage, not a claim that every valid GGOV1 record can already be activated.


## 2026-10-21 — release-owned legacy wrapper contracts

Current coverage: **65/445 reviewed source identifiers**, **125 native entries**;
380 pending. This batch adds source bindings, not duplicate physical templates.

- Added exact 33.10 calling/allocation contracts for GGOV1DU, IEEEG1SDU and
  IEEEG3DU, with named ICON/CON payloads and explicit one/two-character IDs.
- Kept version 34/35/36 wrapper activation unreviewed; direct modern models
  retain their existing release-specific schemas. Original USRMDL keywords,
  subroutine names, allocation headers and source tokens are preserved.
- Connected all three to their existing physical kernels with explicit power
  bases. No native device/provenance properties were introduced.
- Corrected IC=11 LP bus/unit parsing and unsupported shared-governor inhibition.
  Leading zeros and named buses resolve to exact unit identities. Independent
  units at the same buses remain active; invalid late constants do not hide a
  valid parsed shared-machine reference.
- Documented inconsistent older diagrams/DBL text and the selected interpretation
  in LEGACY_WRAPPERS.md. Downloaded the primary PowerWorld legacy-import release
  note. An ERPC PDF retrieval failed with HTTP 403 and is recorded without a fake
  PDF artifact.

Initial new-module checks: 48 passed before adding cross-compound/identity cases.
The full PSSe suite then passed **1,071 tests in 85.31 seconds**. After the final
reviewed-machine-ID width check and readability cleanup, the complete PSSe suite
passed **1,078 tests in 81.79 seconds**. Command: `.venv/bin/python -m pytest -q
src/tests/FileFormats/PSSe --tb=short` (one shell command). Native physical equations did not change
in this batch; the prior 2,294-test broad regression remains historical evidence.


Archive checks confirm 21 readable PDFs and two HTML snapshots with recorded
hashes/bytes and resolved local research links. The newly archived HTML retains
its exact bytes in Git. The explicit binding registry has 65 identifiers. New
files are staged; no commit was created. Working/staged whitespace checks passed.


## 2026-10-21 — whole deadband-governor family

Current coverage: **73/445 reviewed source bindings**, **129 native catalogue
entries**, 372 pending. Added four native family entries and eight explicit
source bindings: GASTD/GASTDU, IEESGOD/IEESGODU, HYGOVD/HYGOVDU and TGOV1D/TGOV1DU.

Replaced the incorrect HYGOV helper with the documented filtered PI governor and
nonlinear water column. Total desired-gate velocity/travel limits precede the
gate servo. Reference units, raw-speed damping and base conversions are explicit.
A common physical deadband stage preserves exact zero-band Jacobians. Source
header typos and the TGOV1D base-footnote inconsistency are recorded in the new
family research note. Four public reference pages were downloaded and hashed.

Created an executable coverage ledger for **all 445** distinct main/legacy
identifiers. It separates native-catalogue availability, reviewed source binding
and actual parser-profile layouts. All pending identifiers remain visible;
native existence and schema-only coverage do not count as reviewed import.

Checks: 40 independent native checks passed; 222 focused family/import/persistence/
catalogue checks passed. An initial existing regression selection passed 272
checks. Broad RMS/PSSe/catalogue/symbolic regression passed: **2,491 tests in 336.00 s**. Native HYGOV
reference units changed to match the physical speed/load reference; previously
saved declarative graphs are not rewritten.

## 2026-10-21 — PID rotating and compound-source excitation

Coverage reached **76/445 bindings** with **132 native catalogue entries**.
Added ESAC8B, EXST2A and ESST2A. Corrected EXST2 from multiplicative to additive
bridge forcing after reading the 33.10 figure and explicit PAGV2 35.2 section
17.5.13 distinction. The shared physical builder now selects an explicit coupling
enum, and the gated variant connects its pre-regulator minimum-excitation input
without folding it into an additive stabilizer bias.

ESAC8B has explicit parallel PID, integral windup behind the limited amplifier,
quadratic field losses and a nonnegative field stop. Proportional-only and
permitted zero-time stages have exact initializers/equations. Source zero KE or
VRMAX calibration is rejected pending an established model-specific rule.
Compound-source KI=0 with nonzero KP also requests unreviewed calibration and
now blocks activation; the documented KP=KI=0 unit supply remains supported.

Focused native/import/catalogue/persistence checks passed **211 tests**.
Separate stabilizer/minimum-excitation connection checks passed **6 tests**.
An initial connection fixture had six values for a five-CON stabilizer; the
fixture was corrected before those successful connection checks. The broad regression passed **2,596 tests in 384.52 s** before the subsequent
static-feedback/limited-PI additions. Four additional public reference pages were
archived with exact hashes, plus the next static-feedback reference; all 32
source payloads (21 PDFs, 11 HTML snapshots) pass hash/size/PDF-readability checks.
No source-simulator runtime equivalence is claimed.


## 2026-10-21 — static feedback and release-specific parallel PI excitation

Coverage is **78/445 source bindings**, **133 native catalogue entries**,
367 pending. Added BBSEX1 binding and replaced its earlier generated native
builder with explicit bounded feedback, both supplementary routes, actual
terminal-voltage field capability and correct frozen auxiliary initialization.
Fresh native port order changed and is documented in EXCITERS.md; old saved
graphs are not rewritten. Added a distinct native BUDCZT model and per-release
source schemas; the supplied 33/35 TA/TE ordering disagreement is explicit,
profile 34 remains unsupported for this model, and 36 inherits 35 provisionally.

Focused native/source/persistence/catalogue checks passed **188 tests**, including
independent transfer functions, zero-time stages, separate limiter recovery,
nonzero auxiliary bias, actual-machine equilibrium and explicit source time
identity checks. An initial duplicate catalogue registration was removed before
these successful checks; BBSEX1 was already a native catalogue identifier.
The ledger now records ordered field names, not just equal CON/ICON counts.

Downloaded the 186-page primary NEPLAN exciter guide and archived the static
feedback simulator reference. The guide independently corroborates the two
physical topologies; a differing public static-feedback diagram is explicitly
identified and not silently substituted. The archive now has 22 PDFs and 11 HTML
snapshots. No source-simulator runtime or native-export comparison was performed.


## 2026-10-21 — cascaded/PID hydraulic families and narrower verification

Added HYGOV2/HYGOV2D/HYGOV2DU and PIDGOV/PIDGOVD/PIDGOVDU: coverage is now
**84/445 bindings**, **137 native catalogue entries**, 361 pending. Separate
physical kernels retain distinct PI/PID loops, droop-feedback placement,
linear water dynamics, gate motion and curve-based turbine behavior. Legacy
calling/allocation contracts and direct deadband feedback ICONs remain explicit.
The PID curve endpoint convention and lack of runtime confirmation are recorded
in HYDRAULIC_GOVERNORS.md, alongside source/version/base restrictions.

The prior full regression passed **2,681 tests in 373.09 s** before this batch.
Cascaded-hydro focused checks passed **168 tests in 6.98 s**. Hydraulic-PID new
family checks passed 58 tests initially; four assertions used a nonexistent
header-property spelling. Correcting the fixture produced **12 passing targeted
contract checks**, with the already-passing native/import cases retained.

The user explicitly requested stopping full-suite runs for each model and
increasing implementation throughput. No broad regression was launched for
these additions; future per-family verification stays focused. Added the
99-page NEPLAN turbine-governor and 41-page stabilizer guides, plus two public
hydraulic family reference pages, to the exact-byte source archive.


## 2026-10-21 — four-phase/quadratic stabilizers and terminal-fed excitation

Added PSS2C, PSS3B and ESST1A source bindings: **87/445 reviewed identifiers**,
**138 native catalogue entries**, 358 pending. Replaced the generated PSS2C and
PSS3B native builders with explicit shared ramp/polynomial realizations; removed
about 1,400 generated lines. Current fresh-construction port contracts and
hysteresis/measurement restrictions are documented in STABILIZERS.md.

ESST1A preserves all six UEL/stabilizer insertion combinations, dual phase
compensation, delivered-field feedback, current limiting and terminal-fed
capability. Initialization uses actual field current and independent auxiliary
biases. The native crossed-bound priority is explicit and remains unverified
against the source runtime; see EXCITERS.md.

Only focused checks were run: **204 new/affected stabilizer checks passed in
5.33 s**, then **48 terminal-fed excitation checks passed in 6.59 s**. The prior
2,681-case broad regression is historical evidence only. Three more public
reference pages were archived; the archive now contains **24 PDFs and 16 HTML
snapshots**, all verified against their recorded byte counts and SHA-256 hashes.


## 2026-10-21 — classical compound-transformer excitation pair

Added IEEET3 and IEEEX3 with one shared physical kernel and explicit distinct
forcing-capability locations. Coverage is **89/445 reviewed source bindings**,
**140 native catalogue entries**, 356 pending. The native loaded-voltage formula
uses a direct safe radicand instead of normalized division at zero potential.
Source KI=0 automatic design calibration is rejected; supplied positive gain,
actual machine phasors/current bases and auxiliary initialization are explicit.

**30 focused new-family tests passed in 4.96 s**. No broad regression was rerun.
Two additional public reference pages were archived with exact hashes/bytes;
the archive now contains **24 PDFs and 18 HTML snapshots**. All new files remain
staged as requested; no commit has been created.


## 2026-10-21 — selected excitation gates and motor-operated field control

Added DC1C/DC2C, AC4C and DC3A with distinct native builders and reviewed release
contracts. Coverage is **93/445 reviewed bindings**, **143 native catalogue
entries**, 352 pending. DC1C replaces an existing generated catalogue builder;
the other three add native entries. Shared physical kernels preserve separate
regulator/field stops, high-then-low takeover priority, supply scaling and exact
rheostat threshold behavior. New docstrings describe physical equations and
ports without source-platform attribution. Earlier release contracts are only
inherited where supplied early/modern sheets agree.

Following the user's throughput instruction, checks are restricted to changed
families. The bounded rotating additions passed 43 checks, with 16 additional
checks restricted to their shared-kernel kinds. Controlled-bridge additions and
the affected bridge family passed 43 checks. No full regression was rerun.
Three public reference pages were archived with exact bytes/SHA hashes; they
include extra options and an additive OEL sign difference, documented explicitly
rather than treated as source equivalence. Archive: 24 PDFs and 21 HTML snapshots.


## 2026-10-21 — bounded terminal-fed PID excitation

Added DC4B with explicit matching 33/35 source contracts and native physical
builder. Coverage is **94/445 reviewed bindings**, **144 native catalogue
entries**, 351 pending. Shared PID/rotating-field stages retain ESAC8B's unlimited
integral behavior while DC4B stops outward integral motion at total PID bounds,
uses terminal-powered amplification and adds delivered-field rate feedback.
All limiter selections and actual terminal-voltage initialization are explicit.

46 focused new/affected native/source checks passed in 4.81 s; six selected
catalogue persistence checks passed in 2.63 s. DC3A's 13 affected shared-kernel
checks and nine additional source/field-stop checks also passed. One combined
independent reference page was downloaded with exact bytes/hash; alternate
parameter order and platform autocorrection are not silently imported. Archive:
24 PDFs plus 22 HTML snapshots. No full regression was rerun.

The affected existing ESAC8B source adapter passed 18 checks in 4.66 s after
the shared-stage extraction; no unrelated test families were run.

One additional DC4B zero-time reduction and field-stop recovery check passed
in 2.71 s. The ledger and all 46 archived-source hashes were verified; new
model, source, documentation and focused-check files are staged without a commit.


## 2026-10-21 — selectable brushless excitation and shaped field feedback

Added AC1C/AC2C/AC5C with explicit release-35 layouts and provisional 36 support.
Coverage: **97/445 reviewed bindings**, **146 native catalogue entries**,
348 pending. AC1C replaces an existing generated builder; AC2C and AC5C add
catalogue entries. The winding, rectifier and current-ceiling stages are reused;
limiter insertion, inner feedback and the AC5C feedback sensor/phase placement
remain explicit. Positive physical source-domain restrictions are enforced.

26 focused AC1C/AC2C source checks and 13 AC5C source checks passed. Ten native
selection/current-stop checks passed after correcting test initialization and
preserving explicit signal-equation form. Three catalogue persistence checks
passed in 2.69 s. Independent feedback-transfer checks cover the distinct
forward/inner/feedback arrangements. No full regression was run.

Three primary public references were downloaded with exact hashes; archive now
contains 24 PDFs and 25 HTML snapshots. AC3C remains unreviewed because the
supplied table specifies 28 constants while its record example specifies 22;
this conflict is documented rather than resolved by guessing.


## 2026-10-21 — independent static limiter routing and output-feedback excitation

Added ST1C, ST7B and ST7C reviewed source bindings. Coverage is now
**100/445 reviewed bindings**, **146 native catalogue entries**, 345 pending.
These three replace existing generated native builders, so catalogue size does
not increase. Physical docstrings document actual ports, states, units,
initialization and limiter order without source-platform attribution.

ST1C passed 61 focused checks in 8.69 s; the affected existing ESST1A family
passed 48 checks in 6.74 s. ST7B/ST7C passed 64 checks in 7.37 s, two zero-stage
checks in 2.65 s and two nonzero stabilizer-bias checks in 2.97 s. Three selected
persistence checks passed in 2.70 s. Distinct low/high gate order, actual terminal
capability and ST7C firing memory are explicit. No full regression was run.

Two public references were archived with exact hashes; ST7B download failure is
recorded without a fake snapshot. Archive: 24 PDFs and 27 HTML snapshots.
AC6A/ESAC6A remain unreviewed: the supplied documentation explicitly identifies
a non-windup difference, so they are not aliased. AC6A also prints J+20 in its
record example despite listing through J+22. ST5B/ST5C remain pending because
bounded phase-channel selection must be established before activating a binding.


## 2026-10-21 — compound-source cascaded voltage/field PI excitation

Added ESST4B with a reviewed binding to the native ST4B physical controller.
Coverage: **101/445 reviewed bindings**, **146 native catalogue entries**,
344 pending. The existing generated ST4B builder was replaced, preserving saved
declarative graphs. Separate total-PI antiwindup, compound transformer phase and
leakage, live-current rectification, exact inner proportional feedback and
actual operating-point biases are explicit. Potential-only source KI=0 is
supported without inheriting unrelated source calibration rules.

17 focused checks passed in 4.32 s; three pure-integral checks in 3.00 s; one
potential-only source check in 2.96 s; two transformer-phasor/stop-recovery
checks in 2.80 s; one selected persistence check in 2.73 s. No full suite was run.
The public reference snapshot was added with exact bytes/hash. Archive now
contains 24 PDFs plus 28 HTML snapshots; unsuccessful ST7B retrieval remains
recorded separately. Package exports for new exciter builders were checked by
constructing native models through the package interface.


## 2026-10-21 — biased rotating excitation and bidirectional controlled bridge

Added IEET1B and EXNI with matching supplied 33/35 source layouts and two new
native physical builders. Coverage: **103/445 reviewed bindings**, **148 native
catalogue entries**, 342 pending. IEET1B preserves current-magnitude compensation,
initially frozen bias and source-specific feedback-switch semantics; a reversed
switch-label table in another platform is documented. Automatic KE/capability
calibration remains unsupported. EXNI is reviewed for bidirectional R=0 only;
nonzero reverse-current resistance is explicitly rejected, not discarded.

IEET1B passed 18 focused checks in 4.42 s and persistence in 2.85 s. EXNI passed
17 initial focused checks and the corrected external-windup/recovery check in
2.76 s; persistence passed in 2.61 s. The ST1C additive-OEL operating-point seed
also passed its narrow check in 2.86 s. No full regression was run.
One public IEET1B reference was downloaded; EXNI retrieval failure was recorded
without a fake source. Archive: 24 PDFs plus 29 HTML snapshots. New files are
staged as requested; no commit has been created.


## 2026-10-21 — PI/compound-source excitation and exact field bypass

Added EXPIC1 with twenty-four ordered constants and a native physical builder.
Coverage: **104/445 reviewed bindings**, **149 native catalogue entries**,
341 pending. Independent PI, regulator and field-forcing limits are preserved.
The explicit unit-supply and TE=0 field-bypass cases are supported, as are proper
zero-pole reductions. PSS/UEL initialization and stator-current bases reuse the
reviewed host assembly.

23 focused checks passed in 4.54 s, an independent-limit check in 2.84 s, and
selected persistence in 2.89 s. No full regression was run. One independent
reference was archived with exact bytes/hash; archive now has 24 PDFs and 30
HTML snapshots. EMAC1T remains pending because its printed custom rectifier
coefficients are inconsistent; no substitute curve is guessed.

## 2026-10-21 — delayed engine governors and release-owned deadband wrappers

Coverage is **107/445 reviewed inventory bindings**, **152 native catalogue
entries**, 338 pending. Added DEGOV, DEGOV1 and DEGOV1D native builders and
conversion, plus the explicitly allocated 33-only DEGOV1DU wrapper. The 33
heading spelling DEGOVIDU remains pending instead of being invented as a callable
alias. Five physical controller/actuator memories, external throttle saturation,
transport history, both droop measurements, asymmetric speed deadband and
machine/turbine/network bases are explicit. Native torque and power outputs are
separate. No source metadata was added to circuit-device classes.

The existing accepted-boundary transport-delay primitive is reused. A loaded
network driver test exposed the importance of seeding its retained mode from the
actual initialized torque, rather than the standalone default. Both mode default
and initialization now reference that physical operating point. The importer
captures the reference before removing standalone port initializers. Source
layouts distinguish direct 35 deadband records from the explicit 33 USRMDL
contract; later wrapper payloads remain unreviewed.

Focused family validation: **45 passed in 5.29 s** across the new native and source
family files. This includes independent transfer responses, limit/deadband
behavior, compiled/interpreted delay history, three catalogue JSON round trips,
source rejection, stored/cloned machine equilibria and a loaded-network vectorized
RMS-driver run over three delay intervals. Two selected catalogue coverage/path
checks passed in 2.74 s. No full regression suite was run.

Archived a primary marine-diesel modeling article, an independent simulator
reference and a two-page governor diagram, with exact byte/hash evidence. Next
research includes the distinct filtered inner-loop static exciter ST4C; its public
diagram is downloaded. The requested doctoral thesis download failed and that
failure is recorded. See DELAYED_ENGINE_GOVERNORS.md for equations, release
contracts, held-history numerical resolution and unverified vendor transient
comparisons.


## 2026-10-21 — filtered cascaded PI static excitation

Coverage: **108/445 reviewed inventory bindings**, **152 native catalogue entries**,
337 pending. Replaced the generated ST4C graph with a physical two-PI realization,
a separate bounded firing lag and capped filtered bridge feedback. Terminal and
independent KP potential sources retain loaded rectification. The modern layout
is release-owned; earlier profiles and actual unreviewed take-over MNLEX
assemblies remain blocked. Source SCL signals are explicitly unused by the supplied
sheet and are not silently connected to other native signals.

Initial new-family run: **34 passed in 4.21 s**. Twelve additional disturbed-gate
checks passed; a corrected stop-recovery fixture and selected catalogue persistence
then passed together (**2 passed in 2.70 s**). A further check verifies rejection
of an unreviewed take-over-controller assembly. The engine-family editor contract
passed in 2.72 s after updating the stale AC1C port expectation to its new physical
interface and adding the three engine governors. No broad regression was run.

Two independent ST4C specification artifacts were archived with exact bytes/hashes.
The UCD doctoral thesis could not be downloaded from either institutional URL;
failures are recorded and no payload was counted. Physical equation/diagram
references were used without copying third-party implementation code.


## 2026-10-21 — bounded PID brushless excitation

Coverage: **109/445 reviewed inventory bindings**, **152 native catalogue entries**,
336 pending. AC8B now has physical PID/amplifier capability separation, rotating
winding saturation/demagnetization, current-dependent upper stop and loaded diode
rectification. An analytic initial inverse preserves all three conducting regions.
It is not aliased to the separate ESAC8B DC-field model. Supplied 33/35 layouts
match; source-specific provenance remains in IO.

**20 new-family checks passed in 3.07 s**. Magnetic-sample, independent-stop and
selected catalogue persistence checks then passed (**5 passed in 2.86 s**). The
editor contract was expanded for the fresh AC8B/ST4C interfaces. No broad suite
was run. Exact rounded commutation transition/gap cases and vendor executable
trajectories remain unverified; they are explicitly documented in the family note.

Archived the independent AC8B reference and the RTE ST6C physical SVG diagram.
ST6B/ST6C remain pending due to unresolved source-specific supply/diagram detail;
their uncertainties are documented in EXCITERS.md rather than guessed.


## 2026-10-21 — bounded lead-lag tracking and parallel-channel excitation

Coverage: **110/445 reviewed inventory bindings**, **152 native catalogue entries**,
335 pending. ST5B now preserves all three continuously evolving compensation
channels, actual high/low take-over selection and terminal-dependent field
capability. Bounded-stage memory follows clipped output through numerator time;
this is derived from supplied mathematical block diagrams without copying
implementation-program examples. The shared primitive also handles exact
zero-time reductions.

**20 focused family checks passed in 3.27 s**. Static compensation reduction,
unreviewed take-over rejection and selected catalogue persistence then passed
(**3 passed in 2.79 s**). No broad regression suite was run. The fresh native
editor contract now includes ST5B's physical seven-input/six-output surface.
Exact source switching-boundary trajectories remain unverified. ST5C additive
channel-activity rules and AC6A/ESAC6A's distinct state conventions remain pending.


## 2026-10-21 — rational damping/governor families and compatible take-over wiring

Coverage: **112/445 reviewed inventory bindings**, **154 native catalogue entries**,
333 pending. Added independent IVOST and IVOGO native builders around typed
rational stages. The first two bounded stages track output, while the last uses
external clipping. IVOST preserves actual electrical power and steady auxiliary
bias. IVOGO solves initial load backward, stores load in integral memories and
separates mechanical power from positive-speed shaft torque. Source-specific
zero-origin, zero-gain free-integral and bounded positive-lead PI degenerations
remain declined instead of being silently assigned a native convention.

IVOST: **27 focused checks passed in 3.69 s**. IVOGO: **20 passed in 3.60 s**.
A real loaded-network RMS-driver check plus the affected shared stabilizer
transfer/limiting checks passed (**13 passed in 4.55 s**). Three source-degeneration
whole-machine rejection cases passed in 2.58 s. Selected native catalogue
persistence passed (**2 passed in 2.82 s**), and coverage/path/editor contracts
passed (**3 passed in 3.07 s**). No broad regression suite was run.

Revisited actual MNLEX take-over wiring at ST4C/ST5B. Their native gate interfaces
accept compatible voltage-control signals, so a blanket model-name refusal was
unnecessary. Actual limiter/PSS operating-point checks across all ST4C UEL
locations and the ST5B high gate passed (**14 passed in 3.89 s**). The guard was
lifted; genuine initial gate/capability feasibility remains required. Historical
entries describe the earlier restricted state; current family notes are updated.

Archived Cui, Zhang, Milano and Li's 2020 anti-windup PI numerical-analysis
paper with exact hash/bytes. It informs numerical review rather than supplying
third-party implementation code or establishing vendor-runtime conformance.

## Selectable three-channel excitation — 113/445

Replaced the generated ST5C graph with the shared physical three-channel kernel,
explicit sum/gate choices and bias-aware initialization. Added only the reviewed
35 schema (36 provisional), without backfilling 33/34. Archived two independent
primary references with exact bytes and hashes. All four selector pairs pass
independent disturbed channel tests and stored/cloned machine equilibrium with
actual MNLEX and supplementary bias. The combined new/affected ST5B/ST5C batch
passed 36 tests in 4.20 seconds. No broad suite or executable vendor comparison.

## Compound-fed PID rotating excitation — 114/445

Replaced the generated AC8C graph with an explicit compound circuit around the
reviewed AC8B kernel. Both source options, all three limiter locations and both
PSS locations are implemented. Source bridge loading uses exciter VFE; output
bridge loading remains generator IFD. Added only the documented modern schema.
Archived primary HTML/PDF and two original SVG diagrams with exact hashes.
57 new focused checks, 23 AC8B regressions and 44 selected affected-family/
nonlinear/persistence/editor checks passed. No broad suite or vendor trajectory
comparison was run. Coverage: 114/445 reviewed, 331 pending, 154 native entries.

AC8C follow-up: all six stored/cloned real-MNLEX checks passed (3.63 s);
35/36 schema checks passed (2.53 s). Exact staged-byte audit verified 67
archived payloads. The catalogue remains 154 native entries because ST5C and
AC8C replace prior generated graphs rather than adding duplicate names.

## Loaded commutator and current-limited static excitation — 116/445

Added DC4C and ST6C reviewed modern bindings with explicit release contracts,
physical docstrings, actual auxiliary routing and source-retention guards.
DC4C adds the native catalogue entry; ST6C replaces its generated graph. Native
size is 155. A shared loaded-supply calculation now serves DC4C and AC8C.
DC4C: 24 native/shared checks and 20 full-machine conversion checks passed.
ST6C: 18 native and 70 conversion checks passed; 16 disturbed routing checks
also passed. Selected catalogue/persistence/invalid-source/sign checks passed
10 tests. The AC8C shared-helper/metadata selected batch passed 78 checks.
Both new controllers passed compiled loaded-network RMS runs (2 checks, 4.44 s).
No broad test suite or executable vendor comparison was run.

## Cascaded voltage/field brushless excitation — 117/445

Replaced the generated AC7B graph with two independently bounded PID/PI loops,
mixed field/current feedback, winding-current rate feedback, exact KP=0 supply
bypass and negative forcing floor. Both saturation-sample orders are supported.
Added matching supplied 33/35 source contracts and actual PSS/MNLEX initialization.
13 native and 36 conversion checks passed; 3 additional native checks and the
selected metadata/persistence/runtime batch passed (8 checks, 4.62 s). The shared
DC4B regression passed 33 checks. Coverage: 117 reviewed, 328 pending, 155 native
entries. AC7C primary diagrams are archived for the next separate implementation.

## Selectable cascaded brushless excitation — 118/445

Continued directly into AC7C with shared AC7B physics, explicit modern schema,
compound or live-EFD self-excitation, five takeover points and proper auxiliary
bias initialization. Source KP=0 rectified-potential semantics remain explicitly
unreviewed. 26 native and 58 source checks passed. The 28-check disturbed-routing/
metadata/persistence/compiled-runtime batch passed, including both power choices;
16 affected AC7B native checks also passed. Native catalogue stays 155 because
AC7C replaces its generated graph. No broad suite or vendor trajectory comparison.

## 2026-10-28 — two-stage brushless excitation continuation

Coverage is now **120/445 reviewed source bindings**, **325 pending** and
**156 native entries**. Replaced the generated AC6C graph with a physical
five-memory controller and added AC6C2 with a distinct fixed/terminal forcing
limit selector. The 35.2 direct-record layouts are explicit; 36 inherits them
provisionally, while 33/34 remain unreviewed. Native and converter code preserve
the two lead-lag stages, bounded second-stage tracking, UEL/OEL gate order,
pre-lag field-current feedback clipping, rotating-field stops and loaded diode
bridge. Stand-alone native and real-machine checks cover all limiter locations,
terminal collapse, transfer, auxiliary connections and stored initialization.
See `TWO_STAGE_BRUSHLESS_EXCITATION.md` for source/physical decisions.

The complete 445-name inventory remains open; the next plan milestone is a
network-connected current-injecting converter host for renewable models.

## 2026-10-28 — renewable network host

Added a connected renewable generator current-source host with live terminal
voltage, individual power-flow P/Q current initialization, positive injection
sign and explicit generator/system MVA conversion. Both polar power-balance and
phasor current-balance interfaces are covered. The phasor RMS problem now applies
generator static-parameter mappings to registered constants as well as event
parameters. A two-bus phasor current-command disturbance changes the solved
network voltage and injected power; a two-bus polar case completes a short RMS
integration. Native archive load and deep clone retain the host association.
The affected RMS terminal-power and line virtual-tap regression batch passed
286 checks. Coverage remains 120/445: REGCA1, REECA1 and REPCA1 still require
their physical controllers and reviewed source bindings.
The 35.2 direct `REGCA1` parser now preserves its one ICON and fourteen CONs;
two source-layout checks passed. This parse-only change does not promote coverage.

## 2026-10-29 — renewable source layouts and reference archive

Added parse-only 35.2 `REECA1` and `REPCA1`/`REPCTA1` layouts, including the
quoted plant-control circuit ID. The focused renewable parser batch passed six
checks. Source bindings remain 120/445 reviewed: the physical converter,
electrical controller and plant controller are still pending. The research
archive now contains 127 byte-checked source files, including original
MathWorks AC7C/AC8C/ST5C pages and figures, PowerWorld REGC_A/ST5B/ST7B
references, an open copy of the GenSets paper, and the user-supplied IEC
standards indexed by exact bytes and edition.

## 2026-10-29 — REGCA1 low-voltage converter core

Added a connected low-voltage converter stage with three positive-time source
memories, zero-Tfltr algebraic reduction, filtered LVPL, live-voltage active
current scaling and initial-Q-selected reactive recovery limits. Four focused
equation/validation checks, one connected phasor initialization check and one
connected polar integration check pass.
This is not yet a complete REGCA1 template: the high-voltage reactive-current
network iteration, Accel behavior and zero-Tg hybrid rate limits still need a
reviewed implementation.
The binding and coverage count remain unchanged.

## 2026-10-29 — REECA1 current capability component

Added a native algebraic VDL1/VDL2 current-limit block with the source's
two-to-four-point curves, zero-pair termination and explicit P/Q priority.
Four focused checks cover interpolation, endpoint behavior, converter-current
circle allocation and invalid source curves. The remaining REECA1 states,
mode selectors and fault timers are still pending;
source coverage remains 120/445.

The VDL current-limit outputs are now connected to the REGCA low-voltage
converter within one native generator block. A polar network integrates the
assembled block, while a phasor network initializes it from the same bus
voltage and generator P/Q. The full REECA1 mode, fault-timer and state logic,
REGCA high-voltage correction and plant controller remain open.

## 2026-10-29 — REECA1 measured-voltage state

Connected the REECA1 `TRV` voltage filter to both VDL tables and the native
generator chain. A positive time adds one state initialized from the solved
bus voltage; zero time retains the direct voltage path. A voltage-dip check
verifies the lag rate and that current limits read its state. The connected
polar integration check now runs with positive `TRV`; 269 targeted RMS tests
pass. Full REECA1 source binding and coverage remain pending at 120/445.

## 2026-10-29 — REECA1 active power order

Added an optional native `Pref → Pord → Ipcmd` stage to the connected
renewable chain. It initializes `Pref` from solved generator P on the machine
base, applies the source `TPORD` lag and `PMIN`/`PMAX` bounds, then divides by
filtered voltage with the documented 0.01 pu floor. Focused stage checks
cover positive and zero lag times. A scheduled Pref step now drives a
connected polar AC-network response, and phasor initialization passes. The
source slew limits and speed mode remain pending; coverage stays 120/445.

## 2026-10-29 — REECA1 immediate voltage support

Added the `Thld=0` proportional fault-current path to the connected
renewable chain. Strict live-voltage `Vdip`/`Vup` pickup gates a filtered
voltage-error deadband, gain and signed injection bounds. `Vref0=0` captures
the solved bus voltage. The injection joins the raw reactive order before
VDL/current-circle limiting. Focused algebraic checks, a connected polar
reactive-load disturbance, and phasor initialization pass. Hold timers and
full REECA1 modes remain pending; coverage is unchanged at 120/445.

## 2026-10-29 — REECA1 local constant-Q mode

Added the source's `PFFLAG=0`, `QFLAG=0` branch: `Qext` clipping,
filtered-voltage current conversion, and the `TIQ` lag. `Qext` initializes
from solved generator Q on the machine base. A connected polar run now
sequences Pref, Qext, and reactive-load events and checks all three responses;
phasor initialization also passes. The remaining pf and Q/V modes, hold
timers, and source slew behavior keep coverage at 120/445.

## 2026-10-29 — REECA1 local constant-pf mode

Added the `PFFLAG=1`, `QFLAG=0` path: measured Pe filtering with `TP`,
a power-factor angle initialized from solved generator P/Q, and a reactive
reference that enters the existing Q bounds and `TIQ` lag. A connected
polar Pref step changes generator Q; phasor initialization with nonzero P/Q
also passes. The remaining Q/V modes, hold timers, and slew behavior keep
the reviewed binding count at 120/445.

## 2026-10-29 — PSS/E 33.10 renewable user-model records

Added parse-only source layouts for `REGCAU1`, `REECAU1`, `REPCAU1`, and
`REPCTAU1` with their exact `USRMDL` calling/allocation headers, ordered
ICONs and CONs, and quoted plant branch circuit ID. Wrong NS/NV allocations
and short payloads are invalid. Later release profiles do not inherit these
33.10 schemas. The regenerated ledger records their layouts while all four
bindings remain pending at 120/445 reviewed.

## 2026-10-29 — REECA1 current-limit source audit

Checked the priority rule against the EPRI guide's Appendix B equations.
The other channel's current-circle ceiling uses commanded `Iqcmd` or
`Ipcmd`, even when VDL clips that priority channel. Preserved this source
rule in the native limiter and added an explicit reactive-capability output
for the pending Q/V regulator feedback. Focused priority and connected
network checks pass; no source binding is promoted.

## 2026-10-29 — REECA1 coordinated Q/V mode

Added the source's cascaded Q and voltage PI regulators for `PFFLAG=0`,
`VFLAG=1`, `QFLAG=1`. Q reference clipping, moving voltage/current stops,
fault-time integral-state freezing, live generator-Q feedback and the
limiter's reactive-capability feedback are connected in one native block.
A scheduled Q-reference step changes generator Q on a polar network;
phasor and polar PF operating points initialize. Local voltage mode,
fault holds, active-reference slew, REGCA high-voltage behavior and plant
control remain pending, so reviewed coverage stays 120/445.

## 2026-10-29 — REECA1 local voltage mode

Added the `PFFLAG=0`, `VFLAG=0`, `QFLAG=1` voltage PI path with source
`Vbias`, live Iq capability and fault-time integral freezing. It shares
the voltage PI equations with coordinated Q/V mode. The native local
reference initializes to solved terminal voltage minus `Vbias`; a connected
reference step changes generator Q. The supplied PSS/E sheets do not give
an exact mode-specific default `Qref` initialization, so source binding
remains pending alongside hold timers, slew and REGCA high-voltage behavior.

## 2026-10-29 — REGCA1 directional active-current recovery

Checked the archived PowerWorld REGC_A converter diagram's 2019 `rrpwr`
revision and implemented the active-current rate limit for negative current
and zero-current departures in the native low-voltage core. The source's
high-voltage flowchart places reactive correction inside the algebraic
network iteration and resets it after convergence; that behavior and its
PSS/E binding remain pending. Both supplied IEC 61400-1/-2 design PDFs are
already archived with matching SHA-256 pins and scope notes. The affected
RMS checks pass (275 tests); coverage remains 120/445 reviewed.

## 2026-10-29 — REECA1 PFLAG speed branch

Added the standalone REECA1 `PFLAG=1` path from the EPRI/WECC diagram:
`Pref` is multiplied by turbine speed before the bounded `Pord` lag.
The component exposes an explicit speed input and checks both speed-step
directions. The connected renewable chain now exposes a unity-initialized
speed event input; a connected speed step changes generator P. A complete
Type 3/4 assembly still needs the WTDTA speed connection. Pref slew, fault holds,
REGCA high-voltage network correction, and source binding remain pending.
The focused component and connected speed tests passed. A later full affected
RMS run and ledger check could not collect because the concurrently edited
CGMES dynamics package currently raises a circular-import error; the focused
component tests and syntax checks passed after that interruption.

## 2026-10-29 — WTDTA1 native shaft and REECA1 speed connection

Archived the official PowerWorld WTDTA1 diagram and checked its torque,
stiffness and damping paths against the supplied PSS/E 35.2 five-field sheet.
Added native two-mass shaft states in the PSS/E order and a one-mass reduction
for `Htfrac=0`. The partial renewable chain now feeds live generator Pe into
the shaft on machine base and routes generator speed to REECA1's PFLAG branch;
mechanical power is an event input. Source-equation checks and connected
mechanical-power steps pass for initial speeds 1.0 and 1.05 pu. WTDTA1 and
WTDTAU1 bindings remain pending because the aerodynamic/torque neighbors and
source conversion have not been reviewed as a complete assembly.
The 35.2 direct five-CON WTDTA1 record and 33.10 `USRMDL` WTDTAU1
`103,0,0,5,4,3` allocation now have parse-only schemas. The regenerated
ledger still reports 120/445 reviewed bindings; 293 affected RMS/PSS/E tests
and the ledger check pass.

## 2026-10-29 — WTARA1 aerodynamic pitch response

Archived the official WTARA1/WTGAR_A diagram and compared it with the
supplied PSS/E 35.2 sheet and archived WECC/EPRI diagrams. The native
stage implements the published `Pm0 - Ka*Theta*(Theta-Theta0)` path and
feeds the WTDTA1 mechanical-power input. A connected pitch step lowers
mechanical power, shaft speed and generator P. Added parse-only 35.2
`WTARA1` two-CON and 33.10 `WTARAU1` `105,0,0,2,0,1` layouts. The EPRI
linear-response prose and `pu/degrees` source unit label conflict with
the repeated block-diagram product; this equation choice is recorded in
RENEWABLES.md. Pitch and torque controller neighbors and source binding
remain pending.
The affected RMS/PSS/E suite passes 299 tests; the regenerated ledger check
remains at 120/445 reviewed source bindings.

## 2026-10-29 — CGMES IEC Type 3 P-control equations

Replaced the `WindContPType3IEC` parameter shell with the IEC 61400-27-1:2015
Type 3 P-control graph: ordered `omegap` interpolation, measurement and
reference filters, Annex G.3 sampled ramp limiters, torque PI with voltage
sag/DVS handling, and second-order drivetrain damping. Conversion maps all
canonical RDF fields and curve points; Type 3 composition connects generator
speed/air-gap power and feeds the P controller references to the pitch model.
The current command still awaits the generator/current-limiter model binding;
plant reference, terminal voltage, current capability, and full equilibrium
initialization remain explicit open ports. The two IEC 61400-1/-2 PDFs are
design-scope documents, not sources for these dynamic equations.

## 2026-10-29 — CGMES reference-frame rotation equations

Archived the 11-page IEC 61400-27-1:2020 wind-module sample and implemented
Figure 25 for `WindRefFrameRotIEC`: the low-voltage selector uses the filtered
angle below `uPLL1`, the PLL state freezes below `uPLL2`, and current commands
rotate into grid coordinates. Conversion maps all three RDF values, seeds the
angle state from the associated generator bus, and maps bus Vm/Va as runtime
references. `IpCtrlPu/IqCtrlPu` remain open until the Type 3/4 converter
equations are composed; the runtime current outputs therefore are not yet
connected to a generator model.

## 2026-10-29 — CGMES IEC type-4 generator equations

Implemented IEC 61400-27-1:2020 Figure 24 for concrete 2020 RDF
`WindGenType4IEC`: first-order active/reactive current-order dynamics, the
canonical asymmetric reactive and symmetric active slew limits, current
capability inputs, and air-gap P/Q outputs. Conversion maps `dipmax`,
`diqmax`, `diqmin`, and `tg`, attaches the equations to the associated
generator, seeds current from solved P/Q and bus voltage, and maps bus Vm as
an RMS reference. The current-command and limiter outputs remain open until
Type 4 control and current-limiter composition. The 2.4.15 RDF treats the
class differently; the plan records the edition split rather than merging
the schemas.

## 2026-10-29 — IEC turbine design references

Indexed the supplied IEC 61400-1:2014 consolidated design-requirements
document and IEC 61400-2:2013 small-wind design standard in `SOURCES.md`.
Both are design-scope references; neither provides IEC 61400-27 dynamic
block equations, so they do not close any CGMES equation or wiring item. The
implementation-plan checkpoint now identifies them as design context rather
than evidence for the open `WindMechIEC` dynamic integration.

## 2026-10-29 — CGMES IEC wind-plant frequency controller

Replaced the `WindPlantFreqPcontrolIEC` parameter shell with the IEC Figure 40
frequency-bias lookup, filtered frequency and plant-power feedback, bounded PI,
reference transfer function, plant/turbine ramp limits, and freeze-on-limit
anti-windup condition. Conversion maps its
15 numeric RDF fields and ordered `pwp` lookup points, and the existing RDF
association traversal attaches it through `WindPlantIEC` to converted
equipment. Frequency, plant-power measurement, operator-reference and turbine
dispatch signals remain open. Figure 40 is absent from the archived 2020 sample;
the topology was cross-checked against IEC 61400-27-1:2015 Annex D.4 and the
2020 Table 37 parameter descriptions, so edition-specific signal mapping still
needs verification against the full 2020 figure.

## 2026-10-29 — CGMES IEC type-4A active-power controller

Replaced the `WindContPType4aIEC` parameter shell with IEC 61400-27-1:2015
Figure 33 equations: filtered terminal voltage, the 0.01 pu denominator
floor, a sampled symmetric active-power ramp limit, the order lag, and
`IpCmdPu = Pord * IpMax / max(Ufiltered, 0.01)`. Conversion maps all three
canonical RDF parameters and attaches the template to its associated
generator. Type 4A composition now connects the current command to
`WindGenType4IEC` and binds the P-controller voltage input to the generator's
bus-voltage reference; plant power reference remains external, while the
current limiter supplies the active-current ceiling when curve data is present.
`WindContPType4bIEC` implements Figure 34's distinct generator-speed
conversion and filtered aerodynamic-power output. Type 4B composition connects
its current command, voltage, speed, filtered aerodynamic power, and generator
air-gap power across the P controller, generator, and two-mass drivetrain;
plant reference and raw aerodynamic input remain external; the current limiter
supplies the active-current ceiling when curve data is present.

## 2026-10-29 — CGMES IEC type-4 current limiter

Replaced the `WindContCurrLimIEC` shell with both IEC 61400-27-1:2015 Figure 36
branches. Conversion maps all seven canonical scalar properties and both
ordered voltage-dependent current curves. Type 4 composition connects current
commands, voltage, and FUVRT and returns the three ceilings to the P controller
and generator. Type 3 composition also connects the generator-speed multiplier
for total-current limitation and routes the ceilings into the active controller
and Type 3B generator.

## 2026-10-29 — CGMES IEC grid protection relays

Replaced the `WindProtectionIEC` parameter shell with Figure 39's four
threshold relays, clipped trip-time curves (including one-point definite-time
curves), and latched no-reconnection `FOCB` output. Conversion maps all seven
RDF scalars and sorts the four canonical lookup-function families before
building the equation graph. The model also builds Figure 40's one-cycle voltage average and phase-angle
frequency estimator when `mzc=false`, using the live bus `Va`, wrapped angular
rate, `dfimax` bound, and `tfma` average. In `mzc=true` mode, `FwtPu` remains
an open host input because the RMS model has no instantaneous waveform samples.
Type 1/2 and Type 3/4 compositions gate their electrical boundary with `FOCB`;
no physical breaker-status object is changed. The `dfimax` dimensional
interpretation still needs confirmation from a complete normative copy.

## 2026-10-29 — WTTQA1 torque-control stage

Archived the official WTTQA1/WTGTRQ_A diagram and implemented the native
filtered-Pe, four-point speed curve, speed-reference lag and bounded torque
PI for both source TFLAG paths. The controller multiplies bounded torque by
generator speed before sending power to REECA1 `PFLAG=0`. The partial chain
connects live generator Pe, WTDTA1 speed and REECA1 voltage-dip flag; the
power-error path responds to a Pref0 event in a connected network. Added
parse-only 35.2 direct WTTQA1 and 33.10 machine-other WTTQAU1 allocation
`505,0,1,15,3,3`. Full Type 3 source binding remains pending on pitch-control
and renewable converter completeness.
The affected RMS/PSS/E suite passes 307 tests, and the generated coverage
ledger remains current at 120/445 reviewed source bindings.

## 2026-10-29 — WTPTA1 pitch-control stage

Archived the official WTPTA1/WTGPT_A diagram. Added the three-state native
pitch controller with speed and power PI paths, Kcc cross-coupling, angle
stops and blade rate stops. The Type 3 partial chain now feeds WTPTA1 from
WTDTA1, WTTQA1 and REECA1 and sends its blade angle to WTARA1. Added
parse-only 35.2 WTPTA1 and 33.10 WTPTAU1 (104,0,0,10,3,1) schemas.
Source binding remains pending on REGCA high-voltage behavior, REECA
fault holds/slew and complete plant Pref wiring. The focused tests could
not collect initially because the concurrently edited CGMES dynamics package
temporarily raised a circular-import error. After that settled, the affected
RMS and PSS/E suite passed all 300 tests. The generated coverage ledger
remains at 120/445 reviewed source bindings and 156 native catalogue entries.

## 2026-10-29 — REECA1 Pref slew stage

Added the source `dPmax`/`dPmin` rate limiter ahead of both REECA1 PFLAG
paths and the Pord lag. The connected chain seeds its reference state from
the solved generator power, and a network test checks both rise and fall
slopes after Pref events. The source figure gives no internal time constant;
the native REEC implementation's 1 ms tracking layer regularizes the limit
for the implicit DAE. Full REECA1 source binding remains pending on fault
holds, converter high-voltage behavior and plant-control wiring.

## 2026-10-29 — REPCA1/REPCTA1 active plant path

Implemented the source's power-filter, optional frequency-deadband and
asymmetric-droop, bounded PI and Pref-lag active path. The generator-local
branch-zero case measures live generator P and routes Pref to REECA1 for
Type 4 or WTTQA1 Pref0 for Type 3; connected dispatch, over-frequency and
Type 3 pitch tests pass. Bus-frequency and external branch measurements
are still open ports, and the plant reactive path is not yet implemented.
The source records remain parse-only; no reviewed binding is promoted.

## 2026-10-29 — REPCA1/REPCTA1 Q-control plant path

Added the source `REFFLAG=0` filtered-Q, deadband, bounded PI and output
lead-lag path. Its PI memory freezes below `Vfrz`; direct equation checks
cover both sides of the threshold. The generator-local partial chain now
routes live Q measurement and plant Qext through REECA1 constant-Q control,
and a connected Q-order event changes network reactive injection. Voltage
control, line-drop compensation and external branch/bus measurements remain
pending, so no source binding is promoted.

## 2026-10-29 — REPCA1/REPCTA1 local voltage control

Extended the reactive plant controller with `REFFLAG=1, VCFLAG=0`: filtered
`Vreg+Kc*Qgen` feedback, Vref seeded from the generator's solved voltage
and Q, and a connected Vref event driving REECA1 Qext and network Q.
The Q-control mode remains covered. `VCFLAG=1` line-drop compensation
and external bus/branch measurements remain pending, so source bindings
remain parse-only.

## 2026-10-29 — REPCA1/REPCTA1 local line-drop voltage

Added the `VCFLAG=1` line-drop branch for the source's branch-zero,
generator-local measurement case. The controller evaluates
`|Vreg-(Rc+jXc)Igen|` from live P, Q and voltage on the machine base,
seeds Vref from the solved operating point, and feeds the existing plant
voltage PI and REECA1 Qext path. Direct complex-current and connected
Vref-step tests pass. External monitored bus/branch sources remain pending;
the source records stay parse-only.

## 2026-10-29 — CGMES Type 4 generator/reference-frame composition

Reworked the Type 4 generator component to expose current-order states and
consume physical grid-frame `IrePu/IimPu` for air-gap P/Q. Type 4A/4B
composition now connects `WindGenType4IEC` state outputs to
`WindRefFrameRotIEC`, unifies both modules' bus Vm/Va references, and routes
the rotated current back through the generator power equations and out to the
network current source. Current ceilings and protection stay in the same
composite; only plant/Q-control, FUVRT, and system-frequency measurement
signals remain open. Focused graph checks cover both Type 4A and Type 4B.

## 2026-10-29 — CGMES Q-control shell audit

Classified `WindContQIEC` and `WindContQPQULimIEC` as parser-retained
configuration without executable parameter-only blocks. The local IEC 2015
sample omits Figure 35; the available 2020 sample and PSS/E technical
reference do not provide the required internal equations. Removed both from
the executable CGMES template registry, retained the files as explicit
data-only records, and corrected Type 4 diagnostics to identify `IqCmdPu` as
host-owned while Q-control equations remain unsourced. The generated RDF
schema and its `WIndContQIEC` property spelling are unchanged.

## 2026-10-29 — CGMES IEC Figure 35 Q-control equations and Type 4 wiring

Implemented `WindContQIEC` from IEC 61400-27-1:2015 Table 22–25 and Figure
35: five general control modes, Q-order lag, Q and voltage PI paths, voltage
deadband and droop, current saturation, and the three-stage UVRT response. The
converter maps all 21 canonical scalar fields and both canonical enum fields,
uses the associated `WindContQLimIEC` or `WindContQPQULimIEC`, and initializes
from the attached generator's solved P/Q/U point. Type 4A/4B composition now
connects measured P/Q/U, dynamic Q bounds, `IqCmdPu`, and `FUVRTPu`; the dynamic
QP/QU limiter's Figure 38 inputs and outputs participate in that graph. The
Figure 35 `Freeze` signal source remains unresolved because its trigger and exact
zero-time hold semantics have not been confirmed. Type 3 electrical composition
and the external `XwtRefPu` remain open. The canonical RDF schema and all RMS
templates are unchanged.

## 2026-10-29 — CGMES Type 3A generator source audit

Confirmed the exact generic realization is available in both IEC
61400-27-1:2015 Figure 24/Table 12 and IEC 61400-27-1:2020 Figure 22/Table
17. The current RDF template shell has `dipmax`, `diqmax`, `xs`, `kpc`, and
`tic`, matching the 2015 parameter names; the 2020 figure uses the distinct
`xeqv` text name. The generated parser's unusual `WindGenType3aIEC` to
`WindTurbineType4IEC` association remains authoritative and unchanged. The
equation implementation is still pending: the control-frame PI/current states,
transient-reactance algebra, and grid-frame injection need to be translated
from the figure before this component can be attached to a Type 3/4 composite.

Audited the type-1/2 `WindPitchContPowerIEC` block against the 2020 Figure 27
preview and the canonical 2.4.15 RDF. The required delay curve/function type
is absent from the 2.4.15 class surface, while `tr` is only a scalar time.
Kept the generated RDF record and file but removed the parameter-only builder
from the executable registry rather than bind a 2020-only signal to an
unrelated 2.4.15 field.

Correction after checking the canonical enum and indexed IEC 61400-27-1:2015
Figure 28 text: 2.4.15 does include `WindLookupTableFunctionKind.tduwt` and
the controller owns a collection of `WindDynamicsLookupTable` rows. The
previous data-only classification was incorrect. Implemented the Figure 28
voltage lag (`tr`), voltage dip and `pinit < pset` selection, variable-delay
flag from the `tduwt` step curve, bounded power integrator and `t1` output
lag. Conversion maps all parameters and ordered lookup points and associates
the template with the linked generator. The Type 1/2 model still needs a
composite connection for `PinitPu`, `UwtPu`, and `PaeroPu`.


## 2026-10-29 — CGMES Type 2 rotor-resistance controller

Implemented IEC 61400-27-1:2015 Figure 30 in `WindContRotorRIEC`: power/speed filters, frequency-relative slip lookup, bounded PI rotor-resistance command, and initial equilibrium. Conversion sorts canonical `prr` rows, maps all scalar fields, records the model against the generator reached through `WindGenTurbineType2IEC` and the inherited asynchronous-machine association, and initializes from the converted generator. Added the missing runtime inverse association for `WindTurbineType1or2Dynamics → AsynchronousMachineDynamics`; generated RDF classes/properties are unchanged. Type 2 composition now connects `OmegaGenPu` and aliases rotor `PwtPu` to drivetrain `PagPu`; the component graph is catalogued without replacing the generator runtime. Remaining: connect `FwtPu`, terminal voltage, aerodynamic inputs where required, and integrate the asynchronous electrical machine equations.

## 2026-10-29 — WT12A1 Type 1/2 pseudo governor

Archived the official PowerWorld WT12A1 diagram and checked its signs and
four-state order against PSS/E 35.2 Model Library section 21.1. Added a
native standalone Type 1/2 pseudo-governor template with filtered power,
droop, bounded PI, and two mechanical-power lags. The direct eight-CON
WT12A1 record is parse-only. Focused tests cover the state equations, PI
limit, zero-time reductions, invalid settings, and record truncation. No
Type 1/2 induction-machine host or DYR binding is claimed. A separate probe
confirmed that vectorized RMS compilation currently rejects a generator
state equation reading another bus Vm, so REPCA external monitoring remains
pending compiler work.

## 2026-10-29 — WT12T1 Type 1/2 shaft

Archived the official WT12T1 torque-input shaft diagram and checked the
five-CON layout against PSS/E 35.2 Model Library section 19.2. Added a
separate native one-/two-mass shaft template with Type 1/2 electrical and
mechanical torque ports, initial-speed offset, and resonant stiffness. The
direct DYR record is parse-only. Focused tests cover equilibrium, torque
steps, torsional frequency, nonunity initial slip, one-mass reduction and
invalid parameters. WT1G1/WT2G1 machine torque and WT12A1 output conversion
remain to be wired in a connected Type 1/2 host.

Archived the BPA/WECC Type 1 model guide and official WT1G1 parameter sheet.
The guide confirms both shaft power-to-torque divisions and an
initialization-only reactive shunt. Added parse-only 35.2 schemas for direct
`WT1G1` (ten CONs) and the distinct `WT12A1U_B` user wrapper
(105,0,1,14,3,2), with positive and malformed-record checks. The existing
induction-machine helper includes its own inertia and does not supply the
WT1G1 hidden-shunt or saturation initialization, so no WT1G1 binding is
enabled by this parser work.

## 2026-10-29 — WT12A1U_B active-stall continuous path

Implemented the voltage filter, four-bin duration lookup, bounded power
ramp and output lag from WECC Figure 2-1 and the EPRI lookup description.
Equation tests cover power-ramp direction, output-feedback rate limits,
voltage bins, the inclusive `P0>=Pset` threshold, zero-time reductions and
invalid curve order. Added a reusable procedural timed pulse that samples
the duration on a rising qualification edge, expires at an exact solver
boundary even under a sustained dip, and rearms after recovery. Wired it
to `StallSwitchFlag` and verified runtime edge, deadline, reset, persistence
and editor-catalog behavior. The 35.2 `WT12A1U_B` record remains parse-only
until its Type 1/2 machine host and connected event response are validated.


Audited IEC wind shells against the local DIN EN IEC 61970-302:2023 draft and indexed IEC standard text. The draft contains RDF fields/associations; IEC Figure 24 additionally supplies the `WindGenType3aIEC` current PI equations, slew limits and transient-reactance source. Its former parameter-only builder remains out of the executable registry pending those equations and their current-source/network integration. Figure 25 Type 3B crowbar realization and Annex D plant reactive equations remain unresolved; those parameter-only builders remain out of the executable registry while canonical parser objects are preserved. Also fixed Type 3 P-control runtime parameter symbol from `thetauscale` to canonical `thetauscale`.


## 2026-10-29 — CGMES IEC Type 1A/1B/2 turbine-side composition

Added a Type 1/2 root composer using canonical `WindTurbineType1or2IEC` associations. Type 1A composes two-mass mechanics with explicit aerodynamic-power input; Type 1B connects pitch-controller `PaeroPu` to drivetrain input; Type 2 additionally connects drivetrain generator speed to rotor-resistance control and unifies measured active power with drivetrain `PagPu`. The root graph is catalogued against a unique converted generator without replacing its primary RMS machine template. Fixed graph traversal to continue through the intermediate `AsynchronousMachineDynamics` reference to the equipment. Remaining external sources are `PagPu`, `UwtPu`, `FwtPu`, and Type 1A `PaeroPu`; the asynchronous electrical machine must be integrated before the entire plant is runnable.


Follow-up source audit found the IEC 61400-27-1:2015 Figure 24 text for `WindGenType3aIEC`: two PI current controllers with `kpc/tic`, asymmetric active/reactive current slew limits (`dipmax`, `diqmax`), and the `xs` transient-reactance source. The prior note that its equations were unavailable was wrong. The builder is still not executable; next implementation must define its current feedback, reference-frame boundary, and host network-current interface from the figure and compose it with Type 3A/Type 4 topology. Figure 25 Type 3B crowbar remains separate and must not be treated as a parameter alias.

## 2026-10-29 — IEC wind QP/QU capability limits

Implemented IEC 61400-27-1:2015 §5.6.5.10 Figure 38 for `WindContQPQULimIEC`.
Conversion orders each of the four RDF lookup curves by `sequence`, maps both
filter time constants, seeds the filters from the associated generator, and
associates the resulting template with that physical device. The equation
graph freezes voltage and active-power measurements during UVRT, then selects
the tighter maximum-Q curve and tighter minimum-Q curve. `PwtPu`, `UwtPu`, and
`FUVRTPu` still require type-3/4 composite wiring. The IEC 61400-1 and
61400-2 editions added to the research set define turbine design requirements;
they are not sources for dynamic-model equations.

Corrected the adjacent source audit: the indexed IEC 61400-27-1:2015 full text
also includes the Figure 35 WT Q controller and Annex D.1 plant Q controller.
Those models are still unfinished, but remain implementation work rather than
being called unsourced or data-only. Figure 35 selector truth tables and full
runtime composition still need to be implemented from that source.

## 2026-10-29 — timed stall switch and WT2G1 record

The timed-pulse editor and catalog paths now round-trip the switch declaration.
Focused procedural, editor, and catalog checks passed (45 tests). A separate
recovery-before-expiry check confirms that the sampled stall pulse stays active
through a short voltage recovery and ends at its original deadline. PSS/E 35.2
Model Library section 17.7 supplies the 19-CON `WT2G1` Type 2 machine record.
Its parser schema retains all machine constants and five power-slip pairs;
electrical equations and a connected Type 2 host remain under review.

Connected the existing WT12A1 governor and WT12T1 shaft as a native mechanical
chain. Blade speed feeds governor droop, governor power becomes turbine
torque through `Pmech/omega_t`, and the induction-machine electrical power
and torque remain explicit inputs. Both one- and two-mass paths have topology
and torque-conversion checks. The induction machine and hidden reactive shunt
are still required for a runnable Type 1/2 plant.

Source audit corrected the chain's WT12A1 speed input from generator speed to
blade-side turbine speed. The PSS/E 35.2 PAGV2 prose and official WT12T1
diagram agree on that connection; the existing standalone and composition
tests pass after the correction. Archived an original induction-machine
equation paper for the WT1G1/WT2G1 electrical-core review and recorded its
double-cage subscript ambiguity. PSS/E's own PAGV2 chapter also establishes
the one-/two-cage `ZSORCE` choices for a future connected machine host.

## 2026-10-29 — WT2E1 rotor-resistance controller

Implemented the three-state WT2E1 control path from PSS/E 35.2 Model Library
section 18.6 and PAGV2 Figure 22.9. It filters machine speed and electrical
power, interpolates the five WT2G1 power-slip points with the documented odd
symmetry, balances a nonzero operating point through an explicit offset, and
limits the PI output without outward integrator windup. Added the direct 35.2
six-CON parser schema and archived the official PowerWorld Type 2 overview.
WT12A1's previously unbounded PI memory also now honors the source's
non-windup stops. The native WT2E1 component remains unbound until a validated
WT2G1 electrical machine supplies speed, power, the curve and initial external
resistance.
The new Type 2 control composition connects WT2E1 to the WT12A1/WT12T1
mechanical chain, sharing generator speed and electrical power. Electrical
torque, rotor-resistance consumption, and the machine's operating-point
offset stay open until the WT2G1 network-facing host is validated.

## 2026-10-29 — unsaturated Type 2 electrical and control core

Implemented a two-flux-state WT2G1 electrical core from the archived
single-cage induction-machine equations and the 35.2 XA/XM/X1/rotor-resistance
parameters. The stator voltage/current equations report generator P/Q and
air-gap electrical torque divided by generator speed, matching the BPA/WECC
shaft torque connection. An analytic Thevenin operating-point seed solves
both flux and stator residuals. The new Type 2 composite closes machine P/Te,
shaft speed and controlled external-resistance fraction around WT12A1/WT12T1/WT2E1.
Nonzero saturation, the source's extra internal allocation, a hidden Q shunt,
power-flow P/Q matching and network injection remain pending before WT2G1 or
WT2E1 can be promoted to reviewed DYR bindings.
The PSS/E Type 2 worked example exposed a scale conflict: WT2E1's `0.05..0.99`
ROTRV bounds exceed the available `R_ROT_MAX-R_ROT_MACH` span. The provisional
interpretation is a fraction of that physical span; the electrical core now
uses that scale and its component/connected equilibrium tests were rerun.
Source-runtime confirmation remains pending before a reviewed binding.

## 2026-10-29 — Type 2 phasor network attachment

Added a `CurrentBalance` host for the unsaturated WT2 chain. It drives the
electrical core from live phasor bus voltage, reports machine P/Q on the
system MVA base, and initializes a fixed hidden reactive shunt from the
power-flow Q difference. The shunt scales with terminal voltage squared.
A connected two-bus RMS test now reaches algebraic projection and reproduces
the solved generator P/Q. A Q-shunt perturbation changes injected Q and bus
voltage, and a short implicit phasor simulation converges. The RMS base
problem now supplies an accepted-boundary no-op hook for phasor problems while
DAE variants retain their manufacturer-session overrides. A restricted
WT2G1 initializer now inverts the five-point power-slip curve and fits the
rotor-resistance fraction to the solved machine-base P. The connected test
starts from fixed 30 MW dispatch and validates the resulting P/Q injection.
The fit requires a monotonic curve and reachable unsaturated operating point;
source DYR activation stays pending saturation, the extra source internal
state, source-run comparisons and broader solver coverage.

## 2026-10-29 — REECA1 signed fault recovery hold

Added the PSS/E 35.2 signed `Thld` voltage-support return paths: positive
`Thld` holds `Iqfrz` after fault clearance, while negative `Thld` remains on
the live `Iqv` branch for the absolute interval. The existing
procedural pickup/dropoff timer supplies an exact expiry; the connected
renewable partial chain now carries its mode state and remapped live-voltage
pickup expression. Isolated transition/persistence and connected polar tests
pass. `Thld2` now samples faulted `Ipmax`, holds it through a separate
exact timed dropoff, and feeds the current limiter in the connected polar
chain. The source-runtime transition sample, REGCA1 high-voltage network
correction and complete source binding remain pending.
The connected partial-chain test also round-trips all three REECA1 hold
procedures through block serialization. Review of the archived WECC Appendix A
flowchart confirmed that REGCA1 high-voltage correction accumulates only
during network iterations and resets at convergence; a static voltage droop
would change the source model and has not been substituted for it.

## 2026-10-29 — Type 2 active-stall network chain

Connected the WT12A1U_B active-stall component to the unsaturated WT2G1
machine, WT12T1 shaft and WT2E1 resistance controller. Mechanical power is
fixed at the machine's initial air-gap torque times initial speed, while live
terminal voltage drives the stall qualification. The current-balance host
accepts this mechanical-controller alternative. The phasor problem now
registers and replays procedural modes, handles exact pulse boundaries, and
resets timer state between event groups. Standalone equilibrium, connected
P/Q projection and short implicit RMS tests pass. Source binding remains
pending saturation, the extra WT2G1 internal state and source trajectory
comparison. A connected two-bus reactive-load pulse now lowers terminal
voltage by about 0.04 pu, qualifies the stall timer, ramps mechanical power
down and clears the mode after voltage recovery; the focused RMS suite passes
with 301 tests and one skip.

## 2026-10-29 — Connected REECA1 fault-clearance hold

Extended the existing polar-network renewable test through a reactive-load
voltage dip and restoration. The live voltage fault flag picks up during the
dip, clears after restoration, and the `Thld` reactive recovery output stays
at `Iqfrz` for its configured interval before returning to zero. Corrected
stale component docstrings: the connected chain already carries the signed
`Thld` and separate `Thld2` procedural holds. Full REECA1 source binding
remains pending on REGCA high-voltage network correction and complete source
behavior.

## 2026-10-29 — Cross-machine compensator DYR layouts

Checked the PSS/E 35.2 Model Library sections 2.1 and 2.3 against the existing
native `CCOMP4A` and `COMPCC` templates. Added release-owned parse-only DYR
schemas for `COMPCC`'s second-machine identifier and four system-base
impedances, and `CCOMP4A`'s three linked bus/machine-ID pairs and seven
constants. Valid and malformed header checks pass; the coverage ledger records
the layouts. Source bindings were initially pending until the linked current
signals and exciter voltage references could be resolved without base changes.

## 2026-10-29 — CPAAUT native auxiliary signal and DYR header

Implemented the two-memory bus-frequency path from the supplied PSS/E 33.10
and 35.2 CPAAUT data sheets: washout, smoothing lag, MW gain and output limits.
Registered the native template and editor entry. The parser now recognizes
the auxiliary-device header and retains device type, signal point, bus and the
five constants. Focused parser/template tests pass. Import binding is pending
because the current DYR assembler owns generator model stacks and has no
auxiliary-device signal-injection interface.

## 2026-10-29 — CPAAUT release-owned auxiliary schemas

Rechecked the 33.10 §12.2 page and 35.2 §12.2 sheet: both specify the same
`IDVX, CPAAUT, IDVT, ISG, ICON(M), CON(J)..CON(J+4)` record. Added an explicit
35.2 auxiliary schema and disabled inherited layouts in profiles 34 and 36,
which lack reviewed sheets. The parser test now asserts the release boundary;
the coverage ledger records matching 33.10/35.2 layouts and retained-unreviewed
34/36 entries. One focused parser test passes. This does not create the
auxiliary signal host: DYR conversion remains pending until the RMS network can
resolve the named target device and route its frequency measurement to the
model's `VAR(L)` output.

## 2026-10-29 — TGOV3 35.2 direct layout

Added the PSS/E 35.2 Model Library section 7.43 eighteen-CON order for
`TGOV3`, including its fast-valving reference constant `PRMAX`. A valid full
record and truncated-record rejection pass. The existing native catalogue
entry is generated and includes external table structure; no source binding
is enabled because its source parameter conversion and initialization have
not been reconciled with that graph.

## 2026-10-29 — TGOV3 fast-valving and flow-curve audit

Reviewed PSS/E 33.10 Model Library pages 7-97–7-98 and 35.2 section 7.43,
pages 406–407. Both define `TI` as runtime VAR `L+1`, with `TA`, `TB` and `TC`
measured from that start time. The 35.2 diagram also shows a nonlinear
intercept-valve-position-to-flow curve: flow reaches 0.8 at valve position
0.3 and approaches 1.0 at full opening. The checked-in TGOV3 template has no
`TI` input or event schedule connection, leaves timer symbols unused, and
substitutes generated fixed tables for the documented flow characteristic.
The adjacent CGMES GovSteamFV3 equation block has a different configurable
governor-valve curve and does not resolve this mapping. Keep TGOV3 native
support unreviewed until the flow characteristic is sourced with enough
precision and the runtime VAR can be connected. No equations were changed.

Added the verified direct 18-CON TGOV3 schema for PSS/E 33.10 section 7.36,
matching the independently documented 35.2 section 7.43 layout. PSS/E 34 is
explicitly left unverified. Both release parser tests pass; native binding
status remains pending.

Added the PSS/E 35.2 section 7.44 direct `TGOV3D` layout with its 21 CONs,
including the three deadband/rating fields after the TGOV3 constants. Full and
truncated-record parser checks pass; native binding remains pending with the
TGOV3 fast-valving runtime and valve-flow curve questions.

Added the exact PSS/E 33.10 section 7.37 `TGOV3DU` wrapper schema. That source
uses five allocation fields (`IC, IT, NC, NS, NV`) because the zero ICON count
is omitted; the parser inserts NI=0 only for this model and release. Full,
truncated, and incorrect-allocation records are checked. This is a parser
schema only and does not activate conversion.

Added source-ordered PSS/E 35.2 parser layouts for `AC9C` (four ICONs, 42 CONs)
and `AC11C` (five ICONs, 36 CONs), with full and truncated-record checks. The
AC11C sheet duplicates the `J+11` index on `VRMIN`; its listed field order is
retained pending source clarification. Neither model has an active DYR binding.

Implemented the AC9C thyristor/chopper power-stage block from the Model Library
35.2 section 6.14 control logic. It preserves the nonzero-SCT thyristor branch,
the two strict chopper thresholds, zero-output region and negative freewheel
feedback. Focused checks cover both thresholds and both stage selections. This
component is not yet composed into a complete AC9C template or DYR binding.

Added the AC9C PID core with the documented proportional, integral, filtered
derivative and VPID output-limit stages. Its input is the pre-summed voltage
error, leaving error routing explicit until the sensed-voltage and limiter
gates are composed. The zero-TDR reduction is accepted only with zero KDR;
equation checks cover derivative memory, integral rate, output clipping and
invalid limits. AC9C remains unbound.

Added the AC9C compensated-voltage transducer from the Model Library 35.2
block diagram. Positive TR retains the first-order sensed-voltage state, while
zero TR reduces directly to ECOMP. Focused equation checks pass; the component
is not yet composed with the PID or connected to AC9C's voltage-error routing.

Added the AC9C field-current PI stage from the same diagram. It accepts the
post-HV/LV-gate error, integrates KIA times that error, and bounds VAVR by
VAMIN/VAMAX. Equation checks cover integration, proportional response, output
clipping and invalid gains or limits. AC9C remains uncomposed and unbound.

Added the AC9C controlled-rectifier bridge block `KA/(1+s*TA)`. The positive-
time state remains unbounded and its output is separately clipped at
VRMIN/VRMAX, matching the source diagram's post-lag limiter; zero TA reduces
to a clipped static gain. Focused checks cover dynamics, clipping and the
algebraic reduction. Full AC9C composition and DYR binding remain pending.

Added the AC9C ``KF/(1+s*TF)`` field-feedback element with an explicit source
input. Positive TF retains the filter state, and zero TF is an exact static
gain with equilibrium initialization checked against that gain. The component
does not assume its still-unresolved exciter-signal connection.

Added the AC9C freewheel-voltage gain and limiter using KFW and the
independently documented VFWMIN/VFWMAX bounds. This source resolves the block
behavior but not the PSS/E 35.2 J+19 `KE` label, which appears at the
VFWMIN position and conflicts with the later exciter-field `KE`. The component
is not mapped to that ambiguous DYR field.

Archived the two SVG diagrams linked from the independent PowerWorld AC9C
reference. They clarify the alternate OEL/UEL/SCL summation and gate positions
and the AC rotating-exciter feedback network. These diagrams add cross-check
evidence, but their gate options are not yet reconciled with the PSS/E 35.2
ICON descriptions; AC9C remains unbound.

Implemented the AC9C rotating-exciter field stage from Model Library 35.2
section 6.14 and independent diagram 2: the ``VE`` state, two-point field
saturation, ``KE``/``KD`` feedback, dynamic field ceiling, ``KC*IFD/VE``
rectifier function, and ``EFD=VE*FEX`` output. ``EFE`` and ``IFD`` remain
explicit ports; focused tests cover equilibrium feedback, saturation, field
output and the dynamic upper stop. Full AC9C signal/gate composition and DYR
binding remain pending.

The initial AC9C partial composition incorrectly added ``VFE`` to selected
``VR`` before the exciter. Rechecking the PSS/E 35.2 Model Library state list
and the archived independent AC9C field-feedback diagram showed that ``VR`` is
the exciter drive and ``VFE`` is fed back with negative sign inside its field
equation. Corrected the composition accordingly. Added a fuller native control
composition in PSS/E state order: sensed terminal voltage, PID integrator and
derivative memory, field-current PI output, controlled-bridge ``VA``, exciter
``VE``, and field-feedback ``VF``. The current PI output feeds the bridge and
power-stage selector; ``VA`` and selected ``VR`` stay distinct. Terminal reference/bias,
post-limiter current error, potential-source voltage, and generator field
current remain explicit host interfaces. Focused AC9C template and parser
checks pass (28 tests). DYR conversion remains disabled: the source repeats
``KE`` at J+19/J+23 with conflicting meanings, and the supplied ICON note does
not fully specify the three limiter positions.

## 2026-10-29 — TGOV2 native template

Added a four-state TGOV2 RMS realization from PSS/E 35.2 Model Library
section 7.42: governor throttle lag with VMAX/VMIN limits, reheat-pressure and
reheat-power lags, direct K fraction, Dt speed damping, and an intercept-valve
state whose piecewise-linear close/reopen schedule uses absolute `TI`,
`TI+TA`, `TI+TB`, and `TI+TC` boundaries. The four boundaries use the existing
startup-handover runtime primitive, including exact solver step splitting.
Matching 33.10 section 7.35 and 35.2 section 7.42 eleven-CON layouts, the
catalog entry, and the generator-bound DYR conversion are enabled. DYR has no
TI constant, so its VAR(L+1) keeps the documented default of zero. Focused
boundary, parser, template, catalog, and real-power-flow initialization checks
pass. PSS/E 34 remains unverified.

Follow-up conversion review added record-time validation for the exact TGOV2
domain implemented by the native block: positive droop and lag times, ordered
throttle bounds, direct fraction in [0,1], and `0 < TA < TB < TC`. The PSS/E
sheet only explicitly marks T1/T3/TT positive; the stricter fast-valving
schedule is a native representability restriction, not a PSS/E source-domain
claim. Invalid schedules now fail during DYR assembly with an explicit reason.
Focused parser, native state/event, and RAW-to-RMS assembly checks pass (7
tests); coverage remains 121/445.

## 2026-10-29 — CGMES Type 3A generator equations and Type 4 composition

Implemented IEC 61400-27-1:2015 Figure 24 / 2020 Figure 22 in
`WindGenType3aIEC`: active/reactive current-reference slew limits, both PI
current controllers, controls/grid frame transforms, internal-voltage
integrators, transient-reactance current-source equations, and terminal
air-gap P/Q. Conversion maps the inherited RDF `dipmax/diqmax/xs` fields and
local `kpc/tic`, and initializes currents and internal voltage from the
associated generator's solved P/Q/U point. Type 4A/4B composition now selects
this generator as an alternative to `WindGenType4IEC`, wires its control-frame
currents and PLL angle through `WindRefFrameRotIEC`, and retains the exact RDF
associations and class fields. When both generator alternatives are configured,
the importer reports the ambiguity and does not choose one. The 2020 diagram
calls reactance `xeqv` while the checked-in RDF schema exposes inherited `xs`;
the schema remains untouched and this edition mismatch is recorded in the
implementation plan. The IEC 61400-1/-2 design references remain catalogued as
background, not equation sources. Syntax compilation passed; tests were not
run in this continuation.

## 2026-10-29 — CGMES wind-plant reactive controller

Implemented IEC 61400-27-1:2015 Annex D.1 in `WindPlantReactiveControlIEC`:
reactive-power, power-factor, UQ-static lookup, and voltage/droop modes; P/Q/U
filters; bounded PI with UVRT and output-limit freeze; lead-lag reference
transfer; and final reference ramp and limits. Conversion maps the canonical
mode enum, all numeric parameters and ordered `qwp` curve points, and seeds
from the associated generator's solved P/Q/U and load-flow power-factor angle.
For the standard's single aggregated turbine configuration, Type 4A/4B
composition connects plant P/Q/U measurements and `XwtRefPu` to the turbine
Figure 35 Q controller. Multi-turbine plants remain parsed without an executable
controller because the current host model has no plant aggregation measurement
equations; plant Q/U references remain explicit host inputs. The CGMES schema
and RMS templates were not changed.

Extended the same single-aggregated-turbine wiring to Type 3B. Its plant P/Q
measurements now come from `WindGenType3bIEC.PagPu/QagPu`, plant voltage comes
from the generator terminal-voltage signal, and the Annex D.1 `XwtRefPu`
output feeds `WindContQIEC`. Type 3 plant reactive control remains unavailable
without the turbine Q controller; multi-turbine aggregation and plant reference
signals remain host responsibilities. The implementation inventory now records
the Type 3B, 4A, and 4B coverage.

## 2026-10-29 — CGMES Type 3B generator and turbine composition

Implemented IEC 61400-27-1:2020 Figure 23/Table 18 in `WindGenType3bIEC`:
voltage-change washout and `tcwdu` duration lookup, crowbar edge/timer state,
`mwtcwp` current-order gating, active/reactive slew limits, `tg` generation
lags, reference-frame current inputs, transient-reactance current injection,
and air-gap P/Q. Conversion maps inherited `dipmax/diqmax/xs`, local
`tg/two/mwtcwp`, and sequence-ordered `tcwdu` rows, seeding from solved
generator P/Q/U. Type 3 composition connects `WindContPType3IEC.IpCmdPu`,
`WindContQIEC.IqCmdPu` and its P/Q/U measurements, `WindRefFrameRotIEC`,
`WindGenType3bIEC.PagPu/QagPu`, and the drivetrain's air-gap-power input.
`IpMaxPu/IqMaxPu/IqMinPu` connect through the sourced Type 3 current limiter.
The sample Figure 23's one-step delay around the timer
comparator is represented by accepted-step rising-edge reset state; exact
equivalence needs checking against a complete IEC implementation. Syntax
compilation and targeted diff checks passed; tests were not run.

## 2026-10-29 — CGMES Type 3 QP/QU limit wiring

Completed the Type 3B side of `WindContQPQULimIEC` Figure 38 composition. The
canonical Type 3 turbine association now resolves the already converted QP/QU
limiter, connects generator `PagPu` and terminal voltage plus the Q controller's
`FUVRTPu`, and routes both dynamic reactive-power limits into `WindContQIEC`.
The limits are also exposed by the composite graph. This closes the Type 3
QP/QU signal path without changing either the generated RDF classes or any RMS
template. Syntax compilation passed; tests were not run.

## 2026-10-29 — CGMES Type 3 current limiter

Implemented both IEC 61400-27-1:2015 Figure 36 branches in
`WindContCurrLimIEC`. The stator-current branch retains its unity active-limit
scale; the total-current branch multiplies the voltage-dependent `ipmax` curve
by `OmegaGenPu`, as described in Figure 36 and §3.3 of the archived
Lorenzo-Bonache et al. comparison. The q-priority selector now depends on the
FRT flag alone, matching the source description that q priority is disabled
outside faults. Type 3 composition wires the P command, Q command, terminal
voltage, FUVRT flag, and drivetrain generator speed into the limiter, then
routes active/reactive ceilings to the P controller and Type 3B generator.
The article PDF, DOI, and exact SHA-256 are catalogued in `SOURCES.md`.
Syntax compilation passed; tests were not run.

## 2026-10-29 — Canonical Dynamics class registry reconciliation

Compared the generated `DY_CLASS_DICT` with the standalone CGMES equation
builder registry: 225 canonical classes, 155 registered builders, no
noncanonical builders, and 70 canonical classes without an individual builder.
Reviewed the no-builder categories: abstract dynamics bases, equipment and
association holders, user-defined/proprietary classes, lookup-table rows, and
composite parent classes must not receive invented standalone equations.
`WindGenType3IEC` parameters are realized by the Type 3A and Type 3B generator
equations, so the RDF parameter class does not require a duplicate template.
Added an explicit classification rule and candidate audit requirement to the
implementation plan. This structural comparison does not prove each equation
or device association complete. No code or RMS template was changed; tests
were not run.

## 2026-10-29 — DEC1A required VANMAX handling

The canonical Dynamics RDF declares `DiscExcContIEEEDEC1A.vanmax` with
cardinality 1..1 and describes it as the `Van` limiter, but does not define a
fallback. Removed the importer’s fabricated 1 pu default. A present numeric
value (including zero) is mapped directly; missing or nonnumeric values retain
the parsed RDF object, emit a specific warning, and suppress runtime template
creation. Replaced the template TODO with this behavior and recorded the RDF
basis in the implementation plan. `py_compile` and `git diff --check` passed;
no tests were run. No RMS template was modified.

## 2026-10-29 — CGMES GGOV acceleration-override retention

Added a CGMES import preflight for `GovCT1` and `GovCT2`: nonzero canonical
`ka` now suppresses runtime block construction and logs that the source
acceleration override requires simulator `DELT`, while the canonical RDF object
remains parsed. Zero-`ka` models still use their existing equation builders.
This prevents the model builder's unsupported-case `ValueError` from aborting
CGMES import and does not approximate the override as a continuous gain. The
source limitation was already documented for PSS/E GGOV1/GGOV2; the CGMES plan
now records the importer behavior. `py_compile` and `git diff --check` passed;
no tests were run. No RMS template was edited.

## 2026-10-29 — ExcAVR4/ExcAVR5 field-current association

Added a dedicated CGMES machine/exciter composer for `ExcAVR4` and `ExcAVR5`.
Both IEC/IEEE realizations consume machine field current `IfdPu`; their previous
shared AVR-family composition connected terminal voltage and field voltage but
left that input at its standalone seed. The new composition connects exciter
`UsPu` to machine terminal voltage, `IfdPu` to the machine field-current
output, and exciter `EfdPu` back to the machine field-voltage input. It requires
an equation-backed detailed machine that exposes `IfdPu`; other variants retain
the standalone exciter and use the existing warning. `py_compile` and
`git diff --check` passed; tests were not run. No RMS template was modified.

## 2026-10-29 — CGMES remaining signal-source audit

Rechecked the remaining synchronous-machine/exciter field-current connection and
canonical OEL association before extending the importer. The simplified direct-
axis machine exposes `IfdPu` only where its equation is defined; the Type F/J
path does not publish the initialization-only current as a dynamic output, so
exciters that require field current correctly remain standalone for that
selector. `OverexcLimIEEE` inherits its `ExcitationSystemDynamics` RDF
association from `OverexcitationLimiterDynamics`, and the DY association graph
can traverse from the limiter through its exciter to the machine. No additional
schema or conversion change was justified by this audit. The IEC 61400-1/-2
PDFs remain design-load references and do not provide the missing Type 1/2
induction-generator equations or system-frequency measurement source. No tests
were run; no RMS template files were edited.

## 2026-10-29 — GovSteamFV2 canonical fast-valving start time

The 2.4.15 Dynamics RDF declares mandatory `GovSteamFV2.ti` as the initial time
when fast valving begins. The generated class, converter, and equation adapter
had omitted it, making the close/reopen curve start at simulation time zero.
Added the exact scalar field and parameter event; the curve now uses
`glob_time - ti`. A 2.4.15 record without finite `ti` is retained with a
diagnostic and no runtime template. The 2020 RDFS omits this property, so its
legacy time-zero behavior remains supported. Updated the implementation row.
No RMS template files were edited; tests were not run.

The same source check corrected the active canonical-schema inventory: the six
previously named wind field sets match the local 2020 RDFS, but a comparison
against the 2016 2.4.15 RDF found 30 local-field-set differences across 211
overlapping classes. The shared class registry therefore mixes edition
contracts; the plan now calls for version-aware Dynamics class/association
selection instead of global field renames.

The active PTIST inventory also overstated the remaining tap-table gap. Figure
150/151's sourced tables are already evaluated in the PTIST1/PTIST3 blocks;
PTIST1 takes its table input from its own phase-compensated signal, and PTIST3
still awaits the sampled averaging/limiter signal plus periodic sample/count
state. Corrected the class rows; those discrete scheduling gaps remain open.

## 2026-10-29 — synchronous equivalent-circuit import fallback

Closed a focused importer gap for `SynchronousMachineEquivalentCircuit`: EA880
conversion now applies the EA848 d-axis saturation pair to omitted q-axis
values, and declines conversion when neither axis provides those required
values. The class remains canonical RDF parameter data and maps into the
existing zero-Canay round-rotor subtransient equations; no duplicate model
template was added. An assert-based conversion-plus-template construction
self-check and Python compilation passed. The IEC 61400-1/-2 PDFs were already
archived and remain design-context sources, not dynamic-equation references.

## 2026-10-29 — PssPTIST3 sampled stages source limit

Inspected IEC 61970-302:2023 Figure 151 and the PSS/E 35.2 PTIST3 model-library
description. The IEC figure leaves averaging and limit functions as black boxes;
the model library gives NAV bypass threshold and NCL/NCR activation/reset
counts but not complete sample-by-sample transitions. Kept these stages
unimplemented and added a model TODO stating the missing equation evidence.
Existing speed/power/controller sample delays and the tap table remain wired.

## 2026-10-29 — PssPTIST3 averaging and time-at-limit states

Implemented the Figure 151 sampled output stages using the PSS/E 35.2
Application Guide §17.7.8 behavior: NAV-sized click averaging, ATHRES bypass
with ring reset, consecutive LTHRES click counting, and an NCR-click ramp back
to nominal output after NCL. The digital DL and analog AL branches now apply
their own limits. Added a serializable procedural logic entry with exact `dtc`
event scheduling and same-timestamp protection; removed the `LimitedSignalPu`
host port and the importer warning. Focused assertions cover ring averaging,
transient bypass/reset, the count/ramp sequence, serialization, and the built
template's ports; Python compilation passed. Broad test suites were not run.

## 2026-10-29 — GovHydroWEH selector and water-column equation

Compared the CGMES model block with IEC 61970-302:2023-06 Figure 72 (printed
page 185). Corrected `feedbackSignal=true` to select zero electrical-power
feedback and PID-output gate feedback; the false branch selects filtered Pe and
gate-position feedback. Corrected the water-column state to integrate `H0-h`
through `1/TW`, as drawn, instead of applying an extra factor of two. Updated
the dynamic-model inventory to cite the IEC figure and list limiter transitions
and nonmatching bases as remaining checks. No test suite was run.

Followed Figure 72's `td >= 0` parameter contract through the derivative
controller: the exact `td=0, kd=0` branch now emits zero derivative output and
retains the canonical `td` event. `td=0, kd!=0` remains unsupported because the
equation becomes an ideal differentiator, which the current RMS block graph
cannot represent. The inventory records this engine limit; compilation and
scoped whitespace checks passed, with no tests run.

The importer now detects that unsupported `td=0, kd!=0` combination before
template construction, records a diagnostic, retains the CGMES RDF object, and
continues converting other models instead of propagating the builder error.

## 2026-10-29 — LoadMotor mechanical speed law

IEC 61970-302:2023-06 Figure 179 and its parameter note specify mechanical
power as `Pm0*speed**d`. Updated the CGMES LoadMotor adapter to implement the
corresponding torque law `Tload=TLoad0*speed**(d-1)`, preserve canonical `d` as
that exponent, and force the shared machine's unrelated rotor-damping event to
zero. `TLoad0` remains an aggregate initialization input; `lfac` defines the
motor base loading ratio and is not treated as shaft torque. No RMS template
was changed. Python compilation and scoped whitespace checks passed; tests
were not run. Pfrac/static remainder, capacitor initialization, and electrical
network coupling remain open.

## 2026-10-29 — LoadMotor undervoltage breaker sequence

Implemented the IEC 61970-302:2023-06 Figure 179 `LoadMotor` voltage trip
sequence using existing procedural logic: undervoltage pickup below `vt` must
persist for `tv`, then the breaker command is delayed by `tbkr` and latched.
The model exposes terminal `Vm` and `BreakerOpen` for parent composition. The
motor electrical equations are not yet gated by the breaker state; aggregate
load composition must consume that output to disconnect the motor current and
share the solved load with its static remainder. The supplied IEC 61400-1/-2
PDFs are already archived and indexed; they cover turbine design requirements,
not the IEC 61400-27 electrical dynamic model equations. Python compilation
and whitespace checks passed; tests were not run.

## 2026-10-29 — LoadMotor RMS terminal voltage boundary

The shared fifth-order induction equations take synchronous-frame `Vd/Vq`,
while RMS bus models expose polar `Vm/Va`. The CGMES LoadMotor adapter now
projects the bus voltage into that frame using the established machine
convention (`Vd = -Vm*sin(Va)`, `Vq = Vm*cos(Va)`) and publishes `Vm/Va` as
physical bus references. This makes the child equations connectable by the RMS
bus linker without changing the shared RMS machine templates. `LoadAggregate`
composition still needs steady motor operating-point initialization, motor
MVA-base conversion, static remainder and capacitor reconciliation, and use of
the breaker latch to gate its electrical injection. Python compilation and
whitespace checks passed; tests were not run.

## 2026-10-29 — LoadMotor required data and torque-base correction

IEC 61970-302:2023 Table 624 requires numeric `ls`, `lp`, and `lpp`; conversion
now retains a `LoadMotor` RDF record with a diagnostic if any are missing,
instead of creating a runtime block with undefined machine reactances. Figure
179's `lfac` is the ratio of initial electrical P to motor MVA base, not a
shaft-torque value, so the prior `TLoad0=lfac` seed was removed. Mechanical
torque remains an explicit `TLoad0` input for the aggregate operating-point
initializer. The source-defined one-cage conditions (`lpp=0`, `lpp=lp`, or
`tppo=0`) now reduce the model by aliasing subtransient fluxes to transient
fluxes, substituting `lpp` with `lp` in the equations, and removing the duplicate
state equations; the canonical `lpp` event remains preserved. Python compilation
and whitespace checks passed; tests were not run.

## 2026-10-29 — LoadAggregate composition audit

Checked the canonical 2.4.15 Dynamics RDF and EA `LoadMotor` note against the
CGMES converter and RMS phasor load initialization path. The schema associates
one `LoadStatic` and one `LoadMotor` through `LoadAggregate`; the EA note says
`pfrac` replaces a share of constant-P, the remainder stays on `LoadStatic`,
and a terminal capacitor reconciles motor Q when required. The importer can
resolve these child records to their physical EnergyConsumer, but the runtime
device API allows one load template and the phasor path seeds one solved device
injection. Joining the existing child blocks without a new aggregate injection
and solved operating-point initialization would double-count power and leave
motor states uninitialized. Updated the implementation plan to keep this
family open with the concrete runtime work listed; no speculative equations or
RMS template changes were made. No tests were run.

## 2026-10-29 — GNLD mandatory fields

The 2.4.15 Dynamics RDF and released CGMES 3.0 Dynamics vocabulary both mark
`genericNonLinearLoadModelType`, `tp`, `tq`, `ls`, `lt`, `bs`, and `bt` as
required. The importer previously defaulted absent `tp/tq` to zero, then built
an equation graph; a missing model kind could instead produce an equation-less
template. Conversion now retains the RDF record and reports the missing or
nonfinite required fields, and the direct builder rejects an absent or
unsupported enum. No `LoadStatic.pt/qt` share behavior was inferred: the
2.4.15 association puts those values on the static child of `LoadAggregate`,
which still needs a group-aware composite injection to combine correctly with
GNLD. No tests were run.

## 2026-10-29 — LoadMotor breaker gates terminal P/Q

The standalone CGMES `LoadMotor` template already built the Figure 179
undervoltage timer and latched `BreakerOpen`, but its machine P/Q outputs did
not use that state. The template now multiplies both terminal power outputs by
the breaker-closed state and uses the gated expressions as their initial seeds.
Before a trip, the multiplier is one, preserving the induction-machine
operating point; after the latch opens, this motor contributes zero P and Q to
its eventual aggregate-load connection. The `LoadAggregate` plan now records
this gate as implemented while keeping static-share composition, solved motor
initialization, MVA-base conversion, and capacitor Q compensation open. No RMS
template was changed and no tests were run.

## 2026-10-29 — LoadAggregate phasor attachment path correction

Traced `RmsProblemTemplate.get_load_injection_data` and the phasor DAE's
injection assembly and per-device `P/Q` reference binding. Load-flow power is
used to seed the initialization residual; runtime load injection is assembled
from the single `Load.rms_model` block. A CGMES aggregate can therefore replace
the child `LoadStatic` device template with one composite that sums the static
remainder and motor electrical outputs without adding another network
injection. Corrected the implementation plan: no new solver/network interface
is required for this association. Remaining work is the CGMES composite,
steady-state motor initialization on motor base, Pfrac allocation, and exact
reactive remainder/capacitor behavior. No solver or RMS template was changed;
no tests were run.

## 2026-10-29 — CGMES LoadAggregate motor composition

Wired canonical `LoadAggregate` → `LoadStatic`/`LoadMotor` → `EnergyConsumer`
associations into one runtime load P/Q template. The importer defers direct
`LoadStatic` attachment for aggregate-owned records, solves the high-speed
one-/two-cage induction operating point from the solved bus voltage and `lfac`,
seeds the motor flux/current/speed/torque values, converts motor MVA-base power
to system base, applies `pfrac` to the static P branch, consumes the existing
breaker-gated motor outputs, and reconciles Q through static remainder or a
voltage-squared capacitor contribution. Missing parameters or an unavailable
operating point leave the physical load untouched and emit a diagnostic. The
static model's frequency-deviation port remains unresolved because the phasor
bus API does not expose a solved frequency signal. The 2.4.15 RDF association
allows either child to be absent: static-only is attached directly, combined
loads use both blocks, and motor-only requires `pfrac=1` while preserving the
constant-Q remainder. Python compilation and
`git diff --check` passed; tests were not run.

## 2026-10-29 — DEC2A remote-trigger contract audit

Checked the canonical `RemoteSignalKind` enumeration in the 2.4.15 RDF and
generated schema. It contains remote bus voltage/frequency/current measurements
but no discrete event or trigger kind. The DEC2A `RemoteInputSignal` association
therefore cannot supply the `TriggerPu` input; keep that signal as an explicit
host event input, inactive by default when no runtime event source exists. The
freeze threshold also remains host-owned because the canonical class has no
numeric threshold property. No equations changed.

## 2026-10-29 — Type 4 wind network-current and protection boundary

Connected the Type 4A/4B composed grid-frame current outputs to the phasor RMS
solver's existing generator `Ir`/`Ii` external mappings. The bridge scales
generator-base current by `Generator.Snom / MultiCircuit.Sbase`; when the
composed IEC Figure 39 protection relay exists, its retained `FOCB` latch gates
the network current to zero. For the non-internal-frame generator, the same
gated current feeds its current-based power equations. This closes the
previously missing Type 4 network-current association without changing an RMS
template or the canonical Dynamics RDF. The IEEE/IEC design PDFs do not supply
the separate Figure 40 waveform frequency estimator, so `FwtPu` remains a host
input. Python compilation and `git diff --check` passed; tests were not run.

## 2026-10-29 — Type 3B wind network-current boundary

Completed the parallel network-current bridge for the Type 3B composite. Its
IEC Figure 23 grid-frame `IrePu/IimPu` generator currents now map to the
phasor RMS solver's `Ir/Ii` generator-injection ports after conversion from
generator MVA base to system MVA base. The inherited `WindProtectionIEC`
association now supplies terminal voltage to Figure 39; its `FOCB` latch gates
network current and gates `PagPu/QagPu` measurements and the drivetrain
air-gap-power transfer. The physical Generator remains the composite owner.
Missing/invalid bases leave the dynamic equations retained but omit the
network-current mapping and are reported in the conversion diagnostic. Type
1/2 induction-machine network ports remain open. No RMS template or RDF class
changed.

## 2026-10-29 — GovHydroDD zero-filter derivative topology

Replaced the `TF=0` zero-output approximation with the exact derivative limit of
Figure 70's filtered speed signal. With positive `TD`, the first and second
speed derivatives are expressed from the filter state equation and the
piecewise-linear deadband input derivative. With `TD=0`, the first derivative
uses the existing machine `OmegaDerivativePu` connection. When both times are
zero and `K2` is nonzero, the template exposes
`DeadbandedSpeedAccelerationPu`; conversion retains the equation block and
reports that the machine graph has no acceleration output to associate. The
`eps` static-deadband fidelity gap remains open. No tests were run.

## 2026-10-29 — Hydro speed deadband hysteresis

IEC 61970-302 Figure 57 note 5 and Figure 58 note 2, GovHydroPID Figure 69
note 4, and the local EA GovSteam1 speed-deadband plot define the same retained
positive/negative speed characteristic: pickup occurs at `db1+eps`, dropout at
`db1`, and the active branch is offset by `db1`. Added one CGMES helper using
existing procedural flip-flop modes and wired it into GovHydro2, GovHydro3, and
GovHydroPID with their Hz-to-pu conversion. The parser's existing model and
physical-machine associations are unchanged. Updated the implementation
inventory. Python compilation and scoped whitespace checks passed; no tests were
run, so mode transitions and their composed initialization remain unverified.

## 2026-10-29 — Extended sourced governor hysteresis and HydroDD TF rule

IEC 61970-302:2023-06 Figure 50 note 3, Figure 63 notes 1/4, Figure 71
note 2, together with the Figure 57/58/69 notes and local EA `EA995.htm` /
`EA996.png`, provide explicit source rules for the shared intentional speed
deadband and its hysteresis. Wired the retained positive/negative modes into
GovGAST1, GovHydroDD, and GovHydroR in addition to GovHydro2/3/PID. GovHydroR
and GovGAST1 now receive circuit nominal frequency through parser parameter
mapping for the canonical Hz thresholds.

Corrected GovHydroDD `TF=0`: Figure 63 note 1 specifies `TF=4*integration
step` when K1/K2 is active, so the corresponding two washout memories use a
solver-owned `IntegrationStepSec` event parameter. All four RMS backends bind
that parameter to `RmsOptions.time_step`, and conversion no longer reports it
as an unresolved device input. The 61400-1:2005+AMD1:2010 and 61400-2:2013 full
PDFs were already present in `sources/` and indexed in `SOURCES.md`; the
15-page previews were removed. No tests were run.

## 2026-10-29 — GovGAST1 idle-flow curve alignment

Re-read the archived IEC 61970-302:2023-06 Figure 50 at full resolution. The
integrator output is total fuel flow; `FIDLE` is subtracted before the T2
lead-lag, whose net-flow output feeds both the Gv/Pgv curve and the T3 filter.
The T3 feedback is differenced from `LMAX`, multiplied by `KT`, and combined
with `FIDLE+LMAX` at the valve selector; it is not a final-power clamp. The
RDF PRef initializer now adds `fidle` to the curve-derived net-flow target.
The `Dv>Loadinc` transition now uses an exact strict comparison. The previous
GovGAST1 residual assertion predates these equation changes and does not
validate the current graph; the inventory now marks it open pending a rerun.
Figure 50 note 2 says the nonlinear curve is bypassed only when all GV and PGV
entries are zero. The builder and PRef inversion previously treated any
`Gv1=0` curve as linear; both now retain nonlinear curves beginning at `(0,0)`.
UnderexcLimIEEE2 zero-voltage TODO names its actual limitation: IEEE 421.5-2005
§10.2 leaves `P/V**n` undefined at exactly zero filtered voltage, so the finite
denominator remains a localized numerical fallback rather than a claimed
standard equation. Python compilation and scoped staged whitespace checks
passed; no tests were run.

## 2026-10-29 — GovHydro2 assumed curve endpoints

IEC 61970-302 Figure 55 note 3 and the local CGMES GovHydro2 EA diagram
(`EA929.htm`) specify up to six gate/power points with `(0,0)` and `(1,1)`
assumed, and the linear default when `Gv1<=0`. The equation previously held
power constant outside the supplied points. The runtime curve and operating-
point inverse now interpolate through both assumed endpoints, support a
contiguous prefix of up to six configured pairs, and validate active points in
the normalized `[0,1]` range. No RMS templates changed. Python compilation and
scoped whitespace checks passed; no tests were run.


## 2026-10-29 — GovHydro4 turbine curve continuations

The local CGMES EA page `EA969.htm` and diagrams `EA994.png`/`EA1000.png`
define the GovHydro4 curve: use the first two points to extrapolate below
`Gv0`, interpolate the five supplied segments, and join the final point to
`(1,1)`. The runtime equation, the operating-point curve evaluation, and the
importer's curve inversion now use that same characteristic. The Kaplan blade
seed now matches its gate-following default when all BGV values are zero. No RMS
templates changed. Python compilation and scoped whitespace checks passed; no
tests were run.


## 2026-10-29 — GovHydro3 curve endpoints and Pmax scaling

The local GovHydro3 EA note (`EA1018.htm`) and diagram (`EA932.png`) specify up
to six points between assumed `(0,0)`/`(1,1)` endpoints, scale curve input and
output when `Pmax>1`, use the straight-line default for negative `Gv1` or an
all-zero curve, and bound the output to `[0,1]` before Pmax scaling. The runtime
curve, operating-point evaluation, inverse, and both importer initialization
paths now share those rules; custom points may occupy a zero-padded prefix. The
inventory records that the earlier PID residual assertion predates these
changes. No RMS templates changed. Python compilation and scoped whitespace
checks are pending; no tests were run.


## 2026-10-29 — GovHydroPID zero-TF derivative

The local GovHydroPID EA note (`EA1023.htm`) and diagram (`EA940.png`) state
that `TF=0` bypasses the washout only when `Kd=0`; with nonzero `Kd`, use
`TF=4*integration step`. GovHydroPID now retains the derivative washout with
that effective time constant and a solver-owned integration-step event. The
existing four-backend binding resolves it from `RmsOptions.time_step`. The
inventory now distinguishes this equation fix from the remaining base and
limiter-transition checks. No RMS templates changed. Python compilation and
scoped whitespace checks are pending; no tests were run.


The same EA note defines the GovHydroPID characteristic: up to six points
between assumed `(0,0)`/`(1,1)` endpoints, both axes scaled by `Pmax`, and a
linear default for negative `Gv1` or all-zero point data. Runtime equations,
operating-point evaluation, and curve inversion now share this behavior and
accept trailing zero-padded pairs. The previous constant-power residual checks
predate these changes. Python compilation and scoped whitespace checks are
pending; no tests were run.

## 2026-10-29 — CGMES steam governor focused checks

The composed `GovSteamFV4` test confirms the imported interior operating point
has zero initial DAE residual and does not trigger the converter's
bound-infeasibility diagnostic. Active controller/valve-limit cases remain
open. That run exposed missing `GovCT1`/`GovCT2` imports in the shared CGMES
converter's type dispatch; adding the canonical class imports restored both
governor conversion paths. The `GovCT2` test also asserted an obsolete `teng`
rejection although a source-backed accepted-sample fuel delay is implemented.
It now verifies that nonzero delay creates the expected `TimeDelayLogic`;
runtime delay trajectory verification remains open. The focused FV4/GovCT
checks passed (6 tests). No RMS templates changed.


## 2026-10-29 — CGMES 2.4.15 Type 3A composition

A focused import test now builds the canonical 2.4.15
`WindGenTurbineType3aIEC` graph, resolves its `PowerElectronicsConnection` to
the physical generator, and composes `WindAeroLinearIEC`, `WindMechIEC`, and
the current-source equations with zero initialized DAE residual. The versioned
RDF has no frame-rotation association, so the composer connects terminal
voltage angle to the Type 3A controller-angle input; other Type 3 paths retain
their explicit reference-frame requirement. The test exposed an undefined
`PagPu` drivetrain input in the shared composition helper; it is now resolved
from the mechanical block and connected to generator air-gap power. Current
limit and controller-rich Type 3A cases remain open. No RMS templates changed.


## 2026-10-29 — CGMES Type 3B current-source composition

A Type 3B 3.0.0 import check now composes the canonical turbine root, `WindGenType3bIEC`,
`WindAeroOneDimIEC`, `WindMechIEC`, and `WindRefFrameRotIEC` through the physical
`PowerElectronicsConnection`; the generator network-current boundary is present and
the initialized DAE residuals are zero. Figure 23's `xeqv` is retained for the
current-command calculation. The current-source output injects the filtered,
frame-rotated current, so the previous extra terminal `V/xeqv` drop was removed.
The two focused Type 3A and Type 3B import checks passed. The supplied IEC
61400-1/-2 documents remain design-load context, not electrical dynamic-equation
sources. The Type 3B crowbar timing still needs verification against a complete
standard edition. No RMS templates changed.


## 2026-10-29 — CGMES 2.4.15 Type 3B field and dispatch

The local 2.4.15 RDFS confirms `fducw` has required multiplicity `1..1` and
datatype `Simple_Float`, while its EA description calls it a crowbar duration
lookup function; no serialized sample-array contract is defined. Conversion
now selects the shared Type 3B current-source equations for the canonical
`WindGenTurbineType3bIEC` class when `mwtcwp=false`. When crowbar is enabled,
the RDF object is retained with an explicit diagnostic rather than treating
`fducw` as a constant or importing the 3.0 lookup table. The 2.4.15 root now
composes `WindAeroLinearIEC`, `WindMechIEC`, and its generator through the
equipment association, rotates current commands with terminal `Va` because
this schema has no separate PLL association, and maps generator current onto
the system-base network boundary. The residual check passes at the solved
operating point. A shared no-template conversion guard was added after the
focused regression caught parameter-copy code dereferencing a deliberately
absent template. IEC 61400-1/-2 remain design-load context, not dynamic-equation
sources; no RMS templates changed.

The disabled-crowbar Type 3B composition regression now also uses a nonzero
terminal angle (0.2 rad); its zero-initial-residual check passes, exercising
the 2.4.15 direct-Va current rotation instead of only the zero-angle case.
The 3.0 PLL composite passes the same nonzero-angle residual check. A registry
recount found 157 standalone-builder entries: 155 match the shared 2020 schema,
and two are 2.4.15-specific keys (`WindAeroLinearIEC` and
`WindGenTurbineType3aIEC`). The inventory count is corrected; the 69 shared
classes without builders remain classified as non-standalone RDF/data or
composition roles.
The same audit found three builder-backed load classes missing from the
per-model RMS comparison table; entries for `LoadComposite`,
`LoadGenericNonLinear`, and `LoadMotor` were added. The inventory check now
finds all 155 shared-schema builder classes and all 69 no-builder classes by
name, with zero unlisted.
The matching plan task to inventory IEC wind and PSS/controller classes by
sourced model topology is now checked off; individual class rows retain the
equation, mapping, and remaining signal status.

## 2026-10-29 — Correction: IEC Type 3B reactance terms

Reviewing IEC 61400-27-1:2020 Figure 23 showed the prior note above was wrong:
the sourced Type 3B equations retain `-Vim/xs` in real current and `+Vre/xs`
in imaginary current after the current-generation lag. The template and
solved current-command initialization now include both terms. The 3.0 PLL
frame initial conditions are seeded from the generator's rotated current
commands; the 3.0 composite and the 2.4.15 composite focused residual checks
pass. The historical earlier entry is preserved as a record of the incorrect
interpretation and is superseded by this correction.

## 2026-10-29 — AC6A/ESAC6A source record layouts

Added PSS/E 35.2 parser schemas for `AC6A` and `ESAC6A` using the 23 fields
explicitly listed in sections 6.6 and 6.30. The AC6A sample record ends at
`J+20`, although its table and the ESAC6A table continue through `J+22`; the
schema follows the explicit table. Full and truncated-record checks pass. This
preserves DYR data only: AC6A and ESAC6A remain unbound because their different
non-windup behavior has not yet been reconciled with the native equations.
Profiles 33 and 34 remain unreviewed.

## 2026-10-29 — AC6A and ESAC6A native exciter kernels

Replaced the generated AC6A graph with a parameterized five-state brushless
realization and added a separate ESAC6A catalogue builder. The 33.10
ESAC6A/USAC6AU sheet supplies the voltage-regulator, feedback, field and
rectifier signal path; the PSS/E 35.2 notes distinguish the revised 2005
AC6A limiter from the original ESAC6A. The native graphs therefore use separate
second-stage memory equations: output-tracking bounded memory for AC6A and an
ordinary lag state followed by the output clip for ESAC6A. Both construct with
five inputs, three outputs and five states; direct equilibrium residual checks
are below 2e-14. Five focused native/parser tests pass.

This does not promote either source binding. The legacy ESAC6A non-windup
realization, external limiter combination and full machine attachment still
need equation-level and connected initialization review. The 33.10 USAC6AU
wrapper, 34 and provisional 36 are not inferred from the 35.2 direct records.

## 2026-10-29 — AC6A source signal placement correction

Compared the native graph directly with the supplied 33.10 USAC6AU figure on
printed page 6-145 and PSS/E 35.2 PAGV2 Figure 24.38. Corrected UEL to enter
the reference summer separately from `VS = VOTHSG + VOEL`, and moved the
field-current feedback subtraction to after the bounded regulator stage and
before terminal-scaled forcing limits. PAGV2 Figure 24.38 confirms AC6A's
output-tracking non-windup memory equation. Native tests check the distinct
limiter states, source signal placement and equilibrium residuals; all focused
AC6A/parser/persistence checks pass (143 tests). ESAC6A's original non-windup
state algorithm and full DYR machine/limiter attachment remain unresolved, so
neither source binding is promoted.

## 2026-10-29 — OEL2C source record layout

Added the PSS/E 35.2 ModelLibrary section 5.4 layout for OEL2C: two ICON
selectors (`INPUT`, `SW1`) and all 41 CONs in table order. The focused parser
regression accepts the complete record and rejects a truncated one. Regenerated
coverage now records this release layout, while OEL2C stays pending because
input selection, timer behavior and VOEL attachment are not yet reviewed as a
complete machine assembly. The native template already routes its `SW1`
parameter through the fixed/inverse rate branch. Source comparison found its
declared measured-signal input unused by the filter; the filter now uses that
input, with a regression checking the equation dependency. Efd/Ifd/VFE source
selection, timer behavior and VOEL exciter attachment still need implementation.
Both focused OEL2C tests pass; the live coverage check reports 123/445 reviewed
bindings, 322 pending and 159 native catalogue entries.

The 35.2 assignment sheet encodes the `SW1` ICON as 1=fixed and 2=inverse,
while the block equations use 0=fixed and nonzero=inverse. Import must translate
between these encodings. The appended `IFDRATED` DYR field is not part of the
IEEE 421.5 OEL2C block equations. Added it to the native event parameter set
so the PSS/E record value can be retained, but do not infer automatic `KSCALE`
behavior from other simulators without a PSS/E-specific source. The three
focused OEL2C parser/template checks pass; coverage remains 123/445.

## 2026-10-29 — AC6A direct 35.2 binding

Added the restricted AC6A source binding to the existing five-state native
realization. All 23 source constants map into the native builder, and the
importer connects machine field forcing, voltage sensing, terminal-scaled
limits, field current, PSS supplementary voltage and the separate additive UEL
signal. The reference input is held at its calculated power-flow operating
point after standalone input guesses are removed. Connected GENROU residual
checks pass with no auxiliary controls and with PSS3B plus MNLEX1. The binding
is 35.2-only; ESAC6A's original non-windup state path, OEL2C attachment and
33/34 layouts remain pending. Coverage is now 123/445 reviewed, 322 pending,
with 159 native catalogue entries.

## 2026-10-29 — PSS6C source record layout

Added the PSS/E 35.2 ModelLibrary section 3.13 schema for PSS6C's four ICONs
and 30 CONs, plus a regression for exact field order, release ownership and
truncated-record rejection. The native template exists, but its source selector
mapping, remote-bus measurements and initialization have not yet been reviewed;
PSS6C therefore remains pending and the reviewed-binding count is unchanged.

## 2026-10-29 — GovCT1/GovCT2 acceleration limiters

Implemented the nonzero `ka` branches in the CGMES `GovCT1` and `GovCT2`
adapters from IEC 61970-302:2023 Figures 47/48 (GovCT1 PDF page 135) and IEEE
PES-TR1 §3.1.2.3. Machine `OmegaDerivativePu` feeds the `Ta` acceleration
filter; `Ka` integrates the `Aset` error into a fuel offset bounded to the
normal/load request, so the inactive limiter tracks the current request.
GovCT2 retains its separate frequency-dependent ceiling in the same low-value
selection. The machine/governor composite consumes the physical acceleration
input. Focused checks cover all feedback modes, transport/acceleration branches
and both composed equilibrium residuals: 6 passed. Frequency-ceiling
transitions and nonzero derivative-governor trajectories remain open.

## 2026-10-29 — OEL2C restricted PSS/E binding

Connected the 35.2 OEL2C record to the native eight-state limiter: all 41 CONs
map to native parameters, `SW1` translates from source ICON 1/2 to block 0/1,
and `INPUT` selects Efd, Ifd or VFE. VOEL is summed into the reviewed AC6A and
ESAC6A supplementary-voltage port; other exciters are rejected. OEL2C timer
expressions now use the RMS reserved `glob_time` symbol. Focused parser, source
mapping and assembled-conversion checks pass. Coverage is 124/445. `IFDRATED`
is retained, but its PSS/E-specific relationship to `KSCALE`, event-driven
timer initialization, and 33/34 record layouts remain unverified.

## 2026-10-29 — WindGenType4IEC import coverage

Added a focused Type 4A fixture using the canonical `WindGenType4IEC` equation
class rather than its `WindGenType3aIEC` alternative. It checks that
`dipmax`, `diqmax`, `diqmin`, and `tg` reach runtime parameter events and that
the composed graph is attached to the associated physical generator with
system-current outputs. The focused check passes (1 test). A trial composed
residual assertion exposed a nonzero `IpCmdPu` residual in this fixture, so
Type 4A steady-state initialization remains explicitly unverified and is
recorded in the implementation plan. No RMS template was modified.

## 2026-10-29 — ExcIEEEST3A nonzero-TA branch check

Replaced the stale test expectation that rejected nonzero `ta` with a focused
equation-structure assertion for the CGMES-owned regulator state, its `TA`
differential term, and the `VRMIN`/`VRMAX` output clamp. The focused check passes
for both zero- and nonzero-`ta` construction. The assembled transient response
still needs comparison against a sourced reference trajectory; no RMS template
was modified.

## 2026-10-29 — Type 4A current-command residual correction

Supersedes the earlier Type 4A residual note above: the composed residual
assertion now passes after separating the Figure 33 P-controller command from
the Figure 36 current-limit output. `IpCmdPu` is formed from `PordPu` and
filtered voltage; `IpMaxPu` feeds the generator current-limit input. The
implementation plan records the corrected topology and passing initialized
residual. No RMS template was modified in this CGMES correction.

## 2026-10-29 — ExcIEEEST3A nonzero-load initialization

Extended the imported `ExcIEEEST3A` machine-composition check to use nonzero
`ta=0.1 s` and a solved `P=0.5 pu`, `Q=0.2 pu` point. The full composed graph's
initial state, algebraic, and differential residual assertions pass, including
the added regulator state. The source-backed transient trajectory comparison
remains open; no RMS template was modified.

## 2026-10-29 — GovGAST1 corrected-graph equilibrium check

Reran the composed GovGAST1 initial DAE residual assertion after the FIDLE,
T3-feedback, and curve-default corrections. The focused check passes with
`kt=0.5`, nonzero `fidle`, and the nonlinear six-point curve active from
`(0,0)`. The inventory now records the current residual evidence; active
rate-limit transitions and transient response remain open. No RMS template was
modified.

## 2026-10-29 — GovGAST1 valve-rate limiter composition

Extended the focused GAST_GE import check to inspect the associated valve
state's derivative after machine composition. It includes `RMAX`, `LTRATE`,
and `LOADINC`, confirming both rate bounds and the valve-average selector are
retained in the runtime graph. The initialized equilibrium remains zero with
nonzero `kt`; actual threshold-crossing rate trajectories remain unverified.

## 2026-10-29 — GovGAST1 exact valve-rate threshold

Replaced the generic symbolic `<=` comparison in the GAST_GE opening-rate
selector because its expression conversion adds a fixed `1e-6` bias. The
source specifies a strict `Dv>LOADINC` condition for selecting `LTRATE`, so
the CGMES equation now uses the exact Heaviside boundary: `RMAX` applies below
and at the threshold, and `LTRATE` above it. A focused symbolic rate-equation
evaluation covers all three points and passes; full transient response remains
unverified.

## 2026-10-29 — PSS6C restricted 35.2 binding

Mapped the 30 ModelLibrary section 3.13 CONs and four ICONs to the native
PSS6C template. The importer supports local rotor-speed deviation and
machine-base electrical power on either channel; it applies the two input
limit pairs, converts system-base electrical power to MBASE pu, and seeds the
transducer states from the selected/limited steady input. Other selectors and
remote buses are explicitly rejected because this RMS signal path does not yet
provide reviewed bus frequency, acceleration or voltage-derivative signals.
Four connected GENROU+AC6A equilibrium combinations pass. Coverage is
125/445; 33/34 layouts remain unverified.

## 2026-10-29 — CIMTR 35.2 direct record contracts

Added release-owned parser schemas for CIMTR1–CIMTR4 from Model Library 35.2
sections 1.4–1.7. The contracts preserve the shared machine constants, the
generator SWITCH versus motor damping D, and the CIMTR3/CIMTR4 starting-power
tail. Focused parser tests cover all four orders, release ownership and a
truncated CIMTR3 record. These schemas do not promote the bindings: the current
catalogue kernels remain generic and do not yet implement the documented
source-specific saturation, equivalent-circuit conversion and initialization.

## 2026-10-29 — MAXEX2 35.2 direct record contract

Added the Model Library 35.2 section 5.3 schema for MAXEX2's single mode ICON
and ten ordered constants. Focused tests verify the mode, positional values and
truncated-record rejection (`2 passed`). The native MAXEX2 catalogue graph does
not implement the documented reset integrator/contact behavior, so no source
binding was added. Regenerated and checked the coverage ledger: 126/445 reviewed,
319 pending, 159 native entries.

Follow-up audit against the supplied PSS/E 33.10 §5.2 page confirms the graph
cannot be parameter-bound as written: it embeds `IFDRATED=2.6355`, fixed
1.1/1.2/1.5 pickup levels, fixed 60/30/15 second points and `KMX=0.2`, and
holds the contact flip-flop at zero. The source record makes the measurement
type, rating, all three curve points, desired level, gain and lower output
limit caller data. The existing graph therefore remains catalogue-only until
its reset/contact behavior is replaced by a parameterized implementation and
tested for both EFD and IFD modes; the 33.10 and 35.2 source sheets share the
same contract.

## 2026-10-29 — ST6B 35.2 direct record contract

Added the Model Library 35.2 section 6.79 schema for ST6B's OEL selector and
sixteen constants. Tests verify the selector, ordered values and truncated-tail
rejection; the MAXEX2 and ST6B parser checks pass together (`4 passed`). The
available-supply input convention remains unresolved, so ST6B stays parse-only
and does not gain a DYR binding.

## 2026-10-29 — CGMES builder equation-graph construction audit

Constructed all 157 entries in `CGMES_INDIVIDUAL_TEMPLATE_BUILDERS` using
valid representative curve/model inputs where the builder requires them, then
counted algebraic, state, initialization, and discrete equations recursively
through each block's child graph. All 157 constructors succeeded. The only
zero-equation result is the no-selector `SynchronousMachineTimeConstantReactance`
parameter record; its supported selector realizations are separate construction
paths and the importer intentionally retains unsupported selectors as RDF data.

The sweep exposed two invalid zero fallbacks passed to `sym.safe_divide` in
`WindContPType3IEC`. The helper requires a nonzero fallback, so both equations
now use the neutral `1.0` fallback at a zero divisor, matching the established
CGMES wind equation convention. A targeted construction check succeeds and the
resulting block has seven algebraic equations and one state equation. This audit
proves graph construction and equation presence only; it does not verify all
parameter mappings, residuals, runtime trajectories, or host-signal wiring.

## 2026-10-29 — Type 2 stator-frequency signal wiring

Connected `WindContRotorRIEC.FwtPu` to the frequency signal already produced by
its Type 2 root's associated `WindProtectionIEC` component. In phase-estimation
mode the shared source is the protection model's equation-backed frequency
measurement; in `mzc=true` mode both components share the same external
waveform-frequency input, which remains open in RMS. If no protection component
is associated, the rotor controller frequency port remains an explicit host
input. The focused composite self-check verified both modes and confirmed that
the rotor controller no longer has a separate frequency source. The model plan
and renewable research note now reflect this wiring. This does not resolve the
machine-side meaning/base of `RrotPu`, nor Type 1/2 solved-state initialization.

## 2026-10-29 — asynchronous machine governor association

Confirmed that both user-named IEC 61400-1/-2 PDFs already exist in
`sources/` and are listed with official edition records and hashes in
`SOURCES.md`; no duplicate files were added. Their design and load-case scope
does not define IEC 61400-27-1 block equations. The local IEC 61970-302 draft
does define the canonical `AsynchronousMachineDynamics` to
`TurbineGovernorDynamics` association (Table 22) and the asynchronous generator
mechanical equation (Figure 37), so the importer recognizes this association.
The shared machine/governor bridge recognizes the induction-machine `TmPu` and
`OmegaPu` ports; governor MWBASE fallback and `GovHydro1.dturb` scaling use
the linked asynchronous machine nameplate base. Type 1/2 wind machines and
machines with separate mechanical-load models are excluded to avoid replacing
their distinct torque paths. A focused composite self-check covers all three
governors and confirms the connected torque and speed inputs disappear as
standalone inputs. Nonzero-P/Q composites are withheld until machine
slip/rotor-flux/torque initialization is implemented; only the zero-P/Q point
currently composes. IEC 61970-302 Figure 11 supplies only the Type 2 variable-rotor-
resistance equipment interface, not an equation or base for `RrotPu`, so that
machine-side connection remains open.

A focused 50 MW induction-machine/governor residual check then exposed a loaded
operating-point defect: the shared induction block starts at synchronous speed
with zero torque and produces a `0.2083333 pu/s` speed derivative; the zero-load
case passes. The importer now withholds asynchronous governor composition when
solved generator MW or Mvar is nonzero, because reactive current also creates
stator copper-loss torque; it reports that slip/rotor-flux/torque initialization
from P/Q and terminal voltage is required. Standalone loaded induction-machine
initialization remains open.

## 2026-10-29 — governor mechanical power/torque bridge

IEC 61970-302:2023-06 Figure 37 defines asynchronous-generator mechanical
power as torque times rotor speed. The shared CGMES governor composer previously
scaled governor pu power directly into machine pu torque, which is only
equivalent at nominal speed. Its bridge now enforces `PmPu = TmPu * OmegaPu`
using the live speed state after MWBASE-to-machine-base conversion. This also
corrects off-nominal synchronous-machine governor coupling while preserving the
nominal-speed base relation. Syntax and whitespace checks pass; composed
off-nominal governor residuals have not been checked.

## 2026-10-29 — canonical OEL cardinality

Checked the 2.4.15 Dynamics RDF association declarations: each
`OverexcitationLimiterDynamics` requires one `ExcitationSystemDynamics`, while
the inverse `ExcitationSystemDynamics.OverexcitationLimiterDynamics` is
`0..1`. The importer now counts all four concrete OEL classes targeting an
exciter and composes only a unique associated record. If malformed input links
multiple OEL records to the same exciter, it emits the association diagnostic
and retains those records without choosing by input order. This removes the
converter's OEL-precedence TODO; it does not infer coordination between
separate OEL and UEL paths.

## 2026-10-29 — loaded asynchronous-generator initialization

Reused the CGMES `LoadMotor` steady induction solver for the shared fifth-order
machine equations, adding the generating-slip branch above synchronous speed.
The importer uses solved machine-bus voltage and generator P/Q on the machine
MVA base. Active power determines slip; the independent reactive-power target
must match within the solver tolerance before the importer seeds rotor flux,
stator currents, speed, electromagnetic torque, and damping-adjusted shaft
torque. Missing roots or P/Q mismatch produce a diagnostic and retain the
existing fallback. The standalone loaded-machine initialization is now wired. The asynchronous
governor importer now seeds speed-only models from loss-adjusted shaft MW and
separates electrical feedback for `GovCT1`, `GovCT2`, `GovHydroDD`,
`GovHydroPID`, `GovHydroPID2`, `GovHydroR`, `GovHydroWEH`, `GovHydroWPID`, and
`GovSteamBB`; `GovSteamEU` uses the same machine `PGenPu` output with its
active-power base conversion and nominal frequency/speed references at 1 pu.
Their Pe inputs are supplied from machine electrical output with the matching
MVA/active-power base conversions. These nonzero-P/Q composites are no longer withheld, but
composed DAE residuals and transient behavior remain unverified.

## 2026-10-29 — PSS2C output hysteresis evidence

Archived the output-logic figure from PSCAD V5's PSS2C/IEEE 421.5 reference.
The hysteresis direction is now unambiguous: rising power through PSSON enables
output, the state is retained between thresholds, and falling power through
PSSOFF disables it. This is independent implementation corroboration rather
than PSS/E source authority. Threshold units, startup state, and exact boundary
conventions still need source-release confirmation, so no active-threshold DYR
binding or native logic change is claimed. Coverage remains unchanged.

## 2026-10-29 — PSS2C machine-power output hysteresis

The PSS/E 35.2 Model Library §3.10 source sheet confirms that positive PSSON
enables power logic, negative PSSON disables it, and both thresholds use machine
MVA base. Implemented the thresholded procedural latch using the shared
pickup/dropoff logic, added the machine-base electrical power input to the DYR
assembly, and retained continuous output when the source disables the logic.
Zero/zero is treated as bypass based on IEEE model examples; other nonpositive
PSSON combinations are rejected. The focused ramp and PSS2C/PSS3B conversion
suite passes (195 tests), including active-threshold equilibrium, separate
pickup/hold/drop conditions, and connected RMS procedural-latch transitions.
No PSS/E trajectory comparison was run.
Coverage remains 126/445 because PSS2C was already counted with restrictions.

## 2026-10-29 — asynchronous GGOV1/GGOV2 electrical feedback

Extended the canonical asynchronous-machine/governor association to `GovCT1`
and `GovCT2`. The machine's `PGenPu` signal is on its nameplate MVA base; the
composer now recognizes that output and converts it to governor MWBASE for
`Pe` and `PmwSet`. Initialization keeps electrical feedback at solved
electrical MW while seeding fuel/turbine power from loss-adjusted shaft MW
(`TmPu * OmegaPu * ratedS`), so induction-machine losses do not get erased
from the mechanical balance. Python syntax and whitespace checks pass;
nonzero-P/Q composed residuals and transient behavior remain unchecked.

## 2026-10-29 — asynchronous PID hydro governor feedback

Extended the asynchronous-generator association to `GovHydroPID2`. Its
`ElectricalPowerPu` input now receives machine `PGenPu` through the nameplate
MVA to MWBASE bridge, while the gate curve and `Pm0Pu` initialize from
loss-adjusted shaft power. `Pe0Pu` and the electrical-feedback reference use
solved electrical MW independently. This preserves the source distinction
between electrical droop feedback and mechanical turbine output.

## 2026-10-29 — ST9C 35.2 direct record contract

Added the PSS/E 35.2 Model Library §6.84 ST9C schema with its four ICONs and
18 ordered CONs. Focused checks verify named fields, values, truncated-tail
rejection, and that the layout remains unavailable in profiles 33, 34, and 36.
The existing native ST9C template has eight external signal inputs, so the
source binding remains pending until those inputs and all limiter locations are
connected and checked against the source diagram. This parser milestone does
not promote coverage.

## 2026-10-29 — asynchronous Brown-Boveri governor feedback

Extended the asynchronous-machine association to `GovSteamBB`. Its
`ElectricalPowerPu` measurement now comes from the machine's generated power
with MVA-to-MWBASE conversion. When canonical `peflag` selects electrical
feedback, the transducer and governor reference seed from solved electrical MW;
valve and turbine states still use loss-adjusted shaft MW. When `peflag` selects
steam-output feedback, its existing mechanical initialization is retained.

## 2026-10-29 — asynchronous WSHYGP governor feedback

Extended the asynchronous-machine association to `GovHydroPID`. Its selected Pe
feedback and feedback-filter states initialize from solved electrical MW;
curve inversion, gate and turbine power initialize from loss-adjusted shaft
MW. The composer supplies the electrical input using the machine-MVA/MWBASE
conversion, while the live-speed torque bridge supplies mechanical shaft power.

## 2026-10-29 — asynchronous GovHydroDD electrical feedback

Extended the asynchronous-machine association to `GovHydroDD`. The canonical
Pe/CV selector now receives generated electrical power from `PGenPu` through
the machine-MVA/MWBASE bridge. With Pe selected, filtered feedback and the
reference initialize from solved electrical MW; the gate curve and turbine
states initialize from loss-adjusted shaft MW. CV feedback retains its gate
position initialization.

## 2026-10-29 — asynchronous HYDROGOVR electrical feedback

Extended the asynchronous-machine association to `GovHydroR`. `ElectricalPowerPu`
now receives machine `PGenPu` converted from machine MVA to governor MWBASE.
When the canonical selector uses power feedback, its reference and filtered
measurement initialize from solved electrical MW; the turbine curve, water
path and Pm initialize from loss-adjusted shaft MW. Gate-feedback mode retains
gate-based reference initialization.

## 2026-10-29 — asynchronous Woodward PID hydro feedback

Extended the asynchronous-machine association to `GovHydroWPID`. Its
always-active electrical-power droop input and reference now use solved
electrical MW via machine-MVA/MWBASE conversion. Gate-curve inversion and
water/turbine states continue to use loss-adjusted shaft MW.

ST9C follow-up: IEEE 421.5-2016 Figure 29 and the archived MathWorks reference
confirm live terminal-current dependence plus summation/takeover limiter routes.
The former generated template had an unused `IrPu` input and unused position
ICONs. Its native compound-source equation has since been corrected; limiter
placement and connected runtime checks remain open, so ST9C remains unbound.

## 2026-10-29 — asynchronous Woodward electric hydro feedback

Extended the asynchronous-machine association to `GovHydroWEH`. Its
`ElectricalPowerPu` and power-transducer state now use machine `PGenPu` and
solved electrical MW through the MVA/MWBASE conversion. The flow/gate
operating point and mechanical output use loss-adjusted shaft MW. In the
power-feedback selector mode, the reference is also seeded from electrical
MW; the PID-output feedback mode keeps its gate-based reference.

## 2026-10-29 — synchronous GovHydroDD Pe bridge

The shared composer audit found `GovHydroDD` was omitted from the synchronous
generator electrical-power base bridge even though its equation block owns a
Pe selector input. Added the existing machine-output-to-MWBASE conversion to
that association, matching the now-wired asynchronous path. The governor's
existing initialization already seeds its filtered Pe state from the
synchronous generator's solved MW.

Archived the MathWorks ST9C top-level, excitation-control, and power-source
figures with byte counts and SHA-256 values in `SOURCES.md`. Figure 29 shows
`VE = |KP∠THETAP·VT + j·(KI + KP∠THETAP·XL)·IT|` for SW1=A, the independent
KP source for B, rectifier loading by `KC*IFD/VE`, two takeover gates, and a
shared UEL/AVR integrator. The equations are recorded in `EXCITERS.md` for the
native ST9C replacement. No solver files or source bindings changed.

## 2026-10-29 — asynchronous GovSteamEU signal bridge

Extended the asynchronous-machine association to `GovSteamEU`. The governor's
`PGenPu` input is normalized on the linked machine's rated MW base; its source
is the induction machine's MVA-base output with the corresponding conversion.
The bridge also supplies nominal system frequency and governor-speed
references at 1 pu. The initializer now seeds measured generator power from
solved electrical MW and retains shaft-MW governor state/reference seeding.

## 2026-10-29 — asynchronous governor acceleration signal

The induction machine's rotor-speed state owns an explicit differential
variable. The governor composer now connects that `d_OmegaPu/dt` signal to
`OmegaDerivativePu` inputs. This adds asynchronous composition for `GovGAST3`,
`GovGASTWD`, `GovHydroFrancis`, and `GovHydroPelton`, and closes acceleration
limiter inputs on `GovCT1`/`GovCT2`. `GovGASTWD` electrical transducer and
reference initial conditions now use solved electrical MW; fuel, temperature,
and turbine states continue to initialize from loss-adjusted shaft power.
Syntax and whitespace checks pass; composed residual and transient checks for
these new paths remain open.

## 2026-10-29 — asynchronous machine-only governor associations

Added asynchronous-machine composition for `GovGAST4`, `GovHydro3`, and
`GovHydro4`. Their equation templates need rotor speed and turbine mechanical
power, both available from the solved induction-machine state and live-speed
torque bridge. `GovGAST4.EyPu` remains a host input because the CGMES model has
no association that supplies it; the equation template's documented zero seed
is retained.

## 2026-10-29 — GovSteamFV4 electrical feedback investigation

Investigated using solved electrical power as FV4 `PePu` while its governor
reference and turbine initialization use loss-adjusted shaft power. The local
equations show a possible servo integral correction, but that does not by
itself establish a source-supported steady state for the pressure/turbine
coupling. Reverted the speculative port rename, initializer seed, and
asynchronous allowlist entry. FV4 remains associated with synchronous machines;
asynchronous composition awaits a sourced and residual-verified equilibrium.
The attempted inline residual diagnostic could not import the project because
the environment lacks the required `networkx` package; no dependency was added.

## 2026-10-29 — UnderexcLimIEEE2 measurement-based initialization

Changed the IEEE UEL2 standalone initial equations so its Vt/P/Q filter memories
start at their input measurements, its P/Q table output starts at the actual
interpolated characteristic, and the bounded PI and lead-lag memories start at
the current limited output. These symbolic seeds follow connected machine
signals during graph composition. `VfPu` and `VfbPu` remain external host
inputs because the RDF provides no source associations. Composed residual and
transient behavior remain unverified. The default system Python lacks
`networkx`, but the repository `.venv` includes it; a focused builder diagnostic
confirmed that the three filter initial expressions reference their respective
input ports. It also exposed that the original filter calls passed zero lower
and upper bounds, which would pin positive-time measurement states at zero.
Removed those unintended state bounds; no RMS template changed.

Added three focused initial-residual cases at nonzero terminal voltage with
varied active/reactive power. These verify the standalone IEEE2 measurement,
table, PI, lead-lag, and output equations against the measurement-based state
seeds. They do not close the composed importer residual or transient checks.
The IEEE `P/V**k1` zero-voltage singularity remains explicitly unresolved
because IEEE 421.5-2005 §10.2 defines no continuation.

## 2026-10-29 — ExcRQB composed initial residual

Extended the imported 50 MW/10 MVAr detailed-machine + ExcRQB + PssRQB +
GovSteam1 fixture to evaluate every initial state and algebraic equation at
the supplied power-flow point. The residual check passes. Corrected a stale
fixture lookup that searched for a PssPTIST1 output in a PssRQB graph. This
verifies imported operating-point consistency for that configuration; it does
not verify transient response or other selector/limiter cases.

Extended that import fixture with the canonical `ExcRQB.OverexcitationLimiterDynamics`
relation to an `OverexcLim2` record. It verifies the limiter output replaces the
exciter's root OEL input and evaluates the full initial residual with the
limiter attached. This exposed a stale zero seed on `CurrentErrorPu`; the
OverexcLim2 composer now seeds that algebraic signal from `Ifdlim-IfdPu` after
connecting machine field current. The residual check passes. The selected
`Koi=0` point checks association and algebraic initialization; positive-gain
transient limiter operation remains unverified.

## 2026-10-29 — GovHydro4 asynchronous Francis/Pelton selector

Added the canonical `francisPelton` model kind to the existing asynchronous
machine/governor nonzero-P/Q residual fixture. The 50 MW case passes with the
source-defined default linear turbine curve, alongside the existing simple
and Kaplan cases. The arbitrary Francis/Pelton GV/PGV curve and transient
behavior remain unchecked.

## 2026-10-29 — MechLoad1 synchronous motor association

Corrected the simplified-machine/MechLoad1 import fixture to use the canonical
equipment `SynchronousMachine` in `motor` mode and negative solved P. It now
verifies the importer attaches the motor-only load bridge and the full initial
DAE residual at 80 MW. This also exposed an importer type error: the motor-mode
gate attempted to read `operatingMode` from the generated Dynamics schema's
association class, which does not declare it. The importer now reads that field
only from the v2.4.15/v3.0.0 equipment classes; abstract or incomplete schema
objects remain unclassified instead of crashing conversion. Completed the
detailed-machine check with the sourced field-current/base parameters and a
50 MW motor point on a 100 MVA system / 200 MVA machine base. Both rotor types
and both simplified subtransient selectors pass the composed initial residual.
Broader operating points and transient behavior remain open.

## 2026-10-29 — native TGOV3 governor and turbine chain

Replaced the generated TGOV3 catalogue graph with a source-oriented realization
from the supplied 33.10 §7.36 diagram and 35.2 §7.43 sheet. The builder now
exposes speed/reference inputs, six ordered memories, governor rate and power
stops, the T4/T5/T6 reheat chain, and the absolute TI fast-valving schedule.
Focused tests cover its state/input contract, initialization power, source-plot
flow points, and invalid time/rate/fraction combinations (`9 passed`). The
valve-flow function is only plotted, with one marked interior point, and TI is
a VAR outside DYR. TGOV3 therefore remains unbound pending those source details;
the coverage ledger stays at 126/445. No solver files changed.

## 2026-10-29 — ST9C live compound-potential source

Replaced ST9C's fixed initialized terminal phasors with four explicit live
terminal-voltage/current component inputs and implemented the Figure 29
complex compound-source equation, including transformer phase shift and
reactance. A focused equation check verifies the current contribution to VE;
the ST9C layout checks also pass (`3 passed`). The PSS/E binding remains pending:
limiter-position ICON routing and connected machine phasor initialization are
not yet implemented. No RMS solver files changed.

## 2026-10-29 — UEL2C 35.2 source record contract

Added the release-owned PSS/E 35.2 Model Library §4.6 layout for UEL2C: four
ICONs and 47 ordered CONs, including all eleven P-Q curve pairs and the XQ
machine parameter. Conversion validation now enforces the documented exponent
and selector domains, positive XQ, strictly increasing active-power points,
the two-point minimum and zero-terminated unused-pair rule. Tests verify exact
names/values, truncated-tail rejection, release ownership and curve validation
(3 passed). The existing generated native template has not yet been matched to
the complete source diagram or connected to a supported exciter/machine host;
UEL2C remains unbound. Coverage remains 126/445.

## 2026-10-29 — UEL2C source curve expression

The native UEL2C graph can now accept the source's ordered P-Q characteristic
and replace its catalogue example table with a symbolic piecewise-linear
expression. Focused checks cover interior segments, linear end segments,
unordered/repeated points and nonfinite values. The PSS/E source diagram's
limiter modes, machine/exciter signal routing and initialization are still not
fully mapped, so the template remains disconnected and UEL2C remains unbound.
No RMS solver files changed.

## 2026-10-29 — UEL2C third-quadrant and output limits

Added the PSS/E 35.2 ICON M+2 third-quadrant choices to the native curve
expression: mirror across the reactive-power axis or extrapolate the first
segment. Source review also found VULMIN/VULMAX are a separate final limiter
after the internal lead-lag bounds; the template now applies that clamp with
configurable ordered limits. Focused native tests cover both curve modes and
both output-limit signs (7 passed). Other source parameter mappings,
initialization and exciter wiring remain incomplete; no DYR binding was added.

## 2026-10-29 — CGMES wind-plant remote frequency association

The Type 3B and Type 4 single-turbine composites now resolve
`WindPlantIEC.RemoteInputSignal` against the converted terminal bus. Only
`remoteBusFrequencyDeviation` on the same physical generator bus, with an
explicitly false `WindProtectionIEC.mzc`, connects the Figure 40 frequency
input. The phase estimator returns frequency in pu, so the composition subtracts
1.0 before supplying the deviation input. Other signal kinds, buses, absent
protection and waveform zero-crossing mode retain the external input. The
inventory row records the same conditions. Conversion syntax and source-port
checks pass; end-to-end composed conversion remains unchecked.


## 2026-10-29 — Type 2 remote frequency association edge cases

Restricted the Type 1/2 remote-frequency bridge to Type 2 compositions that
actually contain `WindContRotorRIEC`; this prevents advertising an undefined
root signal for Type 1. The source association now also requires the canonical
`remoteBusFrequencyDeviation` kind and a single matched converted generator
on the same resolved terminal bus. Type 2 converts the deviation to the
absolute per-unit `FwtPu` consumed by its rotor controller. Type 1 has no such
consumer, so its associated signal is retained in RDF without a fictitious
runtime port. The remote deviation is an explicit root input, not an output.
Updated the model inventory and wind research note. Focused Type 1/2 composer
checks, syntax and diff checks pass; full import/runtime trajectories remain
unchecked.

## 2026-10-29 — DEC2A composite host input ports

The IEEE DEC2A root composer now exposes its discrete `TriggerPu` and
unassociated `VfreezePu` threshold as explicit composite generator inputs.
The CGMES RDF only describes the trigger as remotely generated and has no
discrete event signal kind or freeze-threshold property, so no analog
`RemoteInputSignal` is misinterpreted as an event and both values remain host
supplied. A focused simplified-machine/PSS/exciter/DEC2A composition check
confirms both ports appear on the physical-generator root. Syntax and diff
checks pass; full numerical residual and transient checks remain open.

## 2026-10-29 — UEL2C gain-reduction selector

Mapped the 35.2 ICON M+3 positions to the source diagram's gain paths: position
A selects fixed KFIX, while position B selects filtered KADJ. The native
template now exposes both paths instead of hardcoding KFIX. Focused selector
tests cover both positions. Remaining CON parameter mapping, operating-point
initialization and exciter wiring still prevent a DYR binding.

## 2026-10-29 — UEL2C native parameterization

Added a typed native settings object for the two voltage exponents and all 25
non-curve CON values, and mapped them to the generated graph's symbolic
parameters. The P-Q point list remains a separate argument. A focused test
checks every mapped value; all 10 UEL2C native tests pass. Zero filter and
lead-lag times remain unsupported by this graph realization, and operating-
point initialization plus generator/exciter connections are still absent, so
the DYR binding remains disabled.

## 2026-10-29 — CGMES UEL and converter name-resolution audit

The `UnderexcLim2Simplified` composer referenced eight unassigned local names
and could raise `NameError` before wiring the controller. Replaced those stale
references with the discovered `Pg`, `Qg`, `Vm`, limiter and exciter ports, and
gated composition on the actual unresolved-port list. A focused machine,
ExcREXS and limiter graph construction confirms the P/V and Q/V bridge and
VUEL path. A standard-library symbol-table sweep of `conversion.py` now finds
no unresolved global references; this audit also found and fixed the missing
`BinOp` import used by input-removal helpers. Syntax and diff checks pass;
limiter operating-point residual and simultaneous-limiter coordination remain
open.

## 2026-10-29 — asynchronous machine import and equilibrium residuals

Full initial DAE residual checks now pass after actual CGMES conversion for
both direct `AsynchronousMachineTimeConstantReactance` parameters and
`AsynchronousMachineEquivalentCircuit` parameters converted through EA912. The
cases use 50 MW on a 100 MVA machine/network base at 60 Hz, with Q chosen from
the solved generating-slip equilibrium. Running the conversion exposed two
importer defects: `WindTurbineType1or2Dynamics` was referenced without a schema
import, and the EA912 conversion call omitted `veragrid_model.fBase`. Both are
fixed. The dynamic inventory records the checked residual scope; other
parameter sets and runtime trajectories remain unverified.

## 2026-10-29 — ST6B explicit available-supply input

Replaced the generated ST6B example's hidden fixed `VB` value in the rectifier
and regulator initialization path with an explicit native input. The PSS/E
33.10 diagram shows `VB` as an external available-supply signal, while the
35.2 DYR record has no source selector. A focused RMS test checks that the
input drives the rectifier normalization, delivered-field scaling and initial
reference. The source binding remains pending until the PSS/E source selection
is documented; no terminal or independent-source convention was inferred.

## 2026-10-29 — TGOV3 connected 33.10/35.2 binding

Connected the direct 33.10 and 35.2 TGOV3 records to the native six-state
governor and seeded its speed, turbine chain, reheat lag, valve and reference
from the attached machine's solved torque. Corrected T5 to the source diagram's
first-order reheat lag. The published valve-flow plot marks only three points,
so the implementation linearly interpolates those points and records this as
a model restriction. The PSS/E `TI` value is a runtime VAR outside DYR; the
imported event defaults to 9999 seconds, and users can set it for fast-valving
studies. A zero-T1/zero-T2 record reduces the speed filter to its exact static
path; a nonzero numerator with zero denominator remains rejected. PSS/E 34,
TGOV3D and TGOV3DU remain unbound. Connected equilibrium, schema, valve-flow
and schedule checks pass (`23 passed`); coverage is now
131/445 reviewed source identifiers. No solver files changed.

## 2026-10-29 — Restricted PSS/E renewable current-source import

Connected 35.2 direct REGCA1/REECA1 records and the separate 33.10
REGCAU1/REECAU1 wrappers to one network-facing current-source assembly. An
optional local REPCA1/REPCAU1 active and Q-control path is also connected.
The adapter validates all records before assignment and rejects unsupported
selectors, duplicate roles, synchronous-machine neighbors, remote bus/branch
measurements and unsupported neighboring models. REGCA1 KHV must be zero
because nonzero KHV uses PSS/E's network-iteration update; Accel stays source
metadata. REECA1 is restricted to local direct-power/constant-Q mode, and
REPCA1 frequency response is not activated. Phasor current-source base mapping
remains unresolved, so this binding is for polar RMS use. Focused PSSE and
native renewable checks pass (67 tests); coverage is 137/445 reviewed with
restrictions. No solver/problem files changed.

## 2026-10-29 — IEC 61400 design-standard scope review

Reviewed the user-supplied IEC 61400-1:2005+AMD1:2010 consolidated edition
3.1 and IEC 61400-2:2013 copies against the open CGMES wind-dynamics rows.
Part 1 covers turbine design requirements and control/protection system
functions; Part 2 clause 7.5 defines aeroelastic design-load simulation cases.
These standards help characterize external design scenarios but do not provide
IEC 61400-27-1 electrical RMS block equations, remote-frequency measurement
adapters, the Type 2 variable-rotor-resistance machine transfer, or solved
dynamic initialization. No CGMES equation or signal binding was inferred from
them. Existing archived copies and edition metadata were already listed in
`SOURCES.md` and `INFORMATION_SOURCES.md`; both files remain unchanged.


## 2026-10-29 — GovHydro4 Kaplan operating-point inverse

Corrected the Kaplan turbine operating-point initializer. It previously inverted
the PGV curve to obtain the target gate and only then applied the BGV/BMAX blade
correction, although the runtime turbine equations apply that correction before
computing hydraulic flow and power. Initialization now solves for the gate that
produces the required corrected gate under the configured gate stops, then seeds
the blade servo and water-column states from that consistent operating point.
The simple and Francis/Pelton paths retain their existing inversion behavior.
The inventory records the new path; composed residuals, unusual/nonmonotonic BGV
curves, and transient limiter behavior remain unverified.

## 2026-10-29 — GovHydro4 Kaplan correction retracted

The prior BGV/BMAX correction above was an unsupported inference. IEC
61970-302:2023-06 Figure 62 and the local EA Kaplan diagram define `PGV` as
gate-to-flow/power and `BGV` as gate-to-blade-angle characteristics, but do not
give an equation that combines blade position or `BMAX` with flow/power. The
runtime had incorrectly treated blade angle as an added gate command and
applied a second correction at the hydraulic input. Removed both corrections
and their inverse from the runtime and operating-point seeding. The supported
Kaplan path now uses `PGV`; the `BGV`/`Tblade` servo and `BMAX` effect remain a
code TODO until an equation source is found. Archived the pinned Dynawo
GovHydro4 implementation as a comparison; it supports Kaplan `PGV` but omits
the CGMES blade coupling. Also reviewed and archived Argonne ANL/DIS-13/05:
PSLF HYGOV4 Figure 4-5 contains the PGV flow path, while Table 4-5 lists BGV,
BMAX, and Tblade without drawing or defining their coupling. Neither source
resolves the missing equation.
The IEC 61400-1/-2 PDFs named in the latest source handoff were already downloaded,
hashed, and indexed; they are design requirements and do not fill this gap.
Python compilation and scoped staged/unstaged whitespace checks pass; no RMS
template was modified in this change.


## 2026-10-29 — GovHydro4 frequency deadband hysteresis

Replaced the static `db1 + eps` speed threshold with the shared retained-mode
hysteresis realization used by the other CGMES hydro governors. Local GovHydro4
EA properties define `db1` as intentional deadband and `eps` as intentional
hysteresis, both in hertz; the implementation converts them separately to pu
speed. Pickup now occurs outside `db1 + eps`, and an active branch remains
engaged until speed returns inside `db1`. The model inventory no longer lists
hysteresis as an open equation gap. Initial-mode behavior at nonnominal
asynchronous operating speed and mode-transition trajectories remain unverified.
## 2026-10-29 — BBGOV1 native governor template and direct layouts

Added the PSS/E Brown-Boveri seven-state governor realization with its speed
deadband, step-gradient limiter, PI/valve path, SWITCH-selected filtered power
feedback and three steam paths. The 33.10 §7.1 and 35.2 §7.1 schemas preserve
the identical 17-CON order; profiles 34/36 are gated without source sheets.
Parser, coefficient-construction and template-domain checks pass. Stored/runtime
generator-equilibrium checks pass for both SWITCH routes with nonzero machine
losses (11 focused checks). Profiles 34/36 remain gated because matching source
layouts have not been reviewed.

## 2026-10-29 — AC11C source-sheet review

Reviewed PSS/E 35.2 Model Library section 6.15 (printed pages 164–167), the
MathWorks AC11C reference and its regulator/power-source diagrams, and the
IEEE 421.5-2016 Figure 20 description. AC11C has nine states with distinct
PSS, UEL and OEL paths, two potential-source branches, two exciter branches,
and a VBOOST-dependent source switch. The notes define SW1 source selection,
limiter path options, alternate PSS behavior, and when boost is enabled. The
PSS/E field table repeats `J+11` for `VRMIN`; the parser's sequential 36-CON
order places it at `J+12`, consistent with the named parameter sequence. The
MathWorks reference and diagrams are now archived in SOURCES.md. No AC11C
template or source binding has been added; implementing it as an AC6C alias
would discard the separate source and selector paths. The AC11C schema test
now feeds distinct sequential CON values and asserts the `VRMAX`, `VRMIN`,
`VAMAX` positions, preventing the duplicated printed index from changing the
parsed field order; the focused AC9C/AC11C schema tests pass (2 tests).

The PSS/E diagram also identifies the nine state locations: `s0` is the
terminal-voltage transducer; `s1/s2` are AVR filtered-PI states; `s3/s4` are
UEL filtered-PI states; `s5` is the OEL PI integrator; `s6/s7` are the
stabilizer filtered-PI states; and `s8` is the exciter field-voltage state.
Each filtered-PI branch uses its own Kp/Ti pair and the shared KB/TB filter
form. The separate two potential-source bridges and high/low limiter gates
remain part of the implementation, rather than being replaceable by a single
generic AC6C forcing limit.

The archived power-source figure gives the first branch as a terminal phasor
source selected by SW1, with `KP`, `KI1`, `XL` and `THETAP`; it rectifies and
limits `VB1` using `KC1` and `VB1MAX`. The second branch rectifies terminal
current through `KI2`, `KC2` and `VB2MAX`; `KBOOST` adds to that source and the
`VBOOST` switch releases it when terminal voltage recovers. A native
realization must preserve the separate live-phasor paths and initialize the
operating field against the selected supply before it can attach to a machine.

Added `add_ac11c_filtered_pi` for the documented AVR/UEL/PSS two-state branch:
PI integration followed by the `KB*TB/KP` lag and configured output limits.
Added `add_ac11c_pi` for the one-state OEL branch. The zero-filter-time
reduction is algebraic and retains only the PI memory. Focused structural and
invalid-domain checks pass (4 tests). These stages are not yet an AC11C template
or source binding; controller gates, both source bridges, the rotating exciter,
initialization and host connections remain to implement.

## 2026-10-29 — REECAU1 selector release-boundary verification

Compared PSS/E 33.10 Model Library §18.2 with PSS/E 35.2 §18.2 after enabling
REECA1 local-voltage and coordinated Q/V selector paths. The six ICON meanings,
TIQ current-command lag, and six continuous states match across the direct 35.2
model and 33.10 REECAU1 wrapper. PFLAG speed-dependent operation remains
rejected, consistent with the 33.10 Type 3 note. Focused importer/template tests
pass (20); coverage check reports 150/445 reviewed bindings, 295 pending and
166 native entries. No solver/problem files changed.

## 2026-10-29 — AC3C equation-source follow-up

Archived the official MathWorks SM AC3C reference and its regulator, limiter,
and rotating-exciter diagrams. They independently confirm the PID retrofit
path, the summation/takeover limiter locations, and the shared rotating-exciter
equations in the existing native graph. This does not resolve PSS/E 35.2's
28-CON table versus `J..J+21` record example or its five-state table, so no
source binding was activated. The next AC3C gate remains a PSS/E release-level
record/state contract.

## 2026-10-29 — CIMTR1 unsaturated native parameter mapping

Parameterized the existing five-state CIMTR1 flux kernel with source
transient/subtransient times, inertia and reactances. Tests verify parameter
mapping and explicit rejection of single-cage and nonzero-saturation records;
they do not establish full equation equivalence. The archived induction paper
and PSS/E 33.10/35.2 sheets provide a starting kernel and matching 12-CON/five-
state contract. PAGV2 §15.5 confirms cage selection, `ZSORCE` rules and that
`SWITCH` is ignored, but does not explain the DYR sheet's four saturation
constants. The paper's axis/current convention must also be reconciled against
the shared kernel before a source binding. Four focused checks pass. No solver
files changed.

## 2026-10-29 — TGOV3D coverage reconciliation

The older TGOV3 connected-binding entry above predates the TGOV3D completion
recorded in the live importer and coverage ledger. Current source binds 35.2
TGOV3D and the 33.10 TGOV3DU wrapper to the restricted TGOV3 kernel; the
35.2 TGOV3D source schema is also present. The focused TGOV3 schema and
auxiliary-conversion suites pass (715 tests). The remaining TGOV3-family
restrictions are the documented chart interpolation, disabled-by-default
out-of-record `TI` event, and unreviewed profile 34.

## 2026-10-29 — AC11C implementation-state reconciliation

The AC11C source-sheet and implementation notes above are historical: the
current tree contains a nine-state native template and a restricted PSS/E 35.2
binding. The binding maps the five ICONs and 36 CONs, connects both rectifier
supplies and the boost path, and initializes against live machine phasors and
the solved field operating point. The focused AC6C-family, AC11C schema/native,
and international-catalogue checks pass (40 tests). Profiles 33, 34, and 36
remain unreviewed; no source-trajectory equivalence is claimed.

## 2026-10-29 — DERA1 current-priority stage

Added the PSS/E 35.2 §17.1 DERA1 current-circle component. It implements the
documented P-priority and Q-priority equations, including generator active
current minimum zero and storage charging capability. Four focused tests pass.
This is one exact stage only: DERA1 remains pending while its ten-state control,
frequency-response, trip/recovery logic, network host, and connected importer
are unfinished. No solver/problem files were changed.

## 2026-10-29 — DERA1 reactive and frequency-control components

Added the PSS/E 35.2 DERA1 constant-Q/PF plus voltage-support current component
and its Tiq lag, along with the active-power path through Pord: asymmetric
frequency deadband and droop, bounded PI, power limits, and Tpord. The archived
WECC DER_A specification confirms that the PI feedback is Pord. Four reactive
current checks and three active-power checks pass; the current-circle checks
also pass. These components do not complete DERA1: its dPmax/dPmin ramp stage,
measurement/current-loop states, voltage/frequency trip and partial recovery,
network host, and source binding remain. Coverage remains pending. No RMS
solver/problem files were changed.

## 2026-10-29 — DERA1 measurements and current loops

Added the `Trv` voltage transducer and the two `Tg` current-loop states.
`rrpwr` saturates the active-current state derivative as shown in the PSS/E
diagram. Replaced the active-power accepted-step limiter with a continuous
`dPmin/dPmax` rate-limited state before `Tpord`, yielding the listed K+7 ramp
state. Its tracking constant is 1 ms because the PSS/E diagram specifies rate
bounds but no tracking time. Eighteen focused DERA1 component checks pass.
Trip/recovery logic, complete assembly, network host, and source binding
remain. Coverage remains pending. No solver/problem files changed.

## 2026-10-29 — DERA1 protection and connected controller

Added the timed UV/OV partial-trip curves, full-trip latches, Vmin/Vmax capture
at partial-timer expiration, low/high frequency relays with the Vpr bypass,
and the Tv multiplier lag using existing delayed-latch and edge-reset logic.
The assembled controller connects measurement, active and reactive controls,
P/Q current priority, protection, and the Tg inner loops to Id/Iq outputs. It
has the documented ten source states; codec roundtrip and protection runtime
tests pass. The network current-source boundary and reviewed DERA1 DYRE
parameter binding are still required. DERA1 remains pending. No solver/problem
files changed.

## 2026-10-29 — DERA1 network host and direct source binding

Connected the ten-state DERA1 Id/Iq controller to the existing renewable
generator current-source host and added the reviewed PSS/E 35.2 direct DYR
binding for its six ICONs and 41 CONs. The binding initializes P/Q, voltage,
PF angle and current on the generator MVA base, applies P/Q priority and
generation/storage direction, and rejects nonzero machine RTRAN/XTRAN per
§17.1 Note 9. End-to-end import, invalid-Tg and transformer rejection checks
pass. The bus-frequency path differentiates accepted wrapped voltage-angle
samples; comparison against a PSS/E trajectory remains required, so coverage
stays pending. No RMS solver/problem files changed.

## 2026-10-29 — PSS/E CIM motor equation mapping gate

Reviewed PSS/E 35.2 §§9.2–9.4 against the archived induction transient
stability paper. Recorded the paper's one-/two-cage reduction equations and
found that its circuit notation does not establish the PSS/E branch mapping or
the slow two-cage time constant required by the existing fifth-order kernel.
The shared kernel also cannot retain CIM6's independent C0 or CIMW's
initialized-speed C0. Documented the missing source evidence, load-base/share
composition, initialization and relay integration in `CIM_LOAD_MOTORS.md` and
the implementation plan. No PSS/E motor binding was enabled and no solver
files were changed.

## 2026-10-29 — PSS/E CIM motor equations and native catalog

Archived OpenIPSL PSS/E CIM5/CIM6/baseMotor/saturation source and BSD license
at commit `9a595ebfe42696650108dbaa47b112cf7afb24e1`. The implementation
resolves PSS/E Type A/Type B reactance/time-constant reductions and implements
the saturated five-state electrical equations, CIM5/CIM6/CIMW torque rules,
cycle-based undervoltage timer and breaker delay, and motor/system MVA power
scaling in `psse_cim_motor.py`. CIMW C0 is exposed as a solved-speed helper.
CIM5/CIM6 are registered in the RMS catalog and CIMW's catalog path now uses
the PSS/E-specific kernel. DYR schema records now identify their equipment as
loads and the converter reports them as pending load assemblies without
blocking same-numbered buses. Focused motor, catalog, and schema tests pass
(18 tests); coverage is 162/445 source bindings reviewed, 283 pending, and
168 native catalog entries. Load scope resolution, nonlinear operating-point
and Mvar-difference initialization, reserved relay actions, and DYR attachment
remain pending. No solver/problem files were changed.

This entry supersedes the immediately preceding research-only motor checkpoint:
the upstream model equations have since resolved the circuit mapping.

## 2026-10-29 — CIMTR1 equation source reconciliation

Rechecked the archived Garcia Esteves induction-machine paper against the
PSS/E 35.2 PAGV2 §15.5 and CIMTR1 data sheet. Its double-cage section explicitly
provides the four transient/subtransient d/q flux equations, terminal-voltage
relations, and electrical torque for the five-state induction-generator model;
PAGV2 separately confirms CIMTR1's single/double-cage selection and ZSOURCE
rules. Updated `RENEWABLES.md` to correct the earlier statement that equation
evidence was missing. The paper's absorbed-current/motor d/q convention has not
yet been proven equivalent to the shared kernel's generator-injection convention,
and saturation plus solved operating-point initialization remain open. No DYR
binding was activated and no solver files were changed.

The first transient-state pair was incorrectly recorded as an equation conflict.
Rendering page 4 shows that equation (28) has skew d/q slip coupling; the
compact equation (23) had been misread. The expanded matrix also reveals that
both subtransient slip-correction signs in the native kernel were reversed.
Those signs have been corrected and numerically checked against equation (28)
for nonzero slip and d/q states. Full absorbed-current to generator-injection
equivalence, source saturation and solved operating-point initialization remain
open, so no DYR binding is activated.

## 2026-10-29 — Restricted PSS/E 35.2 CIM load binding

Completed the 35.2 DYR-to-load path for CIM5/CIM6/CIMW. The adapter resolves
BL/AR/ZN/OW/AL scope and explicit or wildcard load IDs against exact RAW/native
load identities, rejects overlapping assignments, solves flux/speed/torque and
Mvar correction from the load-flow point, calculates CIMW C0, then attaches
per-load RMS templates. The operating-point seed now initializes the five
motor states and runtime To/QADJUST values. Added the PowerWorld CIM5 diagram
and motor-starting note to `sources/`. Integration tests exercise all 15 model
and scope identifiers, wildcard expansion, overlap rejection and isolation
from same-numbered generator assignment. Coverage now reports 177/445 reviewed
with restrictions, 268 pending and 168 catalog entries. Release 33/34/36
layouts, reserved relay action semantics and reference-runtime trajectory
comparison remain open. No RMS solver/problem files changed.
# 2026-10-29 — PSS1A source projection coverage

Reconciled the inventory's `PSS1A` identifier with PSS/E 35.2 section 3.7:
the source provides a parameter projection onto an `IEEEST` DYR record, not a
direct `PSS1A` record. The existing native PSS1A template follows that map.
Updated the generated coverage ledger to track this documented projection
separately from reviewed direct bindings and pending identifiers; the release
layout columns remain unreviewed because no direct record exists. The ledger
check reports 183 reviewed direct bindings, one documented projection, 261
pending identifiers, and 174 native catalogue entries. No solver files changed.

## 2026-10-29 — AC8BBU2 release-owned source schema

Added the PSS/E 35.2 AC8BBU2 `USRMDL` contract from Model Library §6.12:
`4,0,5,35,7,9`, five ordered ICONs and 35 named CONs. Tests verify the exact
field sequence, reject state/VAR allocation mismatches, and keep profiles
33/34/36 gated. The supplied PSS/E sheet lists state and VAR labels but no
equations or control diagram, so the model remains unbound pending a reviewed
equation source. No solver files changed.

## 2026-10-29 — WT12T1 native catalogue registration

Registered the existing WT12T1 two-mass drive-train component in the RMS
international-standard factory and dynamic-model catalogue. Added a catalogue
path alias and filled descriptor gaps exposed by the catalogue-path check.
Updated catalogue imports to use the concrete catalog module documented by
the package. The Type 1/2 machine host and PSS/E source binding remain pending.
Focused WT12T1 and catalogue tests pass (13 tests). Coverage reports 183/445
reviewed source bindings, one documented projection, 261 pending identifiers
and 175 native catalogue entries. No solver files changed.

## 2026-10-29 — DERA1 implementation status reconciliation

Reconciled the historical DERA1 component checkpoints with the live converter
and generated coverage ledger. The current tree has the ten-state controller,
renewable current-source host, exact 35.2 DYR binding, operating-point
initialization, and rejection checks for invalid `TG` and nonzero implicit
transformer impedance. Coverage classifies DERA1 as `reviewed_with_restrictions`
with a dedicated native builder. All focused DERA1 RMS and PSS/E schema tests
pass (32 tests). The accepted-angle frequency estimate and 1 ms ramp-state
tracking choice remain documented limitations; source-trajectory comparison
is open. No RMS solver/problem files changed.

## 2026-10-29 — CIMTR2 native motor component

Added CIMTR2 as a separate native RMS catalog template using the shared
five-state induction equations with the motor sign convention. Mapped the 35.2
`D` constant to the rotor-speed damping term; the mechanical load torque stays
an explicit input. Registered the template in the international-standard
factory and editor catalog. Focused template and catalog tests pass (9 tests).
Saturation and the source's single-cage reduction remain rejected, and solved
machine initialization is not implemented, so the 35.2 DYR schema remains
parse-only. Coverage reports 183/445 reviewed bindings, one documented
projection, 261 pending identifiers and 176 native catalog entries. No RMS
solver/problem files changed.

## 2026-10-29 — CIMTR3/CIMTR4 native angle-state components

Added separate six-state CIMTR3 generator and CIMTR4 motor templates. The
shared fifth-order induction kernel now accepts an explicit angle-deviation
state whose derivative is synchronous angular frequency times rotor speed
deviation; existing five-state users are unchanged. CIMTR4 maps source `D`.
Both models validate their starting-only `SYNPOW`/`SYNTOR` fields and keep
startup sequencing outside the post-start component. Registered both identities
in the factory and editor catalogue. Induction and catalogue checks pass (36
tests). Source saturation, startup behavior and solved-point machine
initialization remain open, so no CIMTR DYR binding was activated. Coverage is
183/445 reviewed bindings, one documented projection, 261 pending identifiers
and 178 native catalogue entries. No RMS solver/problem files changed.

## 2026-10-29 — CIMTR source torque and switch correction

Checked the rendered PSS/E PAGV2 §21.2.4 equation on page 447. It defines the
CIMTR2/CIMTR4 load torque as `Tnom*(1+n)^D`, so the shared kernel must use a
unit coefficient and set its speed exponent to the source `D`; it is not a
separate friction-damping term. Corrected both native builders and added
equation-level checks at non-unity speed. PAGV2 §15.5 also states that the
CIMTR1/CIMTR3 `SWITCH` has no effect, so CIMTR3 now accepts both binary values.
The induction/catalogue suite passes (17 tests). CIMTR DYR conversion remains
pending saturation and solved operating-point initialization. No solver files
changed.

## 2026-10-29 — Restricted CIMTR1–4 Release 35 bindings

Connected all four unsaturated double-cage CIMTR templates to native generator
P/Q ports. The Release 35 converter validates the machine-role P sign,
in-service status, zero generator step-up impedance and `ZSORCE == XPP`; it
rejects saturation and unsupported controller combinations. It solves and
seeds rotor flux and speed from RAW terminal voltage and machine-base P/Q,
scales network powers by MBASE over system base, and applies the source's
initial-condition Mvar-difference admittance. CIMTR3/4 starting-only `SYNPOW`
and `SYNTOR` values are validated and ignored for in-service machines, as the
source specifies. Focused binding, equilibrium and template checks pass (26
tests); PSS/E auxiliary, CIM-load and renewable assembly regressions pass (760
tests). Regenerated coverage reports 187/445 reviewed source bindings, one
documented projection and 257 pending identifiers. No RMS solver/problem files
changed. The operating-point checks establish native-model equilibrium only;
the paper's absorbed-current to native generator-network state/current
transformation still needs an independent equation or PSS/E trajectory check.
Treat the four bindings as provisional until that equivalence review is closed.
## 2026-10-29 — CIMTR absorbed-current and network-power sign mapping

Added a source-equation regression for the induction-generator paper's absorbed
d/q currents against the native network current convention. The mapping
`id_paper=-ir_native`, `iq_paper=-ii_native` recovers both stator voltage
equations with unchanged flux states. Paper absorbed P/Q equal negative native
injected P/Q for CIMTR1/3 and native absorbed P/Q for CIMTR2/4. The focused
CIMTR operating-point and DYR binding suite passes (11 tests), and the coverage
ledger check passes at 187/445 reviewed bindings. This resolves the stator and
power-sign question; it does not compare trajectories against PSS/E or resolve
source saturation. The six RMS solver/problem files remain untouched.

## 2026-10-29 — CGMES Type I PF/VAr reference initialization

The CGMES Type I PF/VAr importer already connected the canonical PF/VAr →
VAdjIEEE → exciter associations, but the adjuster's bounded state retained its
minimum default while replacing the exciter's machine-derived reference. The
shared composer now seeds that VAdjIEEE state from the exciter reference before
substitution. Added focused PF and VAr import fixtures at nonzero P/Q; both
exercise the RDF association chain through ExcAC1A and pass the initial DAE
residual check. Relay pickup/dropout timing and trajectory validation remain
open. No RMS templates were changed.

## 2026-10-29 — Composed UEL2 field-feedback initialization

Added an imported detailed-machine + ExcST7B + UnderexcLimIEEE2 residual case at
Vm=1.0, P=0.5 pu, Q=0.1 pu. It exposed a startup mismatch: the UEL2 `TUL`
feedback memory retained its standalone zero seed after its `VfbPu` input was
connected to ST7B `FieldFeedbackPu`. The UEL2 association composer now seeds
the lag state (or zero-time algebraic reduction) from that connected signal.
The composed initial DAE residual passes. The IEEE `P/V**k1` singularity at
zero filtered voltage remains unresolved because the cited standard defines no
continuation; independent transient validation remains open. No RMS templates
were changed.

## 2026-10-29 — DC4B limiter associations

Extended the detailed-machine ExcIEEEDC4B importer case with canonical
OverexcLim2 and UnderexcLimIEEE2 records. The fixture uses `ifag` so the
machine exposes the field-current signal required by both sourced limiter
equations. The importer composes both limiter outputs into DC4B's OEL/UEL ports;
the combined graph passes its nonzero-P/Q initial DAE residual check. This
closes the limiter association gap for DC4B. The separate terminal-sensing
parameter remains zero because no canonical RDF field supplies it. No RMS
models were changed.

## 2026-10-29 — TGOV4 native catalogue and continuation handoff

Registered the existing composed TGOV4 valve, steam and boiler chain as a
native RMS catalogue model and exposed it in the dynamic editor. A focused
catalogue test constructs the model and checks all 11 mode-0 example state
derivatives at initialization; all 36 TGOV4 valve/steam/boiler tests pass.
This does not promote DYR coverage: the builder still uses example defaults,
the source's PLU/EVA and close-timer logic is incomplete and machine-linked
CV/IV operating-point initialization is unresolved. Profiles 34/36 remain
gated and no source trajectory equivalence is claimed. No RMS solver/problem
files were touched.

Follow-up against PAGV2 Figure 18.11 corrected the boiler friction relation:
the diagram explicitly subtracts `Kb × main steam flow` from drum pressure.
The builder now uses `Pboiler = Pdrum - Kb * mSHP` and the equilibrium seed
`Pdrum = Pboiler + Kb * mSHP`; a focused test distinguishes this from the prior
multiplicative interpretation. The source trajectory comparison remains open.

## 2026-10-29 — TGOV4 boiler drop and relay measurement paths

Read the rendered PAGV2 35.2 block diagram at source resolution. Corrected the
boiler friction relation to the diagram's subtractor: `Pboiler = Pdrum - Kb *
mSHP`, with `Pdrum = Pboiler + Kb * mSHP` at initialization. Added the two
source PLU/EVA washout filter states and their signed rate/unbalance outputs,
then connected them optionally to the thermal composite (machine current stays
an input; power and reheat pressure are connected internally). A four-CV,
two-IV composite with both monitors has exactly 17 states and zero state and
algebraic residuals. Forty-one focused TGOV4 tests pass. Relay threshold/timer/
latch and valve close logic, machine operating-point derivation, DYR binding,
and source trajectory comparison remain open. Coverage remains 188/445; no
solver files changed.

The TGOV4 handoff now includes a source-field closure matrix separating native
continuous equations from unmapped DYR fields and relay/mode behavior. No
existing procedural latch matched the source's PLU rate-timer plus unbalance
AND gate, so none was reused with different semantics. Binding remains pending.

## 2026-10-29 — Independent TGOV4 PLU/EVA diagram correction

Archived PowerWorld's official Block Diagrams 15 PDF and pinned its size and
SHA-256 in `SOURCES.md`. Its TGOV4 logic diagram independently confirms the
PLU unbalance sum is reheat pressure minus generator current; corrected the
native monitor and strengthened the polarity regression. The figure also
confirms the PLU Timer → AND → LATCH and EVA AND → OR paths. Threshold sign/
magnitude semantics, timer reset, valve timing, and DYR mode behavior remain
unresolved, so coverage is not promoted. The focused TGOV4/schema suite passes
(44 tests), coverage is 188/445, and no RMS solver/problem files changed.

## 2026-10-30 — TGOV4 rate integrators and continuation checkpoint

Read PAGV2 printed pages 263–270 and rendered its TGOV4 diagrams. The source
text defines the PLU TIMER as sustained rate pickup; after expiration it ANDs
the still-active rate condition with unbalance, sets a latch, and resets it
when unbalance falls below threshold. EVA is a rate/unbalance AND. The two
washout memories are the PLU/EVA rate states listed in ModelLibrary pages
410–412; removed duplicate integral states. The maximum four-CV/two-IV native
composition is 17 states and passes zero state/algebraic residual checks.
Threshold outputs remain disconnected from valve servos pending per-valve
delays, closing rates, individual closed times, and reopen scheduling. Focused
TGOV4/schema tests pass (49), coverage check remains 188/445, and the six RMS
solver/problem files are unchanged. DYR binding, machine operating-point
mapping, valve event scheduling, and PSS/E trajectory comparison remain open.

## 2026-10-30 — TGOV4 sustained PLU timer and latch

Extended the existing serializable `TimeDelayLogic` with an opt-in continuous
source mode. It cancels a pending pickup when the comparator drops, restarts on
the next pickup, and schedules exact timer expiry through the procedural event
interface; default history-delay behavior is unchanged. TGOV4 now requires the
rate threshold to remain active through TIMER, combines timer-ready, current
rate, and unbalance conditions to set the PLU latch, and resets that latch only
when PLU unbalance falls below its level. Mode 0 omits the logic; mode 1 remains
rejected; mode 3 adds the documented EVA rate/unbalance AND. Relay-trigger
outputs remain disconnected from valve demands until per-valve close, hold, and
reopen states are implemented. TGOV4/schema/editor serialization tests pass
(61); EMT procedural logic regressions pass (21); combined focused checks pass
(82); coverage remains 188/445.
The six RMS solver/problem files remain untouched.

## TGOV4 per-valve fast close and continuation handoff

Connected PLU/EVA relay triggers to each control/intercept valve's configured
close-start delay, positive fast-closing rate, individual closed-time hold,
and return to governor demand. Added a per-valve armed latch so a relay signal
that stays high through the hold does not immediately start another close
cycle. The valve hold starts when position reaches the numerical zero
threshold; the close-start delay is processed on accepted procedural steps,
so both details still need comparison with PSS/E event timing. Updated
`TGOV4_CONTINUATION.md` and `STEAM_GOVERNORS.md` with the implementation state
and the next checks. PAGV2 Figure 18.12 confirms PLU drives the CV timer bank
and PLU OR EVA drives the IV timer bank. The PLU latch also removes load
references and ramps CV reference down to `MIN_LOAD_REFERENCE`; this path is
still unimplemented and blocks source-binding promotion.

Combined focused RMS, PSSE schema, Dynamic Editor serialization, and EMT
procedural tests pass (83). The model remains unbound to DYR: machine-linked
operating-point derivation, complete ICON/CON mapping, unsupported mode 1, and
PSS/E trajectory comparison remain open. Coverage stays 188/445 reviewed,
1 projection, 256 pending, and 181 catalogue entries. No RMS solver/problem
files were edited.

## 2026-10-29 — GovSteamEU asynchronous steady-state boundary

The governor reference selector previously treated the model's `omegaRefPu`
port as a second power reference, skipping its operating-point initialization.
It now prefers power references and uses `omegaRefPu` only when no power
reference exists. The GovSteamEU initializer separately seeds `PRefPu` from
solved electrical MW and `Pm0Pu` from solved shaft MW. This clears the machine
torque and governor power-error residuals. The remaining `limIntegratorCv`
residual is sourced: IEC 61970-302:2023-06 §5.3.6.52 note 7 states the model
assumes zero resistive and mechanical losses in steady state (`Pe=Pm`). The
induction-machine fixture has unequal solved shaft/electrical power, so the
zero-residual matrix marks that case strict xfail and the importer warns when
the powers differ. Synchronous GovSteamEU residual checks pass (8); lossy
asynchronous transient behavior remains unverified. No RMS templates changed.

## 2026-10-29 — ExcAC3A feasibility continuation checkpoint

Rechecked the ExcAC3A equations and consistent-initialization path. Its
`Vemin` and `Vfemax`-derived limits are passed to the differential-state
realization, not stored as `Block.inequalities`. The RMS consistent initializer
holds differential states fixed and checks algebraic residuals; CGMES conversion
also happens before solved network inputs are available. Therefore neither a
generic inequality check nor an importer warning can safely close this gate.
Keep the sourced rectifier-derived `Ve` seed unchanged. The remaining concrete
work is a model-aware feasibility check at a solver candidate stage with
resolved machine/network values, covering field-state bounds and rectifier and
amplifier limits. The CGMES handoff and inventory row now record this runtime
boundary explicitly. No runtime or RMS-template code changed.

## 2026-10-29 — CGMES MechLoad1 motor association coverage

Rechecked the MechLoad1 importer against its synchronous-motor equipment
association. Direct-axis synchronous motors use the canonical `motor` mode,
require nonpositive solved P, bridge circuit-base shaft power to machine-base
torque, and apply the motor sign to `Tm`. Four salient-pole/round-rotor and
simplified-direct-axis/subtransient model residual cases pass at 50 MW nonzero Q
with a 200 MVA machine base on a 100 MVA circuit. Simplified-machine and
asynchronous-motor residual checks pass as well. Corrected the stale combined
load/governor fixture: its positive-P motor point must be warned and retained as
separate model records; the source defines no summation topology for two
independent `Tm` producers. Updated the inventory and continuation handoff.

## 2026-10-29 — ExcAVR5 residual validation boundary

Rechecked ExcAVR5 conversion, equation mapping, detailed-machine association,
and its dedicated operating-point seed branch. The parameter/equation and
association tests pass. A trial composed residual assertion at nonzero P/Q
failed first in the machine `EqPrime` derivative because the existing
association fixture has no machine-consistent solved P/Q state. Removed the
invalid assertion and recorded the exact fixture gap in the test TODO, model
inventory, and continuation handoff. No ExcAVR5 or RMS equations were changed.

## 2026-10-29 — CMLD/ACMT user-load source contract correction

The 35.2 Model Library defines ordinary CMLD and ACMT as `USRLOD` wrappers,
not direct built-in DYR rows. Replaced the earlier synthetic direct-record
test path with exact user-load schema contracts: CMLD has two zero internal
ICONs, 133 CONs, 27 states, 146 VARs and reserved ICON allocation 48; ACMT has
zero ICONs, 35 CONs, 9 states, 29 VARs and reserved ICON allocation 16. Scope
`IT` values are checked for bus/owner/zone/area/all variants. The CMLD static-
only binding now resolves through the recognized `USRLOD` model name, and the
release-36 profile remains gated. ACMT is parser-supported but has no complete
stateful native template or source binding. The focused load-parser, binding,
static-component and adjacent CIM suite passes (178). The coverage generator
check and `git diff --check` pass; coverage remains 193/445 reviewed bindings,
one documented projection, 251 pending and 182 native catalogue entries. See
[CMLD_COMPOSITE_LOAD.md](CMLD_COMPOSITE_LOAD.md) for the precise next steps:
ACMT motor D, composite host/initialization, and the omitted feeder,
transformer, electronic, CIM6 and protection branches. No solver/problem files
were changed, and no PSS/E trajectory equivalence is claimed.

## 2026-10-30 — ACMT source equation kernels

Added internal ACMT components for the source running/stalled P/Q curves,
voltage/frequency filters, and thermal temperature/trip-fraction channels.
Focused tests cover nominal power-factor normalization, running curves,
frequency response, stall impedance, thermal response, measurement lag and
zero-time reductions (10 ACMT tests). ACMT remains unregistered and unbound:
stall/restart timers, contactors, UV relay, motor-base allocation, initial
thermal inputs and host composition remain. Coverage is unchanged.

Archived the official WECC April 2021 composite-load specification with its
byte count and SHA-256 in `SOURCES.md`. It details AC motor A/B stall/restart,
UV trip fractions, contactor hysteresis and thermal trip fractions; the
PSS/E-specific definite-time UV labels remain authoritative where they differ.
Added the thermal channel for the `I²Rstall` temperature filter and the
instant/linear trip curve. The targeted ACMT, CMLD and schema/binding suite now
passes (47 tests); `py_compile`, the generated coverage check and
`git diff --check` pass. A transient import failure from a separate CGMES edit
is no longer present in the current tree. No solver or CGMES files were changed,
and no source coverage was promoted.
