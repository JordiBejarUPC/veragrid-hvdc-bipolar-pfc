# PID rotating and compound-source excitation families

Reviewed on 2026-10-21. This note covers thirteen additional exciter bindings.
Current overall coverage is **94/445 reviewed identifiers**, with **144 native
catalogue entries**. These counts include restricted bindings, not every
parameter configuration. Sources remain in the [download manifest](SOURCES.md);
implementations derive from published equations, not another simulator's code.

## PID-controlled rotating excitation: ESAC8B

The supplied 33.10 Model Library section 6.15 and 35.2 section 6.31 give the same
fifteen CONs: TR, KP, KI, KD, TD, KA, TA, VRMAX, VRMIN, TE, KE, E1, SE1, E2, SE2.
The common layout is inherited by profile 34; profile 36 remains provisional.
The 33.10 diagram and PAGV2 35.2 section 17.5.20 establish continuous parallel PID
regulation of a rotating exciter. The public
[model page](sources/powerworld_pid_rotating_exciter_reference.html) and archived
[diagram collection](sources/powerworld_dynamic_model_block_diagrams.pdf)
independently corroborate the stages. Platform autocorrections are not applied.
This is **not** an alias for the existing AC8B catalogue model.

For voltage error `e = Vref + Vs + Vuel - Vmeasured`, regulator demand is
`KP*e + integral(KI*e) + KD*s/(1+TD*s)*e`. The amplifier has gain KA, lag TA and
non-windup VRMIN/VRMAX stops. There is no PID-integral tracking or antiwindup
path in the supplied diagram: the integral must keep accumulating while the
amplifier is stopped. The field equation is
`TE*dEfd/dt = VR - KE*Efd - B*max(Efd-A,0)^2`, with a zero lower stop.
Saturation samples fit `Ei*SE(Ei)` using the existing physical saturation helper.

At equilibrium, field loss fixes required regulator forcing. Positive KI stores
that demand with zero error. Zero KI uses a proportional reference offset;
KP must then be positive. Zero KD removes derivative memory, while positive KD
requires positive TD. TR=0/TA=0 remove those states exactly. Shared physical field
parameters are reused; phase-compensation/rate-feedback fields are not consumed.
Five assembly ports match the rotating-exciter contract, including a retained
terminal-voltage port that does not scale the independent supply.

Source KE=0 or VRMAX=0 request calibration, not physical zeros. Their exact
model-specific initialization rules are not established here, so these source
configurations raise an explicit unsupported conversion outcome. Native physical
construction requires explicit resistance/capability. No silent default is used.

## Compound-source static excitation: EXST2, EXST2A and ESST2A

The 33.10 sheets sections 6.36/6.37/6.19 and 35.2 sections 6.52/6.53/6.35 each
have thirteen constants: TR, KA, TA, VRMAX, VRMIN, KE, TE, KF, TF, KP, KI, KC,
EFDMAX. PAGV2 35.2 **section 17.5.13 explicitly distinguishes the three models**.
Common layouts are inherited by profile 34; profile 36 is provisional. Public
[EXST2](sources/powerworld_exst2_reference.html),
[EXST2A](sources/powerworld_exst2a_reference.html) and
[ESST2A](sources/powerworld_esst2a_reference.html) pages provide independent
parameter/diagram references. Their optional TB/TC or UEL platform extensions
are not invented as source CONs or ICONs.

All three calculate `VE = abs(KP*Vt + j*KI*It)` and `VB = VE*FEX(KC*Ifd/VE)`
with the documented five-region commutation characteristic. Zero VE produces
zero supply without singular loading arithmetic. KP=KI=0 explicitly selects
unit independent supply. The physical couplings are:

- **EXST2:** `TE*dEfd/dt = VR + VB - KE*Efd`.
- **EXST2A:** `TE*dEfd/dt = VR*VB - KE*Efd`.
- **ESST2A:** the same multiplication, with a high-value minimum-excitation gate
  after voltage-error, supplementary and field-rate-feedback summation, before
  the voltage regulator.

The former EXST2 implementation incorrectly multiplied forcing. It now uses
addition; initialization is correspondingly `VR0=KE*Efd0-VB0`. Multiplicative
structures use `VR0=KE*Efd0/VB0`. Both maintain exact zero-time sensing/amplifier
stages, non-windup regulator and field stops, and field-voltage rate feedback.
The gated structure bypasses an absent limiter by connecting its pre-gate error
to its gate input, without an arbitrary bound. Actual terminal phasors and
machine field current determine bridge voltage and host initialization.

PAGV2 also specifies that KI=0 requests automatic current-source calibration.
With nonzero KP, these records are now rejected rather than interpreting the
selector as physical zero KI. The explicitly documented KP=KI=0 unit-supply case
remains supported. Automatic calibration is still pending, including the related
IEEET3/IEEEX3 assumptions. Existing saved declarative graphs retain their original
equations; rebuilding EXST2 now uses the corrected additive equations.

## Verification

Independent frequency-response tests check the PID/field transfer at four
frequencies with all combinations of disabled integral/derivative action and
zero sensing/amplifier times. Separate tests cover quadratic field balance,
nonnegative field stops and amplifier-stop recovery while PID memory winds up.
Compound-source tests distinguish additive/multiplicative forward gain inside
the field-rate-feedback loop and check the minimum-excitation gate location.
All source profiles exercise actual power-flow equilibrium, stored/runtime
assembly, explicit layouts, independent/compound supply and native persistence.
No comparison against the source simulator's runtime has been performed.


## Static bounded-feedback excitation: BBSEX1

33.10 section 6.3 and 35.2 section 6.16 have eleven identical constants:
TF, K, T1, T2, T3, T4, VRMAX, VRMIN, EFDMAX, EFDMIN, Switch. Both supplied diagrams
show **Switch=0** adds VS directly to field output, while **any nonzero Switch**
adds VS to the voltage-error sum **before** input phase compensation. VS combines
stabilizer, additive underexcitation and overexcitation signals. A distinct native
physical enum selects the insertion point; source numeric selectors stay in IO.
The source assembly currently supports the existing stabilizer/additive UEL roles;
maximum-excitation controller conversion remains outside reviewed coverage.

The internal amplifier is bounded `y=clip(K*T2/T1*(lead + feedback),VRMIN,VRMAX)`.
Feedback senses that bounded y through `(T1/T2-1)/(K*(1+s*T2))`. Its unsaturated
transfer is `K*(1+s*T2)/(1+s*T1)`. Feedback **must not** sense final field voltage,
which has separate terminal-voltage-scaled EFDMIN/EFDMAX stops. A fault can move
those final limits immediately without resetting internal regulator memory.
There is no final output filter in either supplied model. Three native states
represent sensing, input phase compensation and regulator feedback.

The public [PowerWorld page](sources/powerworld_bbsex1_reference.html) and archived
PowerWorld diagram collection are cross-references, **not identical equation
authorities** here: that diagram reverses supplementary switch labels, shows a
negative output summation and an additional TE output filter absent from the
supplied eleven-CON layouts. Those platform differences are not imported.
The independently downloaded [NEPLAN guide](sources/neplan_2015_exciter_block_diagrams.pdf),
printed page 41, confirms zero=output / one=error routing and the feedback topology.

Replaced the earlier generated BBSEX1 native builder with the explicit physical
realization. Fresh construction now has five inputs ordered sensed voltage,
reference, supplementary signal, additive UEL and **actual terminal voltage**;
its outputs are field voltage and internal regulator voltage. This changes the
old positional port contract (OEL, stabilizer, UEL, sensed voltage, reference;
field output only). Repository caller search found catalogue dispatch/re-export
and the new adapter/tests; existing saved declarative graphs retain their ports
and equations. External code constructing and wiring fresh templates by index
must adopt the documented new physical port order.

An initialization-only auxiliary bias parameter balances the actual insertion
point: output injection requires `y0=Efd0-Vs0`, whereas error injection requires
`Vref0=Vmeasured0+Efd0/K-Vs0`. This parameter is frozen, never continuously tied
to live auxiliary output. Tests cover both routes, nonzero initial auxiliary
signals, all supported zero-time stages, exact frequency response, clipped
feedback recovery and terminal-voltage collapse.

## Bounded parallel PI excitation: BUDCZT

The supplied 33.10 section 6.4 and 35.2 section 6.17 agree on physical equations
but **reverse TA and TE in their eleven-CON tables**. The explicit 33 schema is
KP, KA, KE, TR, TI, **TA, TE**, URMAX, URMIN, EFDMAX, EFDMIN. The explicit 35 schema
places **TE, TA** instead. Profile 34 is deliberately unsupported until its own
order is established; profile 36 provisionally inherits 35. These are documentary
schema decisions, not a claim of source-runtime/export confirmation. A native
export remains needed to rule out a documentation-table error.

The integral channel is `dx/dt=error/TI`, with independent non-windup UR limits.
Total PI demand `clip(KP*error+x,URMIN,URMAX)` then drives `KA/(1+s*TA)`, followed
by `KE/(1+s*TE)` with field-output limits. Integral memory can continue moving
while proportional action saturates total demand. Actuator memory is not field
clipped. Equilibrium has zero error, integral `Efd0/(KA*KE)` and actuator `Efd0/KE`.
Permitted zero TR/TA/TE remove their states exactly; TI stays strictly positive.

The independently downloaded [NEPLAN exciter guide](sources/neplan_2015_exciter_block_diagrams.pdf),
printed page 42, corroborates this topology and physical parameter identities.
The source diagrams label the integral time T1 while CON tables use TI; the
native physical integral-time coefficient is explicit rather than inferred from
an unrelated regulator time. Independent transfer and stop-recovery tests plus
per-release source ordering assertions catch a TA/TE swap that steady-state
initialization alone could not detect.

The complete CSV ledger now includes ordered ICON/CON field names as well as
counts, so these equal-sized release layouts remain directly auditable.


## Terminal-fed static excitation: ESST1A

The supplied 33.10 section 6.18 and 35.2 section 6.34 use two topology ICONs
(UEL and VOS) and eighteen constants. Their matching layout is inherited by 34;
36 remains provisional. The native physical builder preserves all three UEL
locations (additive error, pre-compensation high-value gate, post-regulator
high-value gate) and both stabilizer locations (error and regulator-output sum).
The actual delivered field voltage drives its rate feedback. Two phase stages,
non-windup amplifier limits, proportional excess-field-current limiting and
terminal/current-dependent field capabilities remain distinct.

Initialization uses actual field voltage and current plus separately frozen
stabilizer/UEL operating biases. An absent gated limiter is bypassed by its
own pre-gate signal, not an arbitrary capability constant. The native OEL
low-value port is available, but source maximum-excitation controller conversion
remains pending; absent OEL uses the same exact gate-bypass mechanism. There are
five dynamic memories with positive lags; supported zero-time stages are exact
algebraic equations, including TA=0 when the resulting native algebraic loop is
solved by the DAE host.

The final capability is bounded by `VT*VRMIN` and `VT*VRMAX-KC*Ifd`. At extreme
voltage/current conditions these can cross. The native mathematical convention
applies the commutation-dependent ceiling last (upper priority), keeping finite
forcing at zero voltage without inverted-bound arithmetic. **This crossing
priority has not been compared against the source runtime**; ordinary ordered
bounds follow the supplied diagram. No source parameter is silently expanded.

The independent [model page](sources/powerworld_terminal_fed_exciter_reference.html)
and [NEPLAN guide](sources/neplan_2015_exciter_block_diagrams.pdf), printed pages
129–130, corroborate the signal topology. Alternate simulator input selectors,
parameter order and automatic limiter expansion are not imported. The old guessed
single-model public URL returned 404; the archived combined ESST1A/ESST1A_GE page
is the successful reference. Neither identifier is silently treated as the other.

Focused native/source checks passed **48 tests in 6.59 s**. They independently
check the closed transfer, all six auxiliary locations, active current-limiter
initialization, explicit crossed-capability arithmetic, both supplied releases,
stored/runtime assembly and nonzero steady stabilizer bias with UEL connected.
No full regression was rerun after this addition.


## Classical compound-transformer excitation: IEEET3 and IEEEX3

The supplied 33.10 sections 6.41/6.46 and 35.2 sections 6.57/6.62 give the same
twelve constants: TR, KA, TA, VRMAX, VRMIN, TE, KF, TF, KP, KI, VBMAX, KE.
Matching layouts are inherited by profile 34; 36 remains provisional. PAGV2
35.2 section 17.5.3 explicitly distinguishes the capability locations.

With `VTH=abs(KP*Vt+j*KI*It)`, the rectified transformer source is
`sqrt(max(VTH²-(0.78*LadIfd)²,0))`. This is algebraically equivalent to the
supplied normalized loading law, but avoids division by a vanishing transformer
potential. Complete source collapse produces zero transformer supply and finite
symbolic Jacobians. It does not substitute the later five-region rectifier law
used by the EXST2 family.

**IEEET3** sums regulator and transformer forcing, then clips the sum between
zero and VBMAX before the field circuit. **IEEEX3** instead clips transformer
supply alone before adding regulator voltage. Both use
`TE*dEfd/dt=forcing-KE*Efd`, field-voltage rate feedback and a nonnegative field
output. The VBMAX setting is not silently interpreted as a common Efd upper
limit. Initialization sets regulator output from required field losses minus
actual limited/unlimited transformer supply and derives its voltage reference.
Actual terminal phasors, outgoing stator currents and normalized field current
come from the host using the already reviewed stator-current base conversion.

Native construction allows an explicit physical zero current-compounding gain.
The **source KI=0**, however, selects the automatic transformer-design rule
explained in PAGV2 section 17.5.3. That calibration remains unreviewed; the
source adapter rejects it rather than substituting zero KI. Positive supplied
KI is mapped directly. The independent
[total-forcing reference](sources/powerworld_total_forcing_exciter_reference.html)
and [supply-limited reference](sources/powerworld_supply_limited_exciter_reference.html)
corroborate model identities/parameters/diagrams; their automatic parameter
correction and bound-expansion policies are not imported.

Focused new-family checks passed **30 tests in 4.96 s**, including independent
closed-loop transfer, distinct cap placement, exact zero-time stages, collapsed
supply/Jacobian behavior, actual stored/runtime machine initialization across
profiles, auxiliary connections and source automatic-calibration rejection.
No full regression was rerun and no source-runtime comparison is claimed.


## Bounded rotating excitation: DC1C and DC2C

The supplied 35.2 sections 6.19/6.20 specify seventeen constants and OEL-then-UEL
ICONs. These layouts are owned by profile 35, with provisional 36 inheritance;
profiles 33/34 do not infer them. Each limiter can add to the voltage-error sum
or select its takeover gate after phase compensation. The UEL high gate precedes
the OEL low gate. Delivered field voltage supplies the washout feedback.
DC1C has fixed regulator capability; DC2C multiplies those amplifier bounds by
actual terminal voltage. Both impose independent VEMIN/VEMAX directional stops
on field memory, allowing immediate inward recovery without freezing upstream
regulation.

For explicitly supplied positive capability, the saturation fit accepts either
sample order, preserving the source parameter names. Automatic KE=0 and
VRMAX<=0 source initialization remain unsupported. Zero sensing/amplifier times
are algebraic; field and active feedback time constants remain physical.
Both native builders have six inputs (sensed voltage, reference, stabilizer,
UEL, terminal voltage, OEL) and three outputs (field, pre-UEL demand, pre-OEL
demand). This replaces the old generated DC1C fresh-builder port contract;
saved declarative graphs are not rewritten. External index-based wiring must
use the new documented ports.

The archived independent [DC1C](sources/powerworld_fixed_bounded_exciter_reference.html)
and [DC2C](sources/powerworld_terminal_bounded_exciter_reference.html) pages
include extra SCL/speed options and a different additive OEL sign convention.
They are corroborating references, not interchangeable source contracts. The
supplied source diagrams use additive signed OEL, as implemented here. Those
extra options and platform automatic limit expansion are not imported. No OEL
source controller is claimed reviewed; an absent maximum gate connects to its
own pre-gate output exactly.

The new-family checks passed **43 tests in 4.70 s**. Another **16 shared-kernel
checks passed in 2.66 s**; only the affected new kinds were selected.

## Selectable controlled bridge: AC4C

The supplied 35.2 section 6.4 gives ten constants and two OEL/UEL ICONs. It shares
physical bridge stages with the earlier controlled-bridge family but retains
its own selectable limiter topology. Profile 35 owns the explicit layout;
36 is provisional, 33/34 remain unsupported. Summed inputs precede error clipping
and phase compensation. UEL takeover is a high gate followed by OEL low-gate
priority. The amplifier has directional non-windup limits VRMIN and
VRMAX-KC*Ifd; its separate output clip enforces changes in current-dependent
capability immediately. It does not use terminal-voltage supply scaling.

Six inputs match the earlier five bridge ports followed by OEL; three outputs
provide field voltage and both pre-gate demands for exact absent-limiter bypass.
The independent [bridge reference](sources/powerworld_selectable_bridge_reference.html)
has the same extra-option/additive-OEL caveat as the rotating references above.
**43 focused checks passed in 3.79 s**, including all selectors, independent
transfer, gate priority, affected shared bridge behavior and stored/runtime
machine initialization with stabilizer and minimum-excitation controller.

## Motor-operated rheostat excitation: DC3A

The supplied 33.10 section 6.6 and 35.2 section 6.21 agree on twelve constants:
TR, KV, VRMAX, VRMIN, TRH, TE, KE, VEMIN, E1, SE1, E2, SE2. Profile 34 inherits
the matching layout; 36 remains provisional. The rendered 33.10 block diagram
establishes the physical distinction from IEEEX4: at exactly either fast-contact
threshold, the rheostat remains selected. Rapid forcing requires strictly
larger magnitude error. The motor integrates
`(VRMAX-VRMIN)*clip(error,-KV,KV)/(KV*TRH)` with travel stops; the selected
forcing then drives rotating-field resistance and quadratic saturation losses.
VEMIN is a directional lower stop on field memory. It is not an external output
clip and it does not freeze separate rheostat motion.

Positive TR gives three states; TR=0 removes sensing memory. Actual host field
losses initialize rheostat memory, and additive auxiliary biases adjust the
voltage reference. Source KE and capability values are explicit physical
settings: the adapter does not reinterpret a numerical zero as an automatic
calibration selector for this model. Independent equations are also available
in the archived [diagram collection](sources/powerworld_dynamic_model_block_diagrams.pdf)
and [exciter guide](sources/neplan_2015_exciter_block_diagrams.pdf), page 54.
Their optional zero/no-limit conventions do not replace the source's VEMIN.

All additions reuse existing physical stage realizations. Full regression and
source-runtime trajectory comparisons were not rerun for this batch.


## Bounded terminal-powered PID excitation: DC4B

The supplied 33.10 section 6.7 and 35.2 section 6.22 match eighteen constants
and OEL-then-UEL ICONs. Profile 34 inherits the matching contract; 36 remains
provisional. The independent [combined reference](sources/powerworld_terminal_pid_exciter_reference.html)
corroborates the stages, with a distinct alternative-model parameter order that
is not silently treated as an alias. The supplied source diagram uses signed
additive OEL; the public page describes subtraction. The source's signed
summation is retained, without importing that platform's limit expansion.

Parallel PID demand `KP*e+I+KD*s/(1+TD*s)*e` is clipped to VRMIN/KA through
VRMAX/KA. Its integral obeys `dI=KI*e`, except that outward motion stops when the
**total** PID demand reaches either bound. Proportional/derivative responses
remain active. This is separate from ESAC8B's unlimited PID memory behind a
limited amplifier. Shared physical PID/field stages now live in one native
kernel; the existing ESAC8B public builder and physical behavior are retained.

Selected UEL high and OEL low gates follow bounded PID demand. Actual terminal
voltage multiplies the selected demand before the KA/(1+sTA) amplifier. The
amplifier has independent terminal-scaled non-windup bounds and an output clip
that immediately enforces moving capability. A saturated rotating field with
VEMIN directional stop supplies KF*s/(1+sTF) feedback to the error summation.
Absent takeover gates use exact pre-gate demand; source OEL-controller conversion
remains pending. No extra arbitrary large-value bypass is introduced.

Frozen actual terminal voltage and compensated sensing are separate parameters.
At equilibrium, field losses determine amplifier forcing and terminal supply
normalizes the PID memory. Zero KI uses a proportional reference offset. Zero
KD/KF remove their memories; zero sensing/amplifier times are exact algebraic
reductions. Zero initial terminal supply cannot sustain nonzero field forcing.
All-positive active stages produce six states.

**46 focused checks passed in 4.81 s**, covering the new family, affected native
ESAC8B behavior, all gate selections, zero-integral host initialization, independent
closed-loop transfer, integral-stop recovery and terminal-supply collapse. Six
catalogue persistence checks for this batch passed in 2.63 s. DC3A additionally
passed 13 affected shared-kernel checks and nine new source/field-stop checks.
No broad regression or source-runtime trajectory comparison was run.

The affected existing ESAC8B source adapter also passed 18 checks in 4.66 s after
the shared-kernel extraction. These checks were run once for that refactor.

One additional DC4B zero-time reduction and field-stop recovery check passed
in 2.71 s. The ledger and all 46 archived-source hashes were verified; new
model, source, documentation and focused-check files are staged without a commit.
