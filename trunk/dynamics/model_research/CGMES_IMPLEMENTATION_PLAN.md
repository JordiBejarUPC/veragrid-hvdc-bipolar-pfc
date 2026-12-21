# CGMES generic Dynamics implementation plan

## Goal and invariants

Implement each generic CGMES Dynamics class that has a defined sourced
realization, including its RDF parameter conversion and association to the
physical device or parent signal graph. Keep the generated CGMES RDF schema
canonical. Do not edit or replace any file under
`src/VeraGridEngine/Templates/Rms` for CGMES work. A catalogue shell does not
count as an implementation, and a shared class or data holder must not receive
an invented standalone equation template.

For each class, record one of these outcomes:

- **Equation-backed:** sourced equations, canonical fields, lookup data,
  initialization, physical association and signal wiring are implemented.
- **Partially wired:** sourced equations and conversion exist, with explicit
  named host ports and a concrete remaining connection.
- **Data-only:** the RDF class stores configuration or association data and has
  no standalone dynamic realization in the cited source.
- **Proprietary/unsourced:** retain and parse the canonical RDF object, but do
  not invent equations.
- **Blocked by engine capability:** cite the sourced behavior and identify the
  precise missing runtime capability; continue other attainable models.

## Active wind-device sequence

| Order | Work | Current status and next action |
|---|---|---|
| 1 | Wind turbine electrical injection and reference-frame rotation | Type 3B/Type 4 current states, PLL rotation, physical current source and P/Q feedback are composed and load-flow-seeded. Type 3B Figure 23 `xeqv` affects the current-command calculation; its filtered current-source output injects the frame-rotated current directly. The previous template applied an additional `V/xeqv` drop at the source output and seeded commands with that drop, conflicting with the solved current source. This was removed; a Type 3B import now passes an initialized DAE residual check. Verify the crowbar timer against the complete IEC edition. |
| 2 | Type 4A/4B active-power control and current ceilings | Equations, RDF conversion, reference-frame wiring and current-limiter wiring exist. Figure 35 Q control supplies generator Q-current and FUVRT signals; a valid Type 4A/Type 3A chain with Figure 36 and Figure 35 limit associations now has a focused wiring check. Frequency deviation and operator plant reference remain host signals. |
| 3 | Wind protection | Figure 39 threshold timers, lookup delays and no-reconnection trip latch are associated with the turbine. Figure 40 now cycle-averages voltage and, for `mzc=false`, live `Va`, estimates wrapped phase rate, applies `dfimax`, averages over `tfma`, and supplies `FwtPu`. The `mzc=true` waveform estimator remains a host input because RMS has no instantaneous waveform. Type 3/4 current injection and Type 1/2 stator boundary are gated by `FOCB`; no physical breaker status object is changed. |
| 4 | Type 3 generator and control chain | Type 3B Figure 23 current/crowbar equations compose through the PLL frame with P/Q controllers, `PagPu`, and the drivetrain. Figure 38 QP/QU limits are wired into `WindContQIEC`; Figure 36 current limits use the `mdfslim=false` `ipmax(uWT) * ωgen` path and connect P/Q/U/FUVRT/speed signals to the Type 3 graph. Single-turbine Figure 40 plant control supplies `PwtRefPu` to both the Type 3 P controller and pitch controller; frequency deviation and operator reference remain host inputs. The canonical 2.4.15 Type 3A graph also composes linear aero, drivetrain, and generator equations through `PowerElectronicsConnection`; terminal-voltage angle supplies the current-controller frame because that RDF edition has no rotation block. Focused Type 4A/Type 3A composition checks now cover Figure 36 plus Figure 35 Q-current wiring; remaining host signals and initialized controller-rich residuals remain open. |
| 5 | Remaining wind controls and lookups | `WindPitchContPowerIEC`, `WindContRotorRIEC`, Type 1/2 induction-machine network injection, and Type 1/2 drivetrain composition are implemented and associated. Type 1A/1B now seed their unsaturated induction-machine speed, fluxes, currents, torque, and P/Q from the solved terminal voltage and generator P/Q using the shared fifth-order equilibrium solver; Type 2 remains unseeded because its absolute `RrotPu` has no sourced machine-side consumer or resistance-base transfer. The Type 2 `FwtPu` port follows the associated `WindProtectionIEC` Figure 40 phase estimator when `mzc=false`, or a matched same-bus `RemoteInputSignal` frequency deviation when no protection estimator is available; `mzc=true` waveform input and unmatched/missing signals remain host-owned. The induction boundary rotates live bus voltage/current between the network and machine frames, scales current by machine/system MVA, and applies associated protection `FOCB`; motor `MechLoad1` torque is composed. The unsaturated fifth-order induction equations and voltage/current frame boundary are source-checked against IEC 61970-302 and the archived induction-machine paper. PSS/E WT1G1's saturation curve and initialization shunt are simulator-specific, not missing generic CGMES equations. IEC 61400-27-1 leaves the electrical machine external and does not define the Type 2 resistance-base transfer, so do not substitute WT2G1's normalized resistance fraction. Type 3A current-source equations are enabled in Type 4A/4B composition; Q-current command remains host-owned when no Q controller is associated. `WindContQPQULimIEC` and `WindContQIEC` are wired into available Type 3/4 graphs; `FreezePu` remains host-owned because RDF has no association. Single-turbine Figure 40 active-power composition is implemented; operator reference and multi-turbine aggregation remain open. `mzc=true` frequency estimation remains host-owned because RMS has no waveform samples. IEC 61400-27-1:2015 Figure 40 and Table 27 define the phase estimator and `dfimax` unit as `f_n/s`; the implementation normalizes phase rate by `2πf_n` and converts the absent-parameter 5 Hz/s recommendation onto that base. |
| 6 | Whole CGMES model audit | Audit the canonical Dynamics RDF classes against standalone equation builders and composite/import dispatch. Current model directory scan finds no `equations pending` builder or concrete equation-owner shell TODO; its only model TODOs are the IEEE UEL2 external `Vf`/`Vfb` signal sources and undefined zero-voltage singular boundary. Abstract, data-only, equipment, composite and proprietary classes are classified without empty templates. Continue closing source-resolved parser, association, host-signal and initialization gates per the detailed inventory. `PssPTIST1`/`PssPTIST3` continuous filters, exact sample clocks, and IEC 61970-302 tap tables are implemented; `PssPTIST3` also has NAV averaging, ATHRES bypass/reset, NCL click detection, NCR return-to-neutral and analog/digital limits from PSS/E 35.2 PAGV2. |

### Governor speed-deadband boundary evidence

The shared intentional speed-deadband mode conditions now use strict
zero-tolerance heaviside expressions for pickup and inclusive reset at the
documented `db1` thresholds. This avoids the symbolic comparison layer's
generic `1e-6` tolerance shifting the IEC/CGMES pickup and dropout boundaries.
This helper is used by GovHydro2, GovHydro3, GovHydroPID, GovHydroDD,
GovHydroR, and GovGAST1. Focused GovHydro2 checks cover both signs, exact
pickup/dropout, and values just outside each boundary. Retained-mode runtime
trajectories across all six governors remain open.

### GovGAST3 sourced realization and initialization

IEC 61970-302:2023-06 Figures 52 and 53 confirm the `Tfe3 - 1` temperature
error and the exhaust factor `F1=(1-Kt)Kt`, where `Kt=DTC(1-KA)/TFEN`. Both the
acceleration-reduction and temperature-controller integrators have zero lower
stops. Their symbolic anti-windup now clamps negative drive at the exact stop,
where the engine's Heaviside evaluates to zero, and allows positive recovery.
Conversion associates GovGAST3 through `SynchronousMachineDynamics` to the
generator, obtains MWBASE from the associated machine nameplate when GovGAST3
has no `mwbase` RDF property, and seeds governor, valve, fuel, exhaust-memory,
and turbine states from generator MW. It includes the `kac` feedback gain in
the governor reference required to balance the valve positioner. It checks the
fuel-flow limits and lower-stop thermal operating region before applying that
equilibrium seed.
Focused transient checks confirm the limited droop integrator response and the
compressor-discharge fuel-flow lag, in addition to lower-stop recovery. Three
composed nonzero-power residual cases cover 50, 70, and 60 MW, nonzero `kac`,
and five positive/zero-time lag reductions. Runtime source trajectories,
nonzero thermal-controller equilibria, and active limiter transitions remain
open. The five zero-time lag reductions
(`ty`, `tac`, `tc`, `tsi`, `ttc`) also pass a composed initial residual check at
nonzero `kac`. A parameterized lag initial value was incorrectly built as
`Const(exhaust_gain)`, nesting an expression inside a constant and preventing
initial-state evaluation. The builder now keeps the exhaust factor symbolic;
full composed initial DAE residual validation passes. Composition also
substitutes both governor speed and speed-derivative inputs with the simplified
machine outputs; the derivative path drives the acceleration controller.
Remaining GAST3 work is sourced trajectory and thermal/acceleration limit
coverage outside the tested feasible operating region.

### LoadGenericNonLinear required-input correction

The 2016 CGMES 2.4.15 Dynamics RDF declares `pt`/`qt` as well as the GNLD
model-kind enum and `tp`, `tq`, `ls`, `lt`, and `bt`. The released 2020
61970-600-2 Dynamics RDF and the 2023-06 standard omit `pt`/`qt`; conversion
retains the canonical 2.4.15 RDF object and reports
missing/nonfinite fields instead of substituting zero recovery times or
building a data-only runtime shell. The direct builder also rejects an
absent/unsupported model kind. IEC 61970-302:2023-06 Figure 177 defines `P_T`
and `Q_T` as internal states of the exponential-recovery/load-adaptive
equations; its Table 616 has no `pt` or `qt` attributes. The older 2.4.15 RDF
does declare `pt`/`qt` as “dynamic portion” scalars, but mapping them to
`P_T`/`Q_T` would violate Figure 177's solved-point initialization (`P0` and
`Q0` are the solved powers and the recovery states must be zero there). Preserve
those old RDF values in the canonical parsed object and leave them unused by
the sourced realization; do not reinterpret them as component shares or move
them to `LoadStatic`. The equation template represents the whole associated
EnergyConsumer, as specified by the source. This resolves the earlier pt/qt
ambiguity against the selected equation source.

### Canonical class registry reconciliation (2026-10-29)

The generated `DY_CLASS_DICT` contains 224 canonical RDF classes. The
individual CGMES template builder registry has 157 keys: 155 canonical class
keys and two implementation aliases (`WindAeroLinearIEC` and
`WindGenTurbineType3aIEC`). There are 69 canonical classes with no individual
builder, but they are not all missing standalone equations. In particular, do
not make templates for abstract association
bases (`DynamicsFunctionBlock`, `LoadDynamics`, `RotatingMachineDynamics`,
`WindPlantDynamics`, and the generic controller dynamics bases), equipment
classes (`EnergyConsumer`, `PowerElectronicsConnection`), user-defined or
proprietary containers, table rows (`WindDynamicsLookupTable`), or parent
groups whose child equation blocks are composed by the importer.

The shared `WindGenType3IEC` RDF parameters (`dipmax`, `diqmax`, `xs`) are
implemented in the Type 3A and Type 3B electrical generator realizations; it
is a parameter base for those equations, not another equation template. The
same distinction applies to the Type 4 generator family parameters used by
the Type 4 realizations. Keep a per-class audit that distinguishes
`standalone_equation`, `composite_or_parameter_base`, `abstract_or_data_only`,
and `sourced_equation_missing`; only the final category is a request to add a
new equation block. The registry comparison is structural evidence only; it
does not establish equation completeness or successful physical wiring.

The live no-builder set is reconciled below. `WindGenType3bIEC` is equation-backed and registered; its Figure 23 current source now injects the filtered reference-frame current directly, with current commands seeded from the solved generator point. Crowbar logic remains to be checked against the complete IEC edition. Type 3 composition connects frame rotation, current/active/reactive controls, capability/current limits, and plant control when those associations exist. Remaining host signals and scope limits are recorded in the wind sequence above. Both equivalent-circuit classes
have source-backed parameter conversions into existing machine equations;
`SynchronousMachineEquivalentCircuit` currently supports complete round-rotor,
zero-Canay inputs, while other parameter sets remain retained with a warning.
The other 67 classes have a non-standalone role in the canonical hierarchy or
the current importer. Of the 69 no-builder classes, two equivalent-circuit
classes have parameter-form adapters into existing machine equations; the
remaining 67 are classified in the table below.

| Outcome | Canonical classes | Basis / follow-up |
|---|---|---|
| Abstract/base | `AsynchronousMachineDynamics`, `CrossCompoundTurbineGovernorDynamics`, `DiscontinuousExcitationControlDynamics`, `DynamicsFunctionBlock`, `ExcitationSystemDynamics`, `HVDCDynamics`, `LoadDynamics`, `MechanicalLoadDynamics`, `OverexcitationLimiterDynamics`, `PFVArControllerType1Dynamics`, `PFVArControllerType2Dynamics`, `PowerSystemStabilizerDynamics`, `RotatingMachineDynamics`, `StaticVarCompensatorDynamics`, `SynchronousMachineDetailed`, `SynchronousMachineDynamics`, `TurbineGovernorDynamics`, `TurbineLoadControllerDynamics`, `UnderexcitationLimiterDynamics`, `VoltageAdjusterDynamics`, `VoltageCompensatorDynamics`, `WindPlantDynamics`, `WindTurbineType1or2Dynamics`, `WindTurbineType3or4Dynamics`, `CSCDynamics`, `VSCDynamics`, `WindTurbineType3or4IEC` | Shared associations or parameter inheritance; concrete descendants own equations. |
| Data / lookup / parameter | `GenICompensationForGenJ`, `RemoteInputSignal`, `WindAeroConstIEC`, `WindContQLimIEC`, `WindDynamicsLookupTable`, `WindGenType3IEC` | Configuration, limits, references or lookup rows consumed by equation-owning models; `GenICompensationForGenJ` supplies one VCompIEEEType2 pair impedance and GenJ machine-current association; `WindAeroConstIEC` is consumed by the Type 1A drivetrain realization. |
| Composite/association root | `LoadAggregate`, `WindPlantIEC`, `WindTurbineType1or2IEC`, `WindTurbineType3IEC`, `WindTurbineType4IEC`, `WindGenTurbineType1aIEC`, `WindGenTurbineType1bIEC`, `WindGenTurbineType2IEC`, `WindTurbineType4aIEC`, `WindTurbineType4bIEC` | Parent records connect child models; supported wind families are composed by the importer. `LoadAggregate` now defers its `LoadStatic` attachment until it resolves the canonical `EnergyConsumer`, optional `LoadStatic`, and optional `LoadMotor` associations, then attaches one aggregate P/Q template to the physical load. The motor operating point solves the shared one-/two-cage induction equations at solved bus Vm/Va and `lfac`; P is converted from motor MVA base, `pfrac` removes the constant-P share before the static model, and Q is split at the solved point with voltage-squared capacitor compensation when motor Q exceeds the load's constant-Q demand. A motor-only aggregate requires `pfrac=1`; its constant-Q remainder is explicit. `BreakerOpen` gates motor P/Q. Invalid/missing motor parameters or no high-speed operating point retain parsed RDF and leave the physical load unmodified with a diagnostic. The static frequency-deviation input remains open because the phasor bus API has no solved frequency signal. The load-flow injection is an initialization seed, not a parallel runtime injection. |
| Equipment | `EnergyConsumer`, `PowerElectronicsConnection` | Equipment identities referenced by Dynamics associations, not dynamic model definitions. |
| Proprietary / unsourced | `ProprietaryParameterDynamics`, `LoadUserDefined`, `DiscontinuousExcitationControlUserDefined`, `ExcitationSystemUserDefined`, `MechanicalLoadUserDefined`, `OverexcitationLimiterUserDefined`, `PFVArControllerType1UserDefined`, `PFVArControllerType2UserDefined`, `PowerSystemStabilizerUserDefined`, `SVCUserDefined`, `TurbineGovernorUserDefined`, `TurbineLoadControllerUserDefined`, `UnderexcitationLimiterUserDefined`, `VoltageAdjusterUserDefined`, `VoltageCompensatorUserDefined`, `WindPlantUserDefined`, `WindType1or2UserDefined`, `WindType3or4UserDefined`, `AsynchronousMachineUserDefined`, `SynchronousMachineUserDefined`, `VSCUserDefined`, `CSCUserDefined` | Preserve canonical RDF data and parameter slots; no generic standard equation realization is defined by these user-defined records. |
| Parameter-form conversion | `AsynchronousMachineEquivalentCircuit`, `SynchronousMachineEquivalentCircuit` | EA912 maps the asynchronous form to the existing induction-machine time-constant realization. EA880 maps complete synchronous round-rotor data with zero Canay reactance to the existing subtransient equation realization; q-axis saturation inherits the d-axis pair only when omitted, as specified by EA848. The importer associates the converted template through the canonical synchronous-machine dynamics path and includes it in machine/mechanical composition. A focused importer regression verifies EA880's converted reactance/time constants, generator attachment, and registered RMS model. Incomplete inputs, missing saturation on both axes, nonzero Canay, and unsupported synchronous circuit forms remain RDF-only with a diagnostic. |

### Pss5 frequency input association

When `Pss5.isfreq=false`, the PSS equations consume absolute per-unit
frequency. A unique associated `RemoteInputSignal` of kind
`remoteBusFrequency` is exposed as the root absolute-frequency input; a
`remoteBusFrequencyDeviation` signal is exposed as a deviation input and
bridged by `FrequencyPu = 1 + FrequencyDeviationPu`. Missing, ambiguous, or
unsupported signal associations retain a host-supplied absolute-frequency
input and emit a diagnostic. This closes the signal-kind conversion while
leaving the physical remote frequency source host-owned because RMS has no
solved bus-frequency state.

The DEC1A parser now requires the canonical `vanmax` value before building its
runtime block. IEC 61970-600-2 RDF marks this scalar mandatory and describes
it only as the `Van` upper limit; it supplies no default. A missing or
nonnumeric value therefore retains the parsed RDF object, reports a warning,
and does not create an equation template. Do not replace this with an assumed
1 pu fallback.

`ExcAVR4` and `ExcAVR5` include the machine field-current signal in their
equations. Their CGMES composite now connects exciter `IfdPu` to the associated
detailed synchronous machine's `IfdPu`, alongside terminal voltage and the
field-voltage feedback. Composition is only available for machine realizations
that expose that canonical runtime signal; unsupported machine variants retain
their standalone exciter and receive the existing composition warning.

`GovCT1`/`GovCT2` implement the IEC Figures 47/48 acceleration limiter: a
lagged `OmegaDerivativePu` measurement feeds the `aset` comparison, and a
bounded integral fuel offset joins the normal/load request in the low-value
selector. `GovCT2` retains its independent frequency-dependent fuel ceiling in
that selector. Synchronous-machine composition supplies physical acceleration;
the offset tracks selected fuel while inactive. Focused composed residual and
input-consumption checks pass for both governors.

## Required completion evidence

For each equation owner, verify the standard edition/figure or a primary
implementation source; each canonical scalar, enum, and lookup mapping; the
real RDF association path to the converted device; initial values from the
solved case where defined; and all open signal ports. Add a focused graph or
runtime assertion for nontrivial equations and wiring, update the relevant
model note and `PROGRESS.md`, and update this table. A class is complete only
when its row's remaining action is empty. Run the focused checks for each
batch; defer broad suites unless shared runtime or solver behavior changes.

## Current checkpoint — 2026-10-29

The user-supplied IEC 61400-1:2005+AMD1:2010 and IEC 61400-2:2013 PDFs are
catalogued in `SOURCES.md`. They cover turbine design requirements and small-
turbine design-load cases, respectively. They are not equation sources for
CGMES `WindMechIEC` or the other IEC 61400-27 dynamic models. Keep them as
design context only; use IEC 61400-27-1 or a documented implementation source
for dynamic equations. Type 1/2 network and drivetrain equations are now
connected; operating-point initialization, host frequency, and Type 2
resistance consumption remain open as listed in row 5.

`WindProtectionIEC` implements IEC 61400-27-1:2015 Figures 39/40 and is attached
through its CGMES turbine association to the converted device. Four trip-time
curve families and seven canonical scalar properties are mapped. Figure 40's
phase-angle mode uses live bus `Va`; its `mzc=true` zero-crossing frequency
estimate remains an explicit host input because the RMS model has no waveform
samples. Type 1/2 composition gates the induction-machine terminal boundary;
Type 3/4 current-source composition gates network injection. `FOCB` does not
change a physical breaker-status object. Figure 40's phase-angle path now
normalizes the wrapped derivative by `2*pi*f_n`, applies the `dfimax` gradient
limit in pu/s, averages over `tfma`, and adds `fsys`. The missing-value default
converts IEC's 5 Hz/s recommendation to its `f_n/s` base. `mzc=true` still
requires host waveform samples. See `RENEWABLES.md` and `PROGRESS.md`.
