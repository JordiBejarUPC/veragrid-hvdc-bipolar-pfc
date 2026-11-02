# Renewable generation controls

## Evidence and release boundaries

The archived IEC 61400-1:2005+AMD1:2010 and IEC 61400-2:2013 standards concern
turbine design integrity, safety, and design-load cases (Part 2 clause 7.5
covers aeroelastic simulation cases). They help define external design
scenarios, but do not specify the IEC 61400-27-1 electrical RMS component
equations used by CGMES. They are not equation sources for the generic wind
blocks below. The IEC 61400-27-1 and IEC 61970-302 sources remain the governing
references for dynamic component equations and their CGMES associations.

The EPRI June 2015 guide (report 3002006525) and WECC's January 2014
second-generation specification describe the coordinated REGC_A, REEC_A and
REPC_A chain. Both are downloaded in [sources](SOURCES.md). The
[PowerWorld REGC_A diagram](sources/powerworld_regca_converter_reference.pdf)
provides a separate simulator's converter reference. The 2023 update and
2026 validation guide are separate evidence snapshots; their changes must not
be attributed automatically to the older library sheets.

The supplied 35.2 REGCA1 sheet, section 17.3, specifies **one ICON and fourteen
CONs**, including Accel. The supplied 33.10 inventory uses REGCAU1 in a user-model
wrapper. A raw name alias would lose allocation counts and calling convention.
Source identifiers and the original wrapper must remain inspectable.

## Required native assembly

1. A converter model injects active/reactive current into the actual network.
   Use the native bus voltage magnitude and angle with an explicit plant power
   base; do not attach a synchronous-machine rotor as a proxy.
2. REGC_A owns converter and voltage-filter memories, low-voltage active-current
   management, recovery ramping and high-voltage reactive-current management.
3. REEC_A supplies live current commands using electrical control modes,
   voltage support, current priorities and limits.
4. REPC_A adds plant-level references and monitored-bus/branch measurements.
   Plant control is optional; absent references must initialize from power flow.
5. A connected power-flow point must satisfy both network injection and every
   controller state equation. Serialization/runtime duplication must preserve
   the measurement and command connections.

Existing native REECB/REECC/REPCA/REGCbCS and complete wind-current-source
assemblies are reuse candidates, not evidence of a reviewed DYR mapping.
Each needs an equation/port audit against its intended model and edition.

## Open distinctions

- REGC_A and REGC_B have different network/current-control assumptions.
- REEC_B is a historical model; modern replacement guidance does not establish
  equation-by-equation equality with REEC_A.
- Iqr rate limits, current-sign convention, terminal versus filtered voltage,
  low-voltage recovery and zero-time branches need independent tests.
- Accel is an iteration aid in the source tool. It must not become an invented
  physical time constant.
- Generic-model tests are not vendor-model validation or proof that all inverter
  controls are represented.

## Converter/network distinction found during review

The January 2014 WECC specification Appendix A places high-voltage reactive
current management in a network-iteration flowchart. Its temporary correction
is updated by `Accel*(|V|-Vtmax)` during iteration, the source current is clipped
at `qmin`, and the temporary value is cleared after convergence. That GE/WECC
procedure is distinct from the PSS/E REGCA1 `KHV` characteristic. The PSS/E 35.2
Model Library lists `KHV` as the overvoltage compensation gain, `VOLIM` as its
voltage threshold, `IOLIM` as the negative current limit, and `ACCEL` separately
as an acceleration factor (`0 < ACCEL <= 1`). The native PSS/E path therefore
uses the bounded static current correction `min(KHV*max(|V|-VOLIM, 0),
max(Iq-IOLIM, 0))`; `ACCEL` is retained as source numerical metadata and does not
change the converged physical output. This interpretation matches the public
[ANDES REGCA1 implementation](https://github.com/CURENT/andes/blob/master/andes/models/renewable/regca1.py),
which applies `KHV` to voltage excess and bounds the reactive current at `IOLIM`.
No physical state or solver hook is added. The connected phasor regression checks
the current law under reactive-load perturbation and restoration. Time-domain
high-voltage disturbance recovery, zero-TG hybrid limits and complete
REECA/REPCA wiring remain open before source binding.

Reactive recovery limits depend on the sign of the initial reactive operating
point: the upper state-rate bound applies for initially positive Q, the lower for
initially negative Q. Network Iq uses the opposite sign from positive injected Q.
The low-voltage active-current multiplier uses live terminal voltage; the LVPL
ceiling uses filtered voltage. The EPRI REGC_A diagram places LVPL before the
`1/(1+s*Tg)` active-current lag. PowerWorld's 2019 rate-limit note defines
`Rrpwr` as a directional bound away from zero: for nonnegative `Ip`, the upward
rate is limited and the downward rate is unrestricted; for nonpositive `Ip`,
the downward rate is limited and the upward rate is unrestricted. Therefore a
falling filtered-voltage LVPL target lowers the lag state through its ordinary
`Tg` response, without an extra sampled ceiling or output clip. The template
implements this moving target and directional derivative; a focused equation
test verifies an unrestricted negative derivative when the target falls.
Connected time-domain LVPL-fault recovery still needs validation, and no
renewable binding is counted complete here.

## Connected current-source host (2026-10-28)

`current_source_host.py` now provides the generator/network boundary needed by
the renewable control chain. The controller commands positive active and
reactive current on generator MVA base. The host sends
`P = Vm * Ip * Snom/Sbase` and `Q = Vm * Iq * Snom/Sbase` into the RMS network;
the phasor network converts these to positive injected complex current
`conj((P + jQ)/V)`. Its current commands initialize from the individual
power-flow generator P/Q and live terminal voltage. Polar and phasor voltage
coordinates have separate native interfaces. The host declares `generator_snom_mva` and `Sbase` mappings for the
`Snom/Sbase` factor. The current phasor RMS path does not resolve those mappings
for this custom current-source block: the connected current-base regression
fails with a factor-of-two error for a 50 MVA generator on a 100 MVA system
base. Resolving that mapping requires a solver-side change, which remains out of
scope; the phasor path is therefore not cleared for renewable DYR binding.

The connected tests cover P/Q initialization, a perturbed current command,
polar RMS integration, and save/load plus deep-copy ownership. This host is not REGC_A: it does not yet
contain Tg, LVPL, recovery, high-voltage current management or REEC/REPC
control. No PSS/E renewable source record is promoted by this milestone.

`regca1_low_voltage.py` now extends that host with the two converter-current
memories and filtered terminal-voltage memory. Its active-current lag initializes
from the LVPL-limited command, rather than the unrestricted power-flow current
command, so the seeded state is consistent with the documented LVPL-before-lag
path. A connected depressed-voltage initialization test verifies that the PF
current command can exceed the LVPL target while the `Ip` state seeds at the
target. Zero Tfltr reduces algebraically; zero Tg with finite rate limits is
rejected pending a hybrid current memory.
The native state layout follows the PSS/E 35.2 section 17.3 order:
active current, reactive current, then filtered voltage when present.
Its LVPL ceiling follows filtered voltage; its separate
active-current output multiplier follows live voltage. The active-current
recovery rate is directionally limited, while the reactive recovery limit is selected
from the initial power-flow Q sign. The focused expression checks, a
connected phasor operating-point check and a connected polar integration
check pass. This is a low-voltage core only:
PSS/E high-voltage reactive-current correction is represented by the native
bounded KHV current law and checked in a connected phasor case; connected
time-domain LVPL-fault recovery and zero-Tg hybrid rate limits remain open.
At this implementation checkpoint the DYR binding was not enabled; the later
restricted import milestone is recorded at the end of this note.

The archived PowerWorld REGC_A converter diagram's 2019 rate-limit revision
specifies that `rrpwr` limits current rise for positive `Ip` and current fall
for negative `Ip`; at zero it limits the direction of the new request. The
native low-voltage core now applies this directional law, with expression
checks for negative current and both zero-current departures. The January
2014 WECC Appendix A flowchart confirms that high-voltage correction is
updated during the algebraic network iteration and cleared after convergence;
the static converter expression must not substitute for that procedure.

The 35.2 `REGCA1` direct record is now parsed as `LVPLSW` plus the fourteen
CONs from Model Library section 17.3, ending in `ACCEL`. Truncated records
are invalid. The 33.10 `REGCAU1` user-model wrapper now has its own
`101,1,1,14,3,4` allocation and ordered payload; 33 and 34 direct layouts
remain unreviewed. These parser schemas preserve records only: no converter
binding is active.

The 35.2 `REECA1` electrical-control record is also preserved with six ICONs
and 45 CONs (section 18.2). `REPCA1` and `REPCTA1` each preserve seven ICONs,
including the quoted monitored-branch circuit ID, and 27 CONs (section 23.2).
These are parse-only layouts; no complete controller is attached to the
current-source host yet. Earlier direct layouts remain unreviewed.

The 35.2 battery-specific `REECC1` record is now preserved as a separate
five-ICON, 45-CON schema from section 18.4. Its ICON order is `VCBUS`,
`PFFLAG`, `VFLAG`, `QFLAG`, `PQFLAG`; the trailing constants include the four
reactive and four active voltage-current pairs followed by discharge time and
SOC limits. The inherited v36 schema is explicitly disabled because only the
35.2 sheet has been reviewed. No native battery-energy, SOC-limit or auxiliary
power-injection equations are claimed yet, so this parser addition does not
enable REECC1 import.

PSS/E 35.2 Model Library §18.4 (pp. 678–680) defines five ICONs and seven
states. Its table resolves the selector meanings: `PFFLAG=1` selects PF
control; `VFLAG=1` selects Q control rather than voltage control;
`QFLAG=1` enables voltage or Q control rather than PF/Q control; and
`PQFLAG=0` gives Q current priority. It also defines the four ordered
reactive and active voltage-current pairs, `SOCini`, `SOCmax`, `SOCmin`, and
the discharge-time constant `T`. The earlier note about the following page
being headed REECA1 was an extraction-boundary error: that page belongs to
the preceding section, while the REECC1 tables continue on pp. 678–680.

PSS/E 35.2 §18.4 does not provide REECC1's state equations or a block diagram.
Its parameter table marks discharge time `T` as `<0`, but the PSS/E 35.3
Release Notes identify that sign as a documentation error and correct it to
`T>0`. The native battery stage therefore maps only positive `T` and rejects
negative values.
The archived WECC REEC_C specification does provide an equation-level battery
stage: `ds7/dt=Pgen/T`, `SOC=SOCini-s7`, the upper SOC boundary disables
charging (`Ipmin=0`), the lower boundary disables discharge (`Ipmax=0`), and
`Paux` is added after the active power-order/voltage conversion. A native
`reecc1_battery.py` implements the energy state, SOC signal, SOC-dependent
`Ipmin`/`Ipmax` bounds and auxiliary current summation. It is connected to the
existing REGCA1/REECC1 current-source chain with bidirectional active power.
The restricted PSS/E 35.2 importer maps local constant-Q, constant-PF and
local-voltage modes, initializes controls from solved P/Q, and rejects remote
measurements, unsupported selector combinations, nonpositive `T`, and wind
mechanical records. The PSS/E 35.2 sheet says `Paux` can be connected to an
auxiliary signal model; this binding assumes no such signal is attached, since
the source auxiliary-device interface remains unimplemented. No trajectory
comparison is claimed. Profiles 33/34/36 remain unreviewed.

The PSS/E 35.2 §17.1 `DERA1` direct record is now preserved with six ICONs and
41 ordered CONs. Its v36 schema is disabled because that release's source sheet
has not been checked. Parser tests cover the selector/field order, truncation,
and release ownership. The native template now assembles the source stages at
a network-facing current source, and the 35.2 importer maps its exact direct
record. The binding requires zero machine RTRAN/XTRAN as PSS/E §17.1 Note 9
specifies. Focused import plus invalid-Tg and transformer rejection tests pass.
Frequency is estimated from accepted wrapped bus-angle samples. The restricted
binding is counted as reviewed, but no PSS/E trajectory equivalence is claimed;
the sampled derivative remains a known behavior difference to validate.

The archived WECC DER_A proposal is equation-level corroboration, not a
drop-in specification for the Siemens record. Its ten-state core includes
voltage/frequency and power transducers, Q and P control, current lags, and a
frequency-feedback PI whose power feedback is taken from `Pord`. It specifies
partial voltage-trip recovery using `Vrfrac`, four independent voltage timers,
and two frequency-trip timers; the PSS/E table exposes the corresponding
parameters and states; the timed paths are now represented by the native
protection component and covered by runtime transition tests. WECC's proposal also names an explicit source
reactance `Xe`; that is absent from the PSS/E 35.2 DERA1 41-CON record, whose
note instead requires the attached machine's implicit transformer fields to
be zero. The binding rejects nonzero implicit machine transformer impedance
and does not add WECC's `Xe` to the PSS/E DYR record. The native host uses the
existing network current-source boundary; accepted-step bus-angle
differentiation remains a source-comparison limitation.

The 33.10 `REECAU1`, `REPCAU1` and `REPCTAU1` `USRMDL` wrappers are also
parsed under their exact section 18.2/22.1 allocation contracts. Tests
check all ICON/CON fields, quoted plant branch ID, wrong NS/NV counts,
truncated data, and release ownership. Versions 34–36 retain these older
wrappers without promoting their unreviewed schemas or bindings.

The 35.2 relay sheets (§32.1 and §32.4) specify monitored bus, target
generator bus/ID, lower and upper thresholds, pickup delay `TP`, and breaker
delay `TB`. The existing standalone threshold templates do not yet resolve
the PSS/E monitor references to RMS bus frequency/voltage or the generator
trip event contract, so they remain unbound. In particular, `FRQTPA` and
`VTGTPA` trip only the named generators; their `*DCA` counterparts disconnect
the whole generator bus. The shared catalogue relay builder now takes explicit
pickup and breaker defaults instead of silently inserting 50 μs and 83 ms;
those defaults were not specified by the PSS/E sheets and must come from the
source record when a binding is added.

The 35.2 generator sheets (§1.4–1.7) distinguish `CIMTR1` through `CIMTR4` by
motor/generator role, five versus six states, single/double-cage transient
parameters, speed-dependent load torque, starting torque/power, and angle
deviation. Restricted 35.2 bindings for CIMTR1–4 now connect the native five-
or six-state kernels to generator P/Q ports, solve and seed their double-cage
unsaturated operating points, scale powers from machine to system base, and
include the source initial-condition Mvar correction. Saturated and single-cage
cases, nonzero generator step-up impedance, and other release profiles remain
rejected. CIMTR3/4 require in-service RAW machines; their starting-only
`SYNPOW` and `SYNTOR` values are validated and ignored for these post-start
imports. The `CIM5xx`, `CIM6xx`
and `CIMWxx` load sheets (§9.2–9.4) add machine-base conversion, voltage-trip
and breaker timers, and distinct constant, polynomial, and WECC torque laws.
No PSS/E binding should be enabled by reusing those generic machine builders;
these families need dedicated equation/state implementations and load-event
integration.

The 35.2 CIMTR1–CIMTR4 DYR schemas preserve each direct record's exact CON
order and one `MEMORY` ICON. CIMTR1 and CIMTR2 have distinct native five-state
components, with generator injection signs for CIMTR1 and absorbed motor signs
plus the `Tnom*speed**D` load-torque law for CIMTR2. CIMTR3/4 add rotor-angle
deviation; CIMTR4 uses the same source torque law. All four bindings require
unsaturated two-cage records with the documented source impedance, zero step-up
impedance, correct source P sign, an in-service machine, and no accompanying
governor/controller. PAGV2 states CIMTR1/CIMTR3 `SWITCH` does not affect model
behavior; the binary fields are still validated.

PSS/E 35.2 sections 9.2–9.4 now also have exact direct-record schemas for all
five scope suffixes of CIM5, CIM6 and CIMW. They preserve each family’s one `IT`
ICON and its 19-, 23- and 21-CON layouts, respectively. v33/v34/v36 remain
unreviewed. This is parser coverage only: the load model's owner/zone/area/bus
target expansion, motor-base initialization, voltage/breaker relays and
source-specific sixth-order motor equations still prevent native conversion.

The `CIMTR1` catalogue builder accepts the 35.2/33.10 unsaturated two-cage
values `T'`, `T''`, `H`, `X`, `X'`, and `X''` and maps them into the shared
fifth-order induction kernel. Garcia Esteves' equation-level transient-stability
paper is archived as `sources/induction_machine_transient_stability_2016.pdf`;
its double-cage section gives the four primed-axis voltage derivatives, torque,
and network voltage equations, while PSS/E PAGV2 §15.5 identifies CIMTR1 as a
single- or double-cage rotor-flux model and specifies `ZSORCE` selection. This
resolves the prior claim that no equation-level double-cage source was available.
The expanded state matrix on the paper's rendered page 4, equation (28),
confirms skew d/q slip coupling and resolves the earlier apparent first-pair
conflict, which came from misreading the compact equation (23). It also exposed
opposite slip signs in the native subtransient pair: the d-axis state must add
`-ωs·s(E'q-E''q)` to `dE'd/dt`, and the q-axis state must add
`+ωs·s(E'd-E''d)` to `dE'q/dt`. Those two native signs are corrected and tested
numerically against equation (28). The paper uses absorbed-current signs while
the native network wrapper uses generator injection signs. The stator-equation
mapping is `id_paper=-ir_native` and `iq_paper=-ii_native`, with the d/q flux
states unchanged. Substitution recovers both paper stator voltage equations;
paper absorbed P/Q are the negative of native injected P/Q for CIMTR1/3 and
equal native absorbed P/Q for CIMTR2/4. A focused regression checks these
equations and role signs for a solved point. This closes the stator and
power-sign mapping, but is not a PSS/E trajectory comparison and does not
independently establish transient state equivalence beyond the separate
equation-level kernel checks. `Xl` is retained and validated but does not occur in the paper's
unsaturated state equations. PSS/E's listed `E1/SE1/E2/SE2` saturation behavior
also remains unexplained by the source material currently archived. The builder
rejects single-cage reductions and nonzero saturation rather than silently
dropping them.

`reeca1_current_limit.py` implements the electrical controller's VDL1/VDL2
current-capability component from Model Library section 18.2 and the WECC
second-generation specification Appendix B. Each curve accepts two to four
strictly ordered voltage points with nonnegative current values, holds endpoint
currents outside the range, and interprets zero voltage in an optional source
pair as a terminator. A
positive `TRV` adds the source voltage-measurement state ahead of both VDL
tables; zero `TRV` passes terminal voltage directly. The PQFLAG choice
reserves the selected channel before applying the remaining
converter-current circle to the other channel. Appendix B calculates that
remaining capability from the *commanded* priority current, even if its VDL
curve clips the delivered current. The reactive capability is now an explicit
native algebraic output for the Q/V regulator path. Focused tests cover both
priorities, interpolation including descending current segments, endpoint
clamping and malformed pairs. At this component-only checkpoint the remaining
controller states and source binding were pending; the later connected
controller and restricted DYR binding are documented below.

`renewable_partial_chain.py` now feeds those limited current commands into the
REGCA low-voltage converter stages on the same generator MVA base. It retains
the power-flow current orders as event inputs and uses the existing terminal
voltage bus for VDL evaluation in polar and phasor formulations. A positive
`TRV` state is included in the connected chain and seeded from the solved
terminal voltage. Connected polar integration and phasor initialization
checks pass. The current chain includes reviewed local REECA selectors,
voltage-fault reactive support and optional generator-local REPCA1 control.
Its source binding remains restricted: nonzero REGCA KHV, remote measurements,
and unreviewed selector combinations are rejected, and the active-current
fault hold is not represented.

The optional `reeca1_active_power.py` stage adds the 35.2 REECA1 `TPORD`
power-order lag, `PMIN`/`PMAX` bounds, and conversion of `Pord` to `Ipcmd` by
the filtered terminal voltage with the source's 0.01 pu floor. In the connected
chain, `Pref` initializes from the generator power flow on its machine MVA
base. A scheduled `Pref` step changes the native generator's active power.
The standalone component now also has the source's `PFLAG=1` branch:
`Pref` is multiplied by turbine speed before the `Pord` lag. It exposes
an explicit speed input; the connected chain exposes a unity-initialized
`TurbineSpeedOrder` event input, and a connected speed step changes generator
power. The optional WTDTA connection is described below. When both
`dPmax` and `dPmin` are supplied, a Pref rate-limiter memory precedes the
PFLAG branch. Its 1 ms tracking layer follows the established native REEC
implementation; the source diagram has no internal tracking time constant.
Connected rise/fall tests bound the reference derivative at the selected
rates. Fault-time active-current hold remains absent, so imported active-power
behavior carries this explicit restriction.

`wtdta1_drive_train.py` now supplies that speed from the source's shaft
physics. The 35.2 Model Library section 19.4 defines `H`, `DAMP`, `Htfrac`,
`Freq1`, and `Dshaft`; the archived PowerWorld WTDTA1 diagram shows
`Ht=H*Htfrac`, `Hg=H-Ht`, shaft stiffness from `Freq1`, the turbine and
generator swing equations, and rotor-angle integration. The native
two-mass block keeps the PSS/E four-state order (shaft twist, turbine
speed, generator speed, rotor-angle deviation). `Htfrac=0` reduces to a
one-mass generator speed and angle, avoiding zero-inertia division. The
partial chain feeds live generator electrical power to the shaft on the
machine MVA base and routes generator speed to the REECA1 PFLAG branch;
an event input supplies mechanical power. Its Pref seed divides solved
power by the initial generator speed. Both unity and non-unity speed
operating points initialize and respond to mechanical-power events.
The 35.2 WTDTA1 binding is now enabled inside the restricted REGCA1/REECA1
assembly. It uses the solved machine-base power, the source 50/60 Hz case
frequency, and unity initial speed; it does not infer a speed state from RAW.
The 33.10 WTDTAU1 wrapper now uses the same reviewed physical mapping; profile
36 remains gated.

`wtara1_aerodynamic.py` now connects pitch angle in degrees to the drive
train's mechanical-power input. The 35.2 Model Library section 21.3 lists
`Ka` and initial pitch `Theta0`; 33.10 uses the `WTARAU1` user-model
allocation `105,0,0,2,0,1`. The archived WECC, EPRI and PowerWorld block
diagrams show `Pm = Pm0 - Ka*Theta*(Theta-Theta0)`, including the live-pitch
product. EPRI prose calls the response linear and the data-sheet unit label
is `pu/degrees`, so the diagrams are the explicit equation evidence used
here; neither prose nor the unit label was silently substituted for that
product. A connected pitch step changes shaft speed and generator P.
WTARA1's 35.2 direct record and 33.10 WTARAU1 wrapper now bind with WTDTA1;
profile 36 remains gated. WTPTA1 supplies the blade angle when configured;
the event input remains available for a partial chain without pitch control.

`wttqa1_torque.py` now implements the 35.2 section 22.1 torque controller's
power measurement lag, four-point power-to-speed curve, speed-reference lag,
TFLAG-selected error, bounded/fault-frozen torque PI and generator-speed
multiplication before the REECA1 power-reference input. Curve power points
use TRATE when positive and machine MVA when zero; the all-zero source curve
selects 1.0 pu speed. The partial chain feeds it live generator Pe, WTDTA1
generator speed and REECA1 fault flag, and selects REECA1 `PFLAG=0` because
the torque controller has already multiplied by speed. The 35.2 direct record
binds with WTDTA1; the PSS/E 33.10 `WTTQAU1` wrapper uses machine-other IC=505,
not the generic renewable-torque IC=108, and its allocation is
`505,0,1,15,3,3`. Profile 36 remains gated. PowerWorld's HTML TFLAG
labels differ from the PSS/E 35.2 sheet; the source sheet and both published
block diagrams select TFLAG=0 speed error and TFLAG=1 power error here.

`wtpta1_pitch.py` implements the 35.2 section 20.3 Type 3 pitch controller.
The WTDTA1 turbine speed minus WTTQA1 speed reference is combined with
`Kcc*(Pord-Pref)`; speed and power errors enter separate bounded PI paths.
Their sum drives the blade lag subject to pitch-angle and pitch-rate stops.
The WTARA1 `Theta0` seeds the blade and the two PI memories. The partial
chain connects REECA1 Pord and the plant Pref input to the controller and
feeds blade angle to WTARA1. The 35.2 direct record binds when all required
Type 3 mechanical records are present. The 33.10 `WTPTAU1` wrapper uses
allocation `104,0,0,10,3,1` and now binds with those hosts; profile 36 remains
gated. The official
PowerWorld WTPTA1 diagram is archived alongside
the WECC and EPRI diagrams.

`repca1_active_plant.py` now realizes the active half of the 35.2 section
23.2 plant controller: measured-power filter, optional `FFLAG=1` frequency
deadband and asymmetric droop, `femin/femax` error limits, bounded `Kpg/Kig`
PI, and the `Tg` Pref lag. For the source's branch-zero generator-local case,
the partial chain measures that generator's live power on its machine base.
It connects plant Pref to REECA1 direct-power mode without WTTQA1, or to
WTTQA1 Pref0 with the Type 3 chain. Plant power order and frequency are
explicit event inputs; no bus-frequency or monitored-branch measurement is
inferred. Connected dispatch, frequency and Type 3 pitch/plant tests pass.
`repca1_reactive_plant.py` implements the source Q or local voltage selector:
filtered measured Q for `REFFLAG=0`; filtered `Vreg+Kc*Qgen` for
`REFFLAG=1, VCFLAG=0`; or filtered
`|Vreg-(Rc+jXc)conj((Pgen+jQgen)/Vreg)|` for the generator-local,
`REFFLAG=1, VCFLAG=1` case. Both paths use the signed deadband, `emin/emax` error
limit, bounded `Kp/Ki` PI, voltage-frozen integral below `Vfrz`, and the
`Tft/Tfv` output lead-lag. For the generator-local branch-zero case, the
partial chain feeds live generator Q and terminal voltage and sends plant
Qext to the REECA1 constant-Q path. Vref initializes from compensated
power-flow voltage. Connected Q, droop-voltage and line-drop voltage
dispatch plus direct freeze and complex-current checks pass. The 35.2
REPCTA1 record and its 33.10 REPCTAU1 wrapper now bind the local active plant
path through the required WTTQA1 Type 3 torque controller; profile 36 remains
gated.
Nonlocal monitored bus/branch measurements and REPCA frequency response
remain pending.

`reeca1_voltage_support.py` adds the source's immediate (`Thld=0`)
voltage-fault injection path. The fault flag uses live terminal voltage and
is active at both threshold equalities: the source note defines it as zero
only for `Vdip < Vt < Vup`. The signed `Vref0 - Vt_filt` error uses the REECA voltage
filter, then passes through `dbd1`/`dbd2`, `Kqv`, and `Iql1`/`Iqh1` before
joining the base reactive current order ahead of VDL/current-circle limiting.
`Vref0=0` samples the solved terminal voltage once. Focused tests cover the
two fault directions, threshold boundaries, filtering, deadband, bounds,
connected initialization, and a live reactive-load disturbance.
Signed `Thld` now uses a procedural zero-pickup, timed-dropoff state. While
the live voltage fault persists, the proportional `Iqv` path applies. After
clearance, positive `Thld` holds `Iqinj=Iqfrz` for that interval; negative
`Thld` keeps the live `Iqv` state for its absolute interval, as specified by
the 35.2 REECA1 note, before returning to zero.
The partial chain preserves this state and remaps its pickup voltage to the
connected bus; a connected polar run and a serialized timer-expiry check pass.
`Thld2` now samples the last faulted `Ipmax` at accepted steps and retains it
through a timed dropoff after voltage recovery. The current limiter uses that
held ceiling only during the recovery interval; normal VDL/current-circle
limits resume at expiry. The connected partial chain requires voltage-support
settings to supply the fault flag and preserves both procedural memories.
The exact fault-clearance sample still needs comparison with a PSS/E runtime;
the later restricted 35.2 direct and 33.10 wrapper bindings include this path.

`reeca1_constant_q.py` now implements the local constant-Q branch for
`PFFLAG=0`, `QFLAG=0` (either `VFLAG` value). It bounds `Qext` with
`QMIN`/`QMAX`, divides by filtered voltage using the 0.01 pu floor, and
applies the `TIQ` reactive-current lag before fault injection. In the
connected chain, `Qext` initializes from solved generator Q on its machine
MVA base. Scheduled Pref, Qext, and reactive-load events exercise active,
reactive, and fault-support responses in sequence. Constant-pf and Q/V
regulator modes were pending before the later selector binding described below.

The importer now enables local direct-power `PFFLAG=1/QFLAG=0`,
`PFFLAG=0/QFLAG=0`, and `PFFLAG=0/QFLAG=1` with either VFLAG value. It rejects
remote VCBUS, speed-dependent PFLAG, and `PFFLAG=1/QFLAG=1`. Both QFLAG=1 paths
include the source TIQ state; operating-point tests seed its memory to solved
reactive current. REPCA1 reactive dispatch stays gated for modes with a
competing REECA1 Q/V regulator.

`reeca1_constant_pf.py` adds the local constant-pf branch for `PFFLAG=1`,
`QFLAG=0`. It filters the generator's measured electrical power with `TP`,
then multiplies by the tangent of a power-factor angle captured from the
solved generator P/Q. This reference enters the shared `QMIN`/`QMAX` and
`TIQ` path. A connected Pref step changes the reactive output in polar RMS;
the same mode initializes from nonzero P/Q in phasor RMS. The shared
`THLD`/`THLD2` fault-recovery holds and `DPMAX`/`DPMIN` active-reference slew
are enabled on this path. Component boundary tests cover exact hold expiry,
and the connected-chain regression exercises fault recovery.

`reeca1_coordinated_qv.py` adds the `PFFLAG=0`, `VFLAG=1`, `QFLAG=1` path.
The Q PI takes bounded `Qext` minus measured generator Q and produces a
`VMIN`/`VMAX` bounded voltage reference. The voltage PI compares that
reference to filtered terminal voltage and produces Iq within the current
limit's live reactive capability. Both integrator memories freeze when the
source voltage-dip flag is active. The flag is now an explicit output of the
immediate voltage-support component. A connected Q-reference step changes
generator Q; polar and phasor operating points initialize from solved P/Q.
The source `TIQ` first-order lag follows the voltage PI, and its state seeds
from solved reactive current.

`reeca1_local_voltage.py` adds the `PFFLAG=0`, `VFLAG=0`, `QFLAG=1` path.
It adds the source `Vbias` to the local reference and reuses the same
fault-frozen, current-limited voltage PI stage. The native connected
reference initializes to solved terminal voltage minus `Vbias`, giving a
zero-error power-flow start; a connected reference step changes generator
Q. The source `TIQ` first-order lag follows this PI, with its state seeded
from solved reactive current. Hold timers and active-reference slew are
enabled; remote measurements, other selector combinations, and REGCA
high-voltage management remain pending.

Independent source check: PowerWorld's 2020 wind/solar modeling lecture, slides
66–70, explicitly places high-voltage protection in network boundary equations
and distinguishes it from converter lag Tg. The archive also includes Sandia
SAND2013-8876 (October 2013), *Generic Solar Photovoltaic System Dynamic Simulation
Model Specification*, by Ellis, Behnke and Elliott. Its report date is 2013 despite
the later OSTI hosting/publication metadata. These are independent evidence
snapshots; their platform-specific numerical procedures are not native dynamics.

## CGMES IEC wind equation-source boundary

The local 2.4.15 EA class notes identify `WindMechIEC` as the IEC 61400-27-1
two-mass model (§6.6.2.1) and `WindContPType3IEC` as the type-3 active-power
controller (§6.6.5.3). The archived 2013 DTU presentation by IEC 61400-27
convener Poul Sørensen includes the two-mass block diagram and parameter units;
the archived NREL 2011 report derives a dimensional two-mass state-space form.
Together they independently confirm the drivetrain structure, but neither
supplies the later IEC 2015/2020 per-unit equations and initialization rules.
The available WECC renewable documents describe REGC/REEC/REPC families and are
not equation-equivalent substitutes for these IEC CGMES blocks. The indexed
full text of IEC 61400-27-1:2015 recorded in `SOURCES.md` confirms the
one-dimensional aerodynamic block in §5.6.1.2/Figure 21 and the two-dimensional
linearization in §5.6.1.3/Figure 22 and Annex E.2–E.4. The two-dimensional
equation is implemented as
`paero = pavail + dptheta*(theta-thetazero) + (dpomega + dpv1*(thetav2-theta)/(2*thetav2))*(omega-omegazero)`.
The parser maps its seven canonical RDF parameters. The Type 3 pitch-angle
controller now implements the Figure 29 speed and power PI paths, `kpx`
power-to-speed cross-coupling, Annex G.8 directional anti-windup integrators,
and the Annex G.10 limited first-order actuator. Its ten RDF parameters are
mapped to the standalone controller. Type 3 composition connects controller
pitch to the aerodynamic input, drivetrain turbine speed to the pitch and
two-dimensional aerodynamic speed inputs, and aerodynamic power to the
drivetrain. `OmegaRefPu`/`PordPu` from the type-3 P controller,
The Type 3 P controller supplies `OmegaRefPu`/`PordPu` to the pitch model and
receives generator speed/air-gap power through turbine composition. When a
Type 3B source is present, `IpCmdPu` connects to its active-current input;
`PwtRefPu` and current capability remain host inputs when no supplying plant or
limiter block is available. Full equilibrium initialization remains open.

`WindContPType3IEC` now implements IEC 61400-27-1:2015 §5.6.5.4 Table 19 and
Figures 31/32. Conversion imports canonical CGMES properties and ordered
`omegap` samples; type-3 composition binds generator speed and air-gap power,
then feeds the controller's speed and power references into the pitch model.
Its current command connects to the Type 3B source when that model is present;
the plant reference and unavailable terminal-voltage/current-capability sources
remain external inputs.
The generated 2020 CGMES RDF names torque quantities `dthetamax`,
`dthetamaxuvrt`, `thetaemin`, and `thetauscale`; the implementation follows
their IEC descriptions rather than the misleading `theta` substring. The
IEC 61400-1/-2 design-requirements PDFs do not define these equations.

`WindContPType4aIEC` now implements IEC 61400-27-1:2015 Figure 33: terminal
voltage filtering with the 0.01 pu denominator floor, the `dpmaxp4a` symmetric
power ramp, the `tpordp4a` order lag, and `IpCmdPu = PordPu /
max(Ufiltered, 0.01)`. Conversion maps the three canonical RDF parameters. Type 4A
composition connects `IpCmdPu` to `WindGenType4IEC` and uses its bus-voltage
reference for `UwtPu`; `PwtRefPu` remains a host input. Figure 36 current
limitation supplies a separate `IpMaxPu` to the generator system; it does not
scale the P-controller's command. IEC 61400-27-1:2018 CDV Figure 33 independently
confirms the separate P-control/current-limiter module ports.
`WindContPType4bIEC` implements Figure 34's corresponding ramp/order stages,
generator-speed conversion, filtered voltage scaling, and aerodynamic-power
response lag. Its command is `PordPu /
(OmegaGenPu * max(Ufiltered, 0.01))`. Its canonical four RDF parameters are mapped,
and Type 4B composition connects current command, voltage, shaft speed, filtered
aerodynamic power, and generator air-gap power through `WindGenType4IEC` and
`WindMechIEC`. The plant reference and raw aerodynamic power remain host
inputs; the current limiter supplies a separate active-current ceiling to the
generator system. Source: IEC 61400-27-1:2015 §§5.6.5.5/.6, Figures 33/34,
indexed full text recorded in `SOURCES.md`.

`WindContCurrLimIEC` implements both IEC 61400-27-1:2015 Figure 36 current
limiting modes. It maps the canonical seven parameter values and both ordered
`ipmax`/`iqmax` voltage curves, filters terminal voltage, selects `imaxdip`
during fault ride through, applies the `Kpqu` reactive ceiling, and enables
q-priority only during FRT. With `mdfslim=false`, the active-current lookup
ceiling is multiplied by generator speed for total-current limitation; with
`mdfslim=true`, the speed multiplier is unity for stator-current limitation.
Type 3 composition connects speed, current commands, terminal voltage and the
Q controller's FUVRT flag, then routes current ceilings to the generator and
the Type 3 P controller. Type 4 composition connects its current commands,
voltage and FUVRT and routes current limits to the generator system; P/Q command
signals independently enter the limiter's priority logic. The speed scaling
relationship is corroborated by §3.3 of the archived Lorenzo-Bonache et al.
IEC/WECC comparison and by Figure 36 itself; see `SOURCES.md`.

`WindProtectionIEC` implements IEC 61400-27-1:2015 Figure 39's four
continuous-threshold relays. Each uses its `tuover`, `tuunder`, `tfover`, or
`tfunder` piecewise-linear delay curve; relay pickup clears when its condition
clears, while any completed trip sets the no-reconnection `FOCB` latch.
Conversion orders the canonical lookup records and maps all seven RDF scalars.
Type 4 composition connects `UwtPu` to the live generator bus-voltage signal and
exports `FOCB` and the four relay outputs. `FwtPu` remains a host measurement
input. The Figure 40 measurement is now included in the relay template. It
cycle-averages voltage and, for `mzc=false`, live `Va`; the wrapped derivative
is normalized by `2*pi*f_n`, passed through a symmetric `dfimax` gradient
limiter, then averaged over `tfma` and added to `fsys`. The omitted `dfimax`
defaults to IEC's 5 Hz/s recommendation converted to the `f_n/s` base. In
`mzc=true` mode, `FwtPu` remains an explicit host input because the RMS bus has
no waveform samples. Type 1/2 and Type 3/4 composition gate their electrical
boundary with `FOCB`; no physical breaker-status object is changed. Source:
IEC 61400-27-1:2015 §5.6.6, Figure 40 and Table 27; the indexed full text is
recorded in `SOURCES.md`.

The user-supplied IEC 61400-1 edition 3.1 and IEC 61400-2 edition 3.0 files
cover turbine design requirements and small turbines, respectively. They do
not supply the IEC 61400-27 dynamic-model equations. Type 1/2 drivetrain
composition now shares generator speed with the associated induction-machine
model, connects shaft torque to machine mechanical torque, and returns
electromagnetic torque times speed as drivetrain air-gap power using the
machine-to-turbine active-power base ratio. Type 2 electrical resistance control
is still only an exposed command: the shared induction equations do not consume
`RrotPu`. Machine terminal-voltage/current injection, system frequency, and
solved machine/drivetrain initialization are also still open. The user-supplied
681-page draft IEC 61970-302:2023 contains WECC REGCA/REECA/REPCA attribute
tables and several excitation/stabilizer block diagrams; its REGCA section
does not define the high-voltage network iteration needed for a faithful
PSS/E REGCA1 binding. These editions and scopes are recorded in SOURCES.md.

The archived Escuela Colombiana de Ingeniería thesis includes a secondary
IEC Type 3 active-power control diagram (Figure 4.14). It is useful to
cross-check the ports and signal flow, but does not replace the IEC
61400-27-1 normative figures and is not used as the source for equations.

The archived NEPLAN report `sources/neplan_iec_61400_27_1_wind_models.pdf`
adds IEC Type 1–4 assembly diagrams, component signal flow, and example
settings. In its Type 3 control diagram, the constant-Q limiter supplies
`QWTmax`/`QWTmin` to the Q controller; this supports retaining
`WindContQLimIEC.qmax/qmin` as parent-controller data instead of a standalone
dynamic template. The report does not specify the component equations in
sufficient detail to implement the remaining IEC blocks.

`WindRefFrameRotIEC` implements IEC 61400-27-1:2020 Figure 25. The bus voltage
magnitude selects algebraic versus first-order-filtered angle at `uPLL1`; voltage
below `uPLL2` freezes the filter state. The selected angle rotates
controller-frame `IpCtrlPu/IqCtrlPu` into grid-frame real and imaginary current.
The importer binds Vm/Va to the associated generator bus and seeds PLL/current
states from its solved phasor and P/Q. Type 3B and Type 4 compositions now
supply the generator current-order states and export the rotated current-source
signals. Type 3B current-capability inputs remain host-owned.

`WindGenType4IEC` implements IEC 61400-27-1:2020 Figure 24: active and
reactive current commands pass through current limits, first-order dynamics,
and the standard ramp limits. The builder exposes control-frame current-order
states and calculates `PagPu`/`QagPu` from its physical `IrePu/IimPu` inputs.
Type 4 composition routes those states through `WindRefFrameRotIEC`, then feeds
the resulting grid-frame current back for air-gap power and network injection.
Conversion maps the canonical `dipmax/diqmax/diqmin/tg` values and seeds the
chain from load-flow P/Q and bus phasor. The 2.4.15 and 2020 RDF roles differ,
so this builder follows the checked-in 2020 class surface only.

`WindPlantFreqPcontrolIEC` now realizes the Figure 40 plant active-power
controller: `pwp` frequency-bias interpolation, filtered plant frequency and
active power, the bounded PI correction, `tpft/tpfv` reference transfer, plant
and turbine reference limits, separate `dpwpref`/`dpref` ramp limits, and a
freeze-on-limit anti-windup condition that stops integration when the reference
is held by an absolute or ramp limit and the error drives farther into it.
Conversion reads all 15 numeric RDF values and ordered `pwp` lookup records;
the RDF graph traversal associates it with the equipment reached through
`WindPlantIEC`. Frequency, plant-power measurement, operator reference, and
delivery to the turbine controller still need runtime signal composition. The
archived full-text index for IEC 61400-27-1:2020 supplies Table 37 and Figure
40's caption but not a downloadable local figure; topology was cross-checked
against the IEC 61400-27-1:2015 Annex D.4 diagram, and the edition-specific
signal details remain a source verification item.

`WindContQIEC` implements IEC 61400-27-1:2015 Figure 35: five general modes,
the Q and voltage PI paths, Q-order lag, voltage deadband, voltage-droop
calculation, reactive-current limits, and all three UVRT stages. Conversion maps
all 21 canonical scalar parameters and both RDF enums, derives load-flow current
and power-factor seeds, and resolves constant or QP/QU limits through the
canonical turbine association. Type 4A/4B composition wires P/Q/U, dynamic Q
limits, `IqCmdPu`, and `FUVRTPu`; Type 3B composition wires P/Q/U, `IqCmdPu`,
`PagPu`, the PLL current-frame path, and the speed-scaled current limiter.
Plant `XwtRefPu` remains host-owned. Annex G.4 defines state freezing for the
positive-time filters, and Figure G.6 defines the zero-time accepted-step
sample-and-hold; both equation paths are implemented. The canonical RDF has no
association that supplies the Figure 35 `Freeze` signal, so `FreezePu` remains
an explicit host input rather than an inferred UVRT or operating-mode signal.
The checked-in CGMES schema exposes five general modes
(`voltage`, `reactivePower`, `openLoopReactivePower`, `powerFactor`,
`openLooppowerFactor`) and three UVRT modes (`mode0`–`mode2`), along with
`iqh1/iqmax/iqmin/iqpost`, Q/U PI gains, filters, droop terms, and voltage
thresholds. The local 2015 IEC sample omits Figure 35 and the 2020 sample covers
Figures 19–28 only; the indexed 2015 full text supplies Figure 35 and selector
descriptions. The inherited association spelling in this generated schema is
`WIndContQIEC`; it remains untouched to preserve the RDF surface.
`WindContQPQULimIEC` implements IEC 61400-27-1:2015 §5.6.5.10 Figure 38.
The importer sorts the canonical `qmaxp`, `qminp`, `qmaxu`, and `qminu` lookup
rows by sequence and maps both RDF filter constants. The block filters `PwtPu`
and `UwtPu`, holds both filter states while `FUVRTPu` is asserted, then takes
the minimum of the power/voltage maximum-Q curves and the maximum of the
minimum-Q curves. It attaches to the generator reached through the canonical
type-3/4 association. Type 4 and Type 3B composition connect its P/U/FUVRT
inputs and its Q-limit outputs to Figure 35. The diagram and table are
available in the [indexed IEC 61400-27-1:2015 text](https://previewnorm.com/iec/IEC%2061400-27-1-2015%20PDF.pdf).

`WindPitchContPowerIEC` implements IEC 61400-27-1:2015 Figure 28 with its
exact 2.4.15 fields: `tr` filters `uWT`; the ordered `tduwt` step lookup sets
the voltage-dip delay; `pinit < pset` and `uWT < uUVRT` enable the reduction
target `pmin`; `dpmin/dpmax` bound the power integrator; and `t1` filters
`Paero`. The importer sorts canonical lookup rows by `sequence`, maps all
seven scalar parameters, initializes power and voltage from the associated
generator/load flow, and attaches the block through the canonical
`WindGenTurbineType1bIEC` or `WindGenTurbineType2IEC` associations. Type 1B/2
composition now connects `PaeroPu` to the two-mass drivetrain and associated
induction machine. With a valid machine/system MVA boundary, `PinitPu` is fixed
to the solved initial-power seed and `UwtPu` follows bus voltage. `FwtPu`,
Type 2 `RrotPu` consumption, and solved machine-state initialization remain
open. IEC 61400-27-1:2020 §7.4.1 says the standard does
not specify an asynchronous-generator module and directs users to IEC
61970-301/-302 or a simulator machine. Source: IEC 61400-27-1:2015 Figure 28 and Table 16; indexed
standard text also confirms the `tduwt` step lookup and `tr` measurement lag.


`WindContRotorRIEC` implements IEC 61400-27-1:2015 Figure 30 / 2020 Figure 29: `kpfilt/(1+s·tpfiltrr)` and `komegafilt/(1+s·tomegafiltrr)` filter machine power and speed; `prr` maps stator-frequency minus filtered speed to expected rotor power; the error drives a bounded PI output `RrotPu`. Conversion maps the eight scalar parameters and sequence-sorted `prr` rows, associates the block through `WindGenTurbineType2IEC` and `WindTurbineType1or2Dynamics` to the asynchronous machine equipment, and seeds power/resistance from the converted generator. The Type 2 turbine composition connects machine speed and machine active power to the controller measurements. When the root also has `WindProtectionIEC`, its shared Figure 40 frequency measurement supplies `FwtPu`; when protection is absent, a matched `WindTurbineType1or2Dynamics.RemoteInputSignal` of kind `remoteBusFrequencyDeviation` on the same generator bus supplies deviation through a `1 + deviation` bridge. Type 1 has no rotor controller and does not expose this signal. Unmatched signals and `mzc=true` zero-crossing mode remain host-owned because RMS has no instantaneous samples. `RrotPu` is not consumed by the current induction-machine equations. IEC 61400-27-1:2020 §7.4.1 leaves the asynchronous-generator model to IEC 61970-301/-302 or the chosen simulator; it does not define the machine-side `RrotPu` base or transfer law. A separate PSS/E WT2G1/WT2E1 research realization has a live resistance-fraction input but is a different model and its base interpretation remains explicitly unverified; it cannot establish the CGMES mapping. Keep the output exposed until an authoritative CGMES/IEC machine equation or identified simulator convention resolves the interface. Source: IEC 61400-27-1:2015 Figure 30 / 2020 Figure 29 and their parameter tables; the archived sample/indexed standard sources are listed in `SOURCES.md`.

## WT12A1 Type 1/2 pseudo governor (2026-10-29)

The PSS/E 35.2 Model Library section 21.1 lists eight CONs and four states.
The archived PowerWorld WT12A1 diagram fixes the signal signs and stage order:
filtered generator electrical power enters `Pref - Pgen`, droop adds to
`omega_ref - Speed`, the error drives `Kp + (1/Ti)/s`, and the limited PI
command passes through `T1` and `T2` lags to mechanical power. The native
`wt12a1_pseudo_governor.py` component follows that path, with exact zero-time
reductions for the three lags. The 35.2 record has a parse-only eight-CON
schema. WT12A1 belongs to Type 1/2 induction-machine assemblies; its four
open ports and mechanical-power output remain disconnected until that host
and its operating-point checks exist. The similarly named WT12A1U_B has a
different allocation and has not been treated as an alias.

The REPCA external monitored-bus path was also probed. A generator root can
declare a connection to another bus Vm, but the vectorized RMS compiler
names variables by device-model type and raises `KeyError` for that foreign
bus variable in a generator state equation. External monitored bus and
branch paths therefore need a compiler signal-interface change before the
partial plant chain can expose them.

## WT12T1 Type 1/2 drive train (2026-10-29)

PSS/E 35.2 Model Library section 19.2 defines the same five parameter names
as WTDTA1, but the archived WT12T1 diagram connects mechanical and electrical
*torques* to a two-mass shaft and subtracts initial rotor slip in the angle
path. The separate `wt12t1_drive_train.py` template exposes torque ports,
initial speed, generator/turbine speed and rotor-angle deviation. It implements
the source's `Htfrac=0` one-mass reduction and checks the shaft resonant
frequency. The direct 35.2 five-CON record is parse-only. The native
`wt12_mechanical_chain.py` composition now connects WT12A1 blade-speed
feedback to WT12T1 and converts its mechanical power to turbine torque using
`Pmech/omega_t`. The Type 1/2 machine host must still supply consistent
electrical power and torque, including the initial slip, before source binding.
WT12T1 is registered in the RMS international-standard factory and dynamic
library catalogue as a reusable drive-train component; this catalogue entry
does not activate a PSS/E generator binding.
PSS/E 35.2 PAGV2 section 22.1 calls the controller input blade-rotor speed;
the official WT12T1 diagram routes its turbine-speed state to WT12A1. This
corrects an earlier generator-speed connection in the native composition.
The PAGV2 prose calls the controller output torque, while the official WT12A1
diagram labels it `Pmech` and the BPA/WECC assembly divides that signal by
blade speed. The native chain follows the explicit diagram and quotient.

The BPA/WECC Type 1 guide confirms the composite's two power-to-torque
divisions: `Tmech=Pmech/omega_t` and `Telec=Pgen/omega_g`. It also documents
a hidden terminal shunt sized from the mismatch between power-flow Q and the
induction machine's initialized reactive consumption. The PSS/E 35.2 WT1G1
sheet and archived PowerWorld parameter page identify four rotor-flux states
but do not establish that shunt calculation or the saturation equations.
`WT1G1` therefore has a parse-only ten-CON schema while its network-facing
machine and Type 1/2 composite remain under equation review.
The archived original induction-machine paper gives the unsaturated one- and
two-cage flux equations and an independent PSS/E comparison. Its printed
double-cage equations contain inconsistent primed/subtransient axis subscripts,
so they are not enough by themselves to justify a WT1G1 source binding. The
PSS/E PAGV2 chapter 15.5 additionally requires `ZSORCE=X'` for one cage and
`ZSORCE=X''` for two cages; saturation and the hidden shunt still need a
separate, checked network initialization.

For Type 2, the native `wt2g1_electrical_core.py` now implements the
unsaturated single-cage rotor-flux equations using `XA`, `XM`, `X1` and the
sum of machine and selected external rotor resistance. The controller output
is treated as a fraction of `R_ROT_MAX-R_ROT_MACH`: the PSS/E WT2 example has
WT2E1 stops `0.05..0.99` while the actual available rotor-resistance span is
only `0.1055 pu`. This scale interpretation remains to be checked against a
source-simulator trajectory before binding. The core has two physical flux
states, a live speed and resistance input, terminal d/q current equations,
generator P/Q and air-gap torque divided by generator speed. Its analytic
Thevenin seed balances the states and stator equations at a specified voltage,
slip and resistance. `wt2_unsaturated_chain.py` closes those P/torque/speed/
resistance-fraction signals around WT12A1, WT12T1 and WT2E1; the combined 13-state
core initializes at a generating operating point. The 35.2 WT2G1 sheet lists
three allocated states including an internal state, and its nonzero magnetic
saturation and initial hidden reactive shunt remain outside this core. A
network-facing source binding is still pending those source semantics and
power-flow P/Q matching.
The unsaturated chain now has a `CurrentBalance` phasor host. It maps live
network `Vr/Vi` to source d/q voltage (`Vd=-Vi`, `Vq=Vr`), scales machine P/Q
by generator MVA over system MVA, and holds an initialization-only reactive
shunt equal to the difference between solved power-flow Q and machine Q.
That shunt's contribution follows terminal voltage squared. A connected
two-bus RMS initialization reproduces the generator's solved P/Q. The host
also passes a two-step phasor RMS simulation after a reactive-shunt
perturbation, with a live bus-voltage and injected-Q response. The phasor
problem now uses the base accepted-step hook when no manufacturer session is
installed, allowing the standard implicit solver to finish those steps. The
host accepts speed and resistance fraction derived from solved power-flow P:
`derive_wt2g1_operating_point` inverts the five-point WT2G1 power-slip curve,
then fits the unsaturated rotor circuit within the available resistance span.
The connected test now starts from a fixed 30 MW generator dispatch. This fit
requires a strictly increasing curve from the origin and a reachable circuit
power; full source conversion, saturation, and other RMS formulations remain
pending.

The PSS/E 35.2 Model Library §17.7 page 660 names only `Eq'` and `Ed'` as
WT2G1 states and labels `K+2` as internal. The official PowerWorld WT2G1
diagram instead lists four electrical states (`Epr`, `Epi`, `Ekr`, `Eki`;
downloaded as `sources/powerworld_block_diagrams_17.pdf`). Its WT2E1 diagram
is also archived in `sources/powerworld_block_diagrams_18.pdf`. This is not
enough evidence to infer that the current two-flux-state core matches PSS/E's
internal state or that the four-state PowerWorld realization is the Siemens
implementation. Keep the PSS/E machine/control group unbound until the Siemens
state equations and hidden-shunt rule are identified or a source-simulator
trajectory comparison settles the difference. The current host's solved-Q
shunt is a voltage-squared initialization correction, but it has not been
verified against PSS/E's `L` admittance VAR.

The separate `WT12A1U_B` 35.2 user wrapper has one reserved ICON, fourteen
CONs, three states and two VARs. Its voltage-dip active-stall timer and ramp
path differ from direct WT12A1. The parser preserves its exact allocation;
it is not routed to the direct pseudo-governor template.

The native `wt12a1u_b_active_stall.py` component now implements the three
continuous states from WECC January 2014 Figure 2-1: the output-feedback
power ramp with `rmax`/`rmin`, its `T0` lag, and filtered terminal voltage.
The EPRI 2015 guide's four-step voltage lookup supplies the active-stall
duration, with zero duration at or above `VT4`. The qualification output
checks `Vtf<VT4` and `P0>=Pset`, including equality at the power threshold.
`StallSwitchFlag` now uses a procedural timed pulse that samples the
voltage-dependent duration when qualification rises and clears the mode at
the scheduled expiry even if the dip persists. A sustained dip cannot
retrigger until qualification first clears. The pulse is serialized and
copied with the template and requests an exact RMS event boundary. The new
`wt2_active_stall_chain.py` connects live terminal voltage, the fixed initial
mechanical-power reference, shaft torque and WT2E1 resistance to the
unsaturated WT2G1 core. The current-balance host selects this controller as
an alternative to direct WT12A1. Connected two-bus P/Q projection, shunt
perturbation and implicit RMS steps pass. `RmsProblemPhasor` now preserves
procedural modes during event-parameter replay and schedules the pulse expiry;
a connected two-bus reactive-load pulse drops terminal voltage by about 0.04 pu,
qualifies the active-stall timer, ramps mechanical power down, and clears the
mode after voltage recovery. The wrapper remains parse-only pending source
saturation/internal-state fidelity and a source-simulator trajectory comparison.

## WT2E1 Type 2 external rotor resistance (2026-10-29)

PSS/E 35.2 Model Library section 18.6 gives six CONs and three states for
`WT2E1`. The native stand-alone controller filters generator speed and
electrical power, maps signed slip through the five `WT2G1` power-slip pairs,
subtracts the resulting power reference, and applies a bounded non-windup PI
to an external rotor-resistance fraction. The official PowerWorld wind-modeling overview
specifies odd curve symmetry and an operating-point offset. The offset remains
an explicit host input because WT2G1 must determine its initial slip and
external resistance. The direct WT2E1 record has a parse-only 35.2 schema;
source conversion needs the WT2G1 electrical host and its curve association.
The `wt2_control_chain.py` composition shares the mechanical chain's generator
speed and electrical-power input with WT2E1, leaving electrical torque and
the controller's initial offset as explicit machine-host inputs and external
rotor resistance as its output. This controller currently accepts curves that
pass through the origin with five strictly increasing nonnegative slip points.
WT12A1's PI integrator now also stops at outward travel of the complete
proportional-plus-integral command, matching the source non-windup description.


`WindGenType3aIEC` now implements IEC 61400-27-1 Figure 24 (2015) / Figure 22 (2020), including both PI current loops and its transient-reactance current source, and Type 4A/4B composition can select it. `WindGenType3bIEC` now implements 2020 Figure 23/Table 18: washout voltage-change crowbar timing from `tcwdu`, command gating, current slew and generation lag, transient-reactance injection, and P/Q feedback. The Type 3B composite connects the PLL reference frame and P/Q command/measurement paths to the turbine and drivetrain. `IpMaxPu`, `IqMaxPu`, and `IqMinPu` remain host current-capability inputs pending the Type 3 branch of `WindContCurrLimIEC`. The 2020 sample's one-step delay around the crowbar comparator is represented by accepted-step edge/timer state; it should be checked against a complete IEC implementation before claiming bit-for-bit timing equivalence.


## CGMES Type 1A/1B/2 turbine-side composition

The importer resolves each `WindTurbineType1or2IEC` root after its components are built and the RDF class graph provides a canonical `WindTurbineType1or2Dynamics.AsynchronousMachineDynamics` association. The standalone `AsynchronousMachineTimeConstantReactance` template is eligible for conversion through its equipment link and now uses the circuit frequency. The unsaturated fifth-order Park-frame state equations and network P/Q sign convention match the archived induction-machine transient-stability paper (printed pp. 3–4); IEC 61970-302:2023-06 §5.3.5.1 specifies rotor-flux transients with stator-flux transients neglected for Type 1/2 use, and the importer connects the live bus-voltage transform and machine-MVA/system-MVA stator-current boundary. Type 1A/1B machine speed, flux, current, torque, and P/Q states now seed from the solved bus voltage and generator P/Q through this same sourced fifth-order equilibrium. Type 2 initialization remains open because its absolute `RrotPu` has no sourced machine-side consumer or resistance-base transfer. The PSS/E WT1G1 saturation curve and its initialization-only reactive shunt belong to that simulator-specific model, not the canonical CGMES `AsynchronousMachineTimeConstantReactance` class, and are not pending generic-CGMES equations. Type 1b/2 compose the canonical induction machine's rotor-speed state with `WindMechIEC`, route shaft torque into the machine mechanical-torque input, and derive drivetrain air-gap power from machine electromagnetic torque and speed. The duplicate drivetrain generator-speed state is removed per IEC 61400-27-1:2020 Figure 21 footnote 14. Machine-MVA to turbine-active-power conversion uses the associated equipment's `ratedS` and `ratedPowerFactor`. Type 1A implements IEC Figure 18 `paero = tauinit * omegaWTR`, with `tauinit` seeded from load-flow power on the rated active-power base at nominal rotor speed; `WindAeroConstIEC` remains association data and owns no standalone block. Type 1B connects `WindPitchContPowerIEC.PaeroPu` to the drivetrain. Type 2 also routes the machine's terminal active power to `WindContRotorRIEC.PwtPu`; when `WindProtectionIEC` is associated, its phase-based Figure 40 frequency measurement supplies `FwtPu`, while zero-crossing waveform mode remains a host input. The composed graph is catalogued against the associated generator and becomes its primary runtime template. IEC 61400-27-1:2020 Figure 18 establishes the Type 1A relation, Figure 21 the drivetrain equations and single-count generator-inertia note, Figures 7–11 the Type 1/2 model structure, and Figures 28–30 / §5.6.2.1 the associated component models.

## Restricted PSS/E current-source import (2026-10-29)

`dyr_to_veragrid.py` now assembles release-35.2 `REGCA1` + `REECA1`, and the
matching 33.10 `REGCAU1` + `REECAU1` user-model wrappers, as one
network-facing current source. It optionally includes local `REPCA1`/
`REPCAU1` active-power and Q-control paths. The importer validates every
source row before attaching the template and rejects duplicate roles,
synchronous-machine neighbors, unknown neighboring records, remote monitored
signals and unsupported selector combinations.

Activation is restricted to polar RMS formulations, `REGCA1 KHV=0`, local
direct-power REECA1 constant-Q, constant-PF, local-voltage or coordinated Q/V
modes, and REPCA1 local control without frequency response where selector
combinations are compatible. PF mode seeds its angle from solved P/Q and
filters active power through the source `TP` stage. Nonzero KHV requires
PSS/E's network-iteration update; remote buses/branches and other selector
combinations remain gated. The source schemas remain release-specific: 35.2 uses
direct records, while 33.10 requires the reviewed `USRMDL` allocation headers.
The connected importer checks cover 35.2 direct assembly, 33.10 converter and
electrical wrappers, optional local REPCA1, PF/Q/V selector modes, and
whole-chain rejection when KHV is nonzero. Focused native and PSSE renewable tests pass. No 34/36 layout or
binding is inferred, and no solver changes are part of this implementation.

## DERA1 implementation stages

PSS/E 35.2 Model Library §17.1 specifies DERA1's current-priority equations:
the selected P or Q command receives first use of `Imax`, and the other
sets minimum active current to zero; storage mode permits negative active
current. `dera1_current_limit.py` now implements this algebraic stage and its
focused tests cover both priorities and both active-power directions.
`dera1_reactive_current.py` implements constant-Q/PF current, voltage support,
and the Tiq lag. `dera1_active_power.py` implements the filtered asymmetric
frequency droop, bounded PI, power limits, a rate-limited power-order state,
and the `Tpord` path through `Pord`. `dera1_voltage_measurement.py` implements
the `Trv` voltage transducer. `dera1_inner_current_loop.py` implements the
trip-gated `Tg` Id/Iq states and active-current `rrpwr` derivative bounds.
`dera1_protection.py` composes the source delayed voltage/frequency latches,
timer-expiry capture of Vmin/Vmax, voltage trip curves, `Vrfrac` recovery,
`Vpr` frequency bypass, and `Tv` output lag. `dera1_controller.py` connects
these components into the ten-state Id/Iq controller and roundtrips its
procedural relay declarations.
The PSS/E manual gives the DERA1 record and diagram; the archived WECC DER_A
specification explains the `Pord` feedback choice. Focused tests cover the
frequency response directions, disabled-frequency-control path, timer events,
capture, voltage/frequency trip and recovery, and assembly. The controller is
connected to the renewable generator current-source host, and the PSS/E 35.2
direct record is bound with its exact six ICONs and 41 CONs. The restricted
binding initializes the controller from generator P/Q and bus voltage, uses
the generator MVA base, applies generation/storage current direction, and
rejects nonzero implicit machine transformer impedance as required by §17.1
Note 9. The dP ramp state uses a 1 ms tracking constant because the source
diagram provides rate bounds but no time constant. Frequency is estimated
from accepted, wrapped bus-angle samples. The binding is counted as reviewed
with restrictions; its sampled frequency path still needs comparison against a
PSS/E trajectory. See the latest DERA1 entry in `PROGRESS.md`.
