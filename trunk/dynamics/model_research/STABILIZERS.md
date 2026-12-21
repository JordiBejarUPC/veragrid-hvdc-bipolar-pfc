# Dual-input ramp-tracking stabilizers

## PSS7C 35.2 restricted realization

PSS/E 35.2 Model Library §3.14 provides the `USRMDL` allocation
`3,0,6,32,19,5`, both clipped measurement paths, the M/N ramp filter, four
canonical integrator states, machine-power PSSON/PSSOFF hysteresis and a
compensated-frequency washout. IEEE 421.5-2016 §9.12 identifies the dual-input
path as PSS2C through KS1 and the phase stage as the PSS6C canonical state
form. The implementation binds all 32 CONs and preserves all 19 states.

The 35.2 import supports selectors 1, 3 and 5: local/remote rotor speed,
machine-base electrical power and local/remote AC-bus voltage. Frequency,
accelerating-power, voltage-derivative and selector 7 are rejected. The
compensated-frequency state remains dormant for this restricted selector set;
the compensated-frequency measurement itself is not represented. PSSON < 0
disables output gating; PSSON > PSSOFF enables the documented machine-power
hysteresis. Profiles 33/34/36 remain gated. Connected initialization and
parameter mapping are tested, but no PSS/E trajectory comparison is claimed.

## BEPSST restricted PSS path

PSS/E Model Library 33.10 section 3.1 (pp. 3-2–3-4) and 35.2 section 3.1
(pp. 50–52) provide matching five-ICON, 21-CON records and the same PSS
diagram. The native six-state path filters and weights both selected inputs,
applies the T3 washout (or the documented lag reduction when T3=0), three
lead-lag stages, LSMAX/LSMIN clipping and the VCU/VCL terminal-voltage gate
relative to frozen initial voltage. The 33.10/35.2 import accepts local or
remote bus voltage, rotor-speed deviation and generator electrical power.
Frequency, accelerating-power and voltage-derivative selectors remain
unsupported. ITS must be zero because the transient excitation-boost path and
its retreat limiter are not represented. Profiles 34/36 remain gated.
Connected GENROU/SEXS initialization passes in stored and runtime forms; no
PSS/E trajectory comparison is claimed.

## Ontario Hydro OSTB2T

PSS/E Model Library 33.10 pp. 3-11–3-12 and 35.2 §§3.5, pp. 57–59 give the
same four-state structure and 20-CON direct record. The native template uses
the documented washout `K*TS*s/(1+s*TS)`, two lead-lag blocks whose source
ratios are `T1/T3` and `T2/T4`, and the terminal-voltage path
`KANG/(1+s*TANG)`. It clips the switched speed path at LLIM/HLIM, then applies
the voltage-path bounds and VSMN/VSMX output limits from the diagram. S1
requires speed above DWTHR during low terminal voltage, or within TSEAL after
the last low-voltage event. The latch enforces T-ON minimum and T-OFF maximum
closed times and releases on low speed or low field voltage.

The direct `OSTB2T` binding is reviewed for 33.10 and 35.2 only. It uses local
machine speed deviation, terminal voltage and field-voltage input. TANG=0 is
an exact algebraic reduction. Negative filter times, invalid limiter ordering,
negative voltage maxima, T-OFF<T-ON and unreviewed release layouts are
rejected. Tests cover all 20 source constants, connected GENROU/SEXS operating
point initialization, template persistence, voltage sealing and S1 timer
transitions. No PSS/E runtime trajectory comparison is claimed.

## Ontario Hydro OSTB5T

PSS/E Model Library 33.10 section 3.6 and 35.2 section 3.6 give the same
20-CON layout and switching logic as OSTB2T. The OSTB5T diagram draws both
lead-lag sections, while its state table calls their combined realization
quadratic. Its source times are T1, T2, T3/T4 and T4; import converts these to
the shared kernel's T1/T3, T3, T2/T4 and T4, where T3=(T3/T4)*T4. Negative
numerator times, nonpositive T3/T4 or T4, invalid switching times and limiter
ordering are rejected. The 33.10/35.2 bindings connect speed deviation,
terminal voltage and field voltage to the local generator. Profiles 34/36
remain gated. Connected initialization and translated parameters are tested;
no PSS/E runtime trajectory comparison is claimed.

## PSS2A and PSS2B reviewed equations

Source record authority: supplied ModelLibrary 35.2 sections 3.8/3.9 and MODELS
33.10 sections 3.8/3.9. Independent check: downloaded simulator block diagrams;
application context: downloaded WECC tuning guidelines.

Each input passes through its washouts and optional transducer. Let their
outputs be A and B, with KS2 included in B. Ramp tracking acts on A + KS3*B.
The supplementary signal before gain/phase compensation is

`R(s)*(A + KS3*B) - B`, where
`R(s) = [(1+s*T8)/(1+s*T9)^M]^N`.

The M*N denominator memories must be constructed from the requested orders,
not left at a catalogue default. Source constraints are nonnegative M/N and
M*N <= 8. M=0 forces N=0; N=0 bypasses ramp tracking exactly. For positive
M/N, each repeated stage has one lead numerator and M denominator lags.

PSS2A has two output lead-lags and output clipping. PSS2B additionally clips
both raw inputs and has a third output lead-lag. Both initialize washout
memories from the selected steady measurements, so nonzero power/voltage
inputs produce zero initial stabilizer output.

## Structural branches and measurement scope

- First washout times are reviewed as positive. A zero second washout time
  bypasses that washout, rather than zeroing its signal.
- Zero transducer times are exact algebraic identities.
- Zero lead/lag pairs bypass the associated phase stage.
- Both models have six ICONs: two selector/remote-bus pairs, then M and N.
  M/N must not be misread as a third measured signal.
- Initial measurement support reuses rotor-speed deviation, machine-base
  electrical power, local voltage and remote AC-bus voltage. Frequency,
  accelerating power and voltage differentiation stay explicitly unsupported
  until their measurements have a reviewed native realization.
- These diagrams do not have the voltage-supervision port used by IEEEST/
  IEE2ST. Do not accidentally overwrite the second input with supervision.

## Implemented validation

Independent two-input frequency responses, order-dependent state counts,
nonzero-measurement initialization, exact bypasses, independent input/output
clipping, JSON persistence and coupled machine/exciter template/runtime
initialization. Versioned parsing checks all six ICONs and exact CON counts.

The native kernel and both import bindings are implemented. Independent tests
cover the checks above, including all admissible M/N order products and separate
input transfer functions. The catalogue builders retain their original three-port
speed/reference/power interface; import explicitly selects two measured ports.
Previously serialized declarative graphs are not rewritten by this change.


## Four-phase and quadratic dual-input additions

PSS2C follows ModelLibrary 35.2 section 3.10: six measurement/ramp ICONs and
29 CONs. The schema is explicit in profile 35, provisionally inherited by 36;
33/34 remain unsupported for that source identifier. Native construction reuses
ramp tracking with an explicit fourth phase pair T12/T13 and identical raw-input
limits. Model Library 35.2 §3.10 defines negative PSSON as disabling output
logic and positive PSSON as enabling machine-base power hysteresis. PSSON is
the rising activation threshold; PSSOFF is the falling deactivation threshold.
The native procedural latch initializes from whether machine-base electrical
power meets PSSON. PSSON=PSSOFF=0 bypasses the logic, as documented for IEEE
PSS2C; other nonpositive PSSON combinations are rejected. Compensated-frequency selector 7 and the earlier
unreviewed frequency/accelerating-power/voltage-derivative selectors remain
unsupported. PSS2C first washouts, optional second washouts, transducers and
proper phase pairs support exact zero-time bypasses; PSS2A/B retain positive
first washout requirements. The printed CON description says Kw2 at J+1, while its diagram and
model parameter are TW2; the named schema uses TW2.

PSS3B follows 33.10 section 3.10 and 35.2 section 3.11, with four measurement
ICONs and seventeen CONs. Each input passes through its signed gain and optional
transducer/washout. After summation and optional common washout, the two phase
ratios are `(1+A1*s+A2*s²)/(1+A3*s+A4*s²)` and
`(1+A5*s+A6*s²)/(1+A7*s+A8*s²)`. The existing polynomial realization is reused
with explicit stage namespaces, avoiding duplicate symbol names and supporting
complex/repeated poles without factoring. Zero coefficients reduce order
exactly; improper numerical differentiators are not substituted. Full channel
bypasses preserve real steady bias, which the connected exciter initializes at
its own reference. Nine states exist with all lags/washouts active; no common
washout gives eight, and all measurement/washout bypasses leave four quadratic
memories with their actual constant operating point.

Both earlier generated native builders were replaced by these explicit physical
realizations, deleting about 1,400 generated lines. Fresh PSS2C construction now
uses the documented shaft/reference/power or selected-measurement interface;
fresh PSS3B uses two selected measurements. Existing saved declarative graphs
retain their original equations/ports. External code wiring freshly constructed
older port indices must adopt the documented current interfaces.

Independent references are the downloaded
[NEPLAN stabilizer guide](sources/neplan_2015_stabilizer_models.pdf), printed page
24 for the quadratic topology, and public
[PSS2C](sources/powerworld_four_phase_stabilizer_reference.html) /
[PSS3B](sources/powerworld_quadratic_dual_stabilizer_reference.html) pages. The
PSS2C page's platform-specific Tpgfilt/activation settings are not invented as
additional source CONs. Only the supplied 29-field source layout is parsed.

Focused new/affected-family checks passed **204 tests in 5.33 s**. They cover
separate input transfers, four-phase ramp order, quadratic complex/repeated
poles, zero-time/DC-bias initialization, exact profile layouts, power-logic
rejection and actual stored/runtime machine/exciter assembly. No full regression
was rerun, following the user's throughput instruction.


## Three-stage rational power damping

IVOST now has a physical native builder and matching supplied 33/35 twenty-one-CON
bindings, with inherited 34 and provisional 36. Electrical power feeds distinct
tracked first/second stages and an externally clipped final stage. Washout,
nonzero steady auxiliary bias and balanced integrators retain their own initial
conditions. Source-specific ambiguous degenerations are explicitly declined.
See [RATIONAL_FILTER_CONTROLS.md](RATIONAL_FILTER_CONTROLS.md).

The PSS2C output-logic figure in the archived PSCAD V5 reference confirms the
state transitions: enable when generator electrical power rises through
`PSSON`, retain the enabled state between `PSSOFF` and `PSSON`, and disable
when power falls through `PSSOFF`. The downloaded image is independent
IEEE 421.5 implementation evidence, not PSS/E release authority. The PSS/E
35.2 sheet confirms machine-base threshold units and enable sign. Exact source
runtime comparison remains unperformed.
