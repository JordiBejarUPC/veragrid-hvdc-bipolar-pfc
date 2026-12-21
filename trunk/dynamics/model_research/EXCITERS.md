# PID rotating and compound-source excitation families

## ST9C source-to-template boundary

PSS/E 35.2 Model Library §6.84 provides four ICONs and 18 CONs. Its ICON
notes allow OEL, UEL and SCL values 1–3 but describe only positions (a) and
(b); SW1 selects terminal-fed or independent power source. IEEE 421.5-2016
Figure 29 and the archived MathWorks ST9C reference describe the compound
potential source and limiter ports. The native builder calculates the compound
source from live real/imaginary terminal voltage and current ports and accepts
all 18 independent physical coefficients, replacing the former fixed 0.8 pu
current seed. The restricted PSS/E 35.2 binding converts THETAP from degrees,
supports both SW1 source positions, connects machine phasors and the optional
stabilizer, and seeds field voltage and loaded supply from the solved point.
The limiter ICONs are retained, but the OEL/UEL takeover gates are not in the
native graph; assignments with separate OEL or UEL models are rejected. The
direct schema remains unavailable in 33, 34 and 36. No source-trajectory
comparison is claimed. Do not map ST9C to another compound exciter as a
substitute.

## AC8BBU2 source layout and implementation gate

PSS/E 35.2 Model Library §6.12 documents AC8BBU2 as a Basler DECS-250
`USRMDL` with allocation `4,0,5,35,7,9`: five ICONs, 35 ordered CONs, seven
states and nine VARs. The reviewed 35.2 parser schema preserves that header,
the source field order, and the outer-loop bus selector. Parser tests reject
allocation changes and keep profiles 33, 34 and 36 gated. The supplied sheet
lists state/VAR labels and selector meanings but does not provide the exciter
equations or a control diagram. The model therefore remains unbound; AC8B or
another rotating exciter is not used as a substitute.

The archived Figure 29 subdiagrams make the replacement contract explicit.
For SW1=A, `VE = |KP∠THETAP · VT + j·(KI + KP∠THETAP·XL)·IT|`; for SW1=B,
the source is the independent `KP` supply. The native builder now evaluates
the SW1=A expression from the four live phasor inputs. Rectifier output is the lesser of
`VBMAX` and `VE·FEX(KC·IFD/VE)`. The control diagram has the filtered derivative
`TCD·s/(1+TBD·s)` with ±ZA deadband, summation point signals, separate HV/ LV
takeover gates, a shared UEL/AVR integrator with `1/TAUEL` or `1/TA` rate, and
the `KAS/(1+TAS·s)` converter stage. This defines why the existing graph needs
a native replacement rather than an importer-only connection patch.

Reviewed on 2026-10-21. This note covers twenty-three additional exciter bindings.
Current overall coverage is **104/445 reviewed identifiers**, with **149 native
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


## Selectable brushless winding controls: AC1C, AC2C and AC5C

The supplied 35.2 sections 6.1, 6.2 and 6.5 explicitly specify two ICONs
(OEL followed by UEL) and respectively 21, 23 and 19 constants. Profile 35 owns
these layouts; 36 is provisional. No names/layouts are inferred for 33/34.
Independent [AC1C](sources/powerworld_ac1c_exciter_reference.html),
[AC2C](sources/powerworld_ac2c_exciter_reference.html) and
[AC5C](sources/powerworld_ac5c_exciter_reference.html) reference snapshots are
archived with original bytes/hashes. Extra platform options, automatic limit
expansion and its additive-OEL sign convention are not imported.

All three reuse the existing physical winding/loaded-rectifier realization and
its operating-point inverse. Saturation, resistance and current demagnetization
form `Vfe=loss(VE)+KE*VE+KD*Ifd`. Lower field-voltage and upper Vfe stops suppress
outward derivatives without resetting continuous field memory, while allowing
inward recovery. Detecting `Vfe>=VFEMAX` avoids division by saturation/resistance
when enforcing the equivalent source voltage ceiling. The old stand-alone
internal-voltage display ceiling is removed for these circuits; physical limits
are enforced by the Vfe stop. The shared rectifier's near-zero denominator guard
is retained; source-runtime matching at that numerical guard is not established.

**AC1C** has forward phase compensation, bounded amplification and independent
forcing limits. **AC2C** additionally applies `KB*(Va-KH*Vfe)` before its limiter
gates. Each limiter selects a signed addition before phase compensation or a
takeover gate after amplification/inner feedback. The minimum high gate precedes
the maximum low gate. Absent gates connect to their exact preceding demand.

**AC5C** instead puts `(1+s*TF3)/(1+s*TF2)` after field-loss washout
`KF*s/(1+s*TF1)`. Its sensor is `loss(VE)+KE*VE`, **excluding** `KD*Ifd`.
Demagnetization still enters actual field balance and the Vfe ceiling. It has
no forward phase compensator and no extra independent downstream forcing clip.
The reused phase memory is explicitly rewired and initialized to zero in the
feedback path; its declared time constants are mapped from TF2/TF3, not guessed
from field order. Both feedback-stage outputs initialize to zero.

All three have five states and the shared six brushless ports: field current,
maximum limiter, stabilizer, sensed voltage, reference, minimum limiter. Outputs
are delivered field voltage and both pre-gate demands. AC1C replaces an existing
generated fresh builder; external wiring must use this documented port contract.
Saved declarative graphs are not rewritten. AC2C/AC5C add new catalogue entries.

Source conversion currently requires positive sensing, phase/feedback-lag,
amplifier and field times, positive KE/KC/KD, VEMIN=0 and positive VFEMAX.
AC2C also requires positive KB and nonnegative KH; AC5C TF3 is nonnegative.
These explicit restrictions exclude unreviewed zero-time source configurations;
no small artificial time constant or silent calibration substitutes for them.
OEL source-controller conversion remains pending. Unknown auxiliary models
continue to block a complete host assembly instead of being discarded.

Initial source-family checks passed 26 AC1C/AC2C checks and 13 AC5C checks;
ten native gate/field-current-stop checks passed after fixture corrections.
The focused independent transfer checks distinguish forward phase, the inner
current loop and feedback phase placement. Catalogue persistence checks passed
for all three. No broad regression or source-runtime comparison was performed.

### AC3C contract conflict remains unresolved

The supplied 35.2 section 6.3 parameter table and block diagram include **28
constants**, adding KPA/KIA/KDA/TDA and VPIDMAX/VPIDMIN after the original 22.
Its record example still ends at `J+21`, and its state table only describes five
states. The 35.2 parser now preserves both the 28-CON table layout and the
22-CON sample layout; this does not determine which PID configuration PSS/E
executes or how its states are allocated. The DYR source binding remains
pending until an independent release source resolves that discrepancy and the
PID state realization. No 33/34/36 layout is inferred, and AC3C is not treated
as an AC1C/AC2C alias. PSCAD's 2016 AC exciter
reference independently describes AC3C as AC3A with added limiter connections
and a PID controller; it does not establish PSS/E's DYR constant count.
The native AC3C catalogue graph follows the 35.2 plotted PID/lead-lag and
limiter locations while reusing ESAC3A's rotating-field equations. Its seven
memories include the five ESAC3A memories plus PID integral and filtered
derivative memories when derivative action is enabled; that state realization
is a native interpretation, not a resolution of the PSS/E state table. The
template is available for direct construction, but source records remain
rejected pending an authoritative record/state contract.

The archived official MathWorks SM AC3C reference independently confirms the
PID retrofit path, its position before the lead-lag, separate summation and
takeover limiter locations, and the shared AC rotating-exciter equations. It
supports the native graph's physical structure but does not resolve PSS/E's
`CON(J)..CON(J+21)` example against the 28-entry table, or the five-state table
against the added PID memories. Source binding remains gated on that PSS/E
contract rather than treating IEEE-level corroboration as a release correction.


## Independently selected static limiter insertion: ST1C

### ST8C source contract (PSS/E 35.2 §6.83)

The supplied Model Library gives ST8C four ICONs (OEL, UEL, SCL, SW1), 24
ordered CONs, five states, and one declared VAR, `IFDREF`. The figure contains the
terminal-voltage filter, voltage PI regulator with `VPIMAX/VPIMIN`, separate
high/low limiter gates, field-current PI regulator with `VAMAX/VAMIN`,
controlled-rectifier lag with `VRMAX/VRMIN`, filtered `KF*IFD` feedback, two
independently loaded potential-source channels, and the rotating field output.
The SW1 positions select terminal-fed source A or an independent pilot source.
The notes say limiter ICON values 1 through 3 are accepted, but define only
positions 1 and 2; position 3 therefore remains unsupported. The native model
must preserve five memories and must not be aliased to ST9C: ST8C has a
field-current PI regulator and dual rectifier channels that are absent from
the ST9C contract. Source binding also requires a sourced host mapping for the
`IFD` measurement and independent-source input.

The supplied 35.2 sections 6.75 and 6.34 establish the shared physical stages and
extra OEL selector relative to ESST1A. ST1C has eighteen constants and three
ordered ICONs: UEL, VOS, OEL. Its contract is explicit in profile 35 with
provisional 36 inheritance; 33/34 remain unsupported. Minimum and maximum
controllers independently select signed addition before error clipping, takeover
before phase compensation, or takeover after the regulator-output sum. At either
location the UEL high gate precedes the OEL low gate. The stabilizer retains its
separate input/output summation selector. Source OEL conversion remains pending;
absent input/output gates connect to their respective exact pre-gate demands.

The shared physical builder now accepts an optional maximum-insertion enum.
Existing ESST1A callers omit it and retain their four-output contract. ST1C
adds a fifth inspection output before the input low gate and a frozen additive
OEL bias. Seven inputs retain the existing static-controller contract. This
replaces the old generated ST1C fresh builder; saved declarative graphs are not
rewritten. External port-index wiring must follow the new physical docstring.

The independent [ST1C reference](sources/powerworld_st1c_exciter_reference.html)
corroborates selectors and capability. Its tabular lead/lag wording is reversed
for TC/TB and its VOS wording differs from the supplied diagram; the implemented
physical ratios and summation locations follow the rendered source diagram.
Platform automatic limit expansion is not imported. The inherited crossed-field
capability convention still applies the commutation-dependent ceiling last;
source-runtime priority at crossed bounds remains unverified.

**61 new-family checks passed in 8.69 s**, covering all eighteen insertion
combinations, stored/runtime machine initialization and independent closed-loop
transfer. **48 affected existing static-exciter checks passed in 6.74 s** after
the shared-kernel extension. No unrelated regression families were rerun.

## Output-feedback static excitation: ST7B and ST7C

The supplied 33.10 section 6.61 and 35.2 section 6.81 agree on ST7B's fourteen
constants and OEL-then-UEL ICONs. Profile 34 inherits the matching layout and 36
is provisional. ST7C adds TA in 35.2 section 6.82; its explicit fifteen-CON
profile-35 layout is not inferred for 33/34. Its additional firing-control lag
is a real fifth state, not a renaming of ST7B's algebraic bridge.

Measurement TR filtering and `(1+s*TG)/(1+s*TF)` shaping feed the proportional
error. OEL/UEL may enter as signed reference additions, reference takeover gates
or final forcing takeover. At both locations low-OEL precedes high-UEL; this is
intentionally different from ST1C's high-then-low topology. The selected reference
is bounded VMIN/VMAX before adding stabilization. Generator droop and stator-limit
signals absent from the supplied interface remain frozen reference terms,
not invented live ports.

Delivered-field feedback is `z=KIA/(1+s*TIA)*Efd`. Proportional demand is bounded
between `VT*VRMIN-KH*z` and `VT*VRMAX-KL*z`, with independent KH/KL. It then passes
through `(1+s*TC)/(1+s*TB)` and adds z before output gates and actual terminal-fed
field capability. Native crossed inner bounds apply the upper capability last;
source-runtime priority there is unverified. ST7C's bridge lag has directional
non-windup limits and a separate delivered clip for immediate moving capability.
ST7B delivers the bounded forcing algebraically. Positive feedback here is not
silently replaced by an ordinary PI controller.

Initialization freezes z0=KIA*Efd0, initializes proportional/phase demand to
Efd0-z0, and balances actual initial sensing and auxiliary biases. Four states
remain in ST7B, five in ST7C. Supported zero sensing/phase pairs remove those
memories exactly; feedback and active firing times remain positive. Six inputs
are sensed voltage, reference, stabilizer, UEL, terminal voltage and OEL. Outputs
are field and demand before each reference/output gate. These physical builders
replace generated ST7B/ST7C port contracts; saved graphs are not rewritten.

The archived [ST7C reference](sources/powerworld_st7c_exciter_reference.html)
corroborates the parameters and firing stage. Its extra zero/no-limiter option
and automatic limit expansion are not silently accepted by source selectors
which document values one through three. The ST7B web reference could not be
retrieved; no placeholder page was saved. Its diagram is already present in the
archived [independent diagram collection](sources/powerworld_dynamic_model_block_diagrams.pdf).

**64 new-family checks passed in 7.37 s**, covering both release contracts,
all nine gate selections, actual stored/runtime host equilibrium, independent
output-feedback transfer and terminal collapse. Two exact zero-stage checks
passed in 2.65 s; two nonzero steady stabilizer-bias checks passed in 2.97 s.
Three selected ST1C/ST7B/ST7C persistence checks passed in 2.70 s. There was no
full regression or source-runtime trajectory comparison.


## Compound-source cascaded PI excitation: ESST4B

The supplied 33.10 section 6.21 and 35.2 section 6.37 agree on seventeen
constants. Profile 34 inherits the matching layout; 36 is provisional. PAGV2
35.2 section 17.5.22 identifies the potential/compound controlled-rectifier
applications and limiter insertion. The source binds explicitly to the native
standard ST4B builder, now replaced by a typed physical implementation. This is
a reviewed physical binding, not a name-based alias. Existing saved graphs are
not rewritten; fresh-builder external wiring must use its ten-input contract.

The voltage PI is bounded before its optional TA output lag. It drives a second
bounded PI whose error is `VR-KG*Efd`. Each integral stops only for motion that
would drive its total PI output farther outside its bounds. The outer regulator
capability and inner bridge capability remain separate. Maximum excitation is
a low gate downstream of the field PI, while minimum excitation adds to the
voltage reference. An absent maximum gate connects to the live pre-gate demand.

The source potential is the magnitude of
`KP*exp(j*THETAP)*(V+j*XL*I)+j*KI*I`, where THETAP is in degrees and outgoing
stator-current phasors retain the reviewed host-base conversion. Field current
loads the existing piecewise rectifier characteristic; VBMAX caps the resulting
supply. With `I2` denoting inner integral memory, inner feedback is solved exactly
as `(KPM*VR+I2)/(1+KPM*KG*VB)` before bridge-demand clipping and the OEL gate.
The denominator stays positive over the reviewed nonnegative gain/supply domain.
This is algebraic rearrangement of the proportional feedback, not an iterative
feedback approximation or a new dynamic lag. Collapsed runtime supply produces
zero delivered field and finite state derivatives.

Initialization derives bridge demand from actual field voltage and loaded
initial supply. With active inner integration, VR0=KG*Efd0; proportional-only
inner regulation adds the required error bias. Proportional-only outer regulation
also requires its own reference offset. Either proportional coefficient may be
zero with positive integration; either integral may be zero with positive
proportional gain. Both coefficients cannot vanish in one loop. Positive sensing,
outer integral, output lag and inner integral give four states. Zero sensing or
output lag reduces exactly. A nonzero initial field requires positive initial
rectified supply and feasible regulator/bridge bounds.

Unlike the separately documented classical-transformer calibration selectors,
**this source's KI=0 is an explicit potential-only supply**; no automatic current
compounding rule is borrowed from another model. The independent
[ESST4B reference](sources/powerworld_esst4b_exciter_reference.html) corroborates
the PI arrangement and transformer parameters. Its extra VGMAX feedback bound
and automatic limit-expansion rules are not in the supplied seventeen-CON
contract and are not imported.

**17 focused checks passed in 4.32 s**, covering matching release layouts,
proportional-only initialization, actual loaded source and nonzero auxiliary
biases, independent closed-loop response and supply collapse. Three additional
pure-integral checks passed in 3.00 s, one potential-only source check in 2.96 s,
two phasor/integral-stop checks in 2.80 s and one selected persistence check in
2.73 s. No full regression or source-runtime trajectory comparison was run.


## Biased two-stage rotating excitation: IEET1B

The supplied 33.10 section 6.49 and 35.2 section 6.65 agree on eighteen ordered
constants, including Switch and Xe inside the CON payload. Profile 34 inherits
the matching contract; 36 remains provisional. The downloaded
[exciter guide](sources/neplan_2015_exciter_block_diagrams.pdf), pages 118–119,
explicitly defines current magnitude and feedback choices. Source-current
magnitude is `sqrt(Id²+Iq²)` converted from the native system base to machine
MBASE, and Xe times that signal adds before voltage sensing. It is not the
imaginary component of terminal current.

Reference error is clipped VSMIN/VSMAX **before** adding auxiliaries and the
frozen Bias=VR0/KA. Bias is calculated once from initial field resistance and
saturation loss; it does not follow field voltage during disturbances. Reference
initialization subtracts steady auxiliary bias before that error clip, so a
feasible operating point must admit the corresponding clipped initial error.
The first amplifier has independent non-windup VRMIN/VRMAX bounds, followed by
a separate unity-gain TA2 lag. Its output drives the rotating field with linear
resistance and quadratic saturation loss, without an invented lower field stop.

The supplied diagram and guide define **Switch=0: second-regulator VREG** and
**Switch=1: EFD**. They do not define net field forcing as the feedback sensor.
The independent [public parameter page](sources/powerworld_ieet1b_exciter_reference.html)
prints the opposite switch labels. This discrepancy is preserved in the evidence
notes; the source's diagram and explicit guide semantics determine this binding,
not that platform's table. Native code exposes a physical feedback enum and
contains no source-platform attribution.

Positive sensing/amplifier lags give five states. Supported zero sensing or
amplifier times are algebraic. Automatic source KE=0 or VRMAX=0 initialization
remains unsupported; those values are not physical-zero substitutions. Other
explicit finite resistance/capability settings use their declared values.
Six native inputs retain the common five rotating-exciter ports plus machine-base
stator-current magnitude. Outputs are delivered field and second regulator
voltage. Source OEL conversion remains pending, while reviewed additive UEL/PSS
biases are accounted for exactly once.

**18 focused checks passed in 4.42 s**, covering all matching release profiles,
both feedback sensors, enabled/disabled compensation, stored/runtime host
initialization with nonzero auxiliary bias, independent transfer, bias freezing
and clipping placement. One selected persistence check passed in 2.85 s.
One additional ST1C additive-OEL initialization check passed in 2.86 s after
making its new open-input seed follow the frozen OEL operating-point parameter.

## Externally limited bidirectional bridge: EXNI

The supplied 33/35 EXNI sheets specify the same ten constants and explicitly
state that **R=0** represents a bridge with negative-current capability. This
reviewed realization supports both terminal-fed SWITCH=0 and independent-fed
SWITCH=1. Nonzero R selects separate reverse-current logic whose exact model-
specific behavior is not established here; conversion rejects that configuration
and retains the complete source record/report. It is not silently borrowed from
SCRX, which has its own independently reviewed reverse-current behavior.

An unbounded amplifier KA/(1+sTA) feeds an **external** VRMIN/VRMAX clip.
Amplifier memory can wind up behind that clip. Feedback senses the bounded
regulator output through `KF*s/((1+sTF1)*(1+sTF2))`, before terminal-voltage
multiplication. Independent supply uses unity instead. A terminal-supply change
therefore changes delivered field immediately without falsely changing the
upstream regulator-feedback measurement.

Sensing and actual initial supply are stored separately. Initial field divided
by initial supply determines regulator forcing, both feedback memories are
balanced, and actual auxiliary bias adjusts the reference. There are four
states with positive sensing time, three when TR=0. Amplifier and feedback times
remain positive. Five inputs are sensed voltage, reference, supplementary
voltage, additive minimum limiter and terminal voltage; outputs are delivered
field, limited regulator and raw amplifier voltage. No field-current gate or
resistor stage is invented inside the bidirectional native component.

The public EXNI page could not be retrieved; the failure is recorded in
SOURCES.md without saving a placeholder. The supplied source diagram remains
the equation-level authority. Seventeen initial focused source/native checks
passed; after correcting a test to change the direct voltage reference rather
than expect an instantaneous response through a sensing state, the separate
windup/recovery check passed in 2.76 s. One selected persistence check passed
in 2.61 s. There was no full regression or source-runtime comparison.


## PI regulator with explicit compound-source field forcing: EXPIC1

The supplied 33/35 sheets agree on twenty-four constants. Profile 34 inherits
the matching layout; 36 is provisional. The independent
[public page](sources/powerworld_expic1_exciter_reference.html), the downloaded
[exciter guide](sources/neplan_2015_exciter_block_diagrams.pdf) pages 93–94 and
[diagram collection](sources/powerworld_dynamic_model_block_diagrams.pdf)
corroborate its controller/source/field structure. Platform limit expansion is
not imported, and its descriptive field-output terminology does not move the
supplied diagram's EFDMIN/EFDMAX forcing limiter to field memory.

The regulator starts with bounded PI `KA*(1+s*TA1)/s`. Its integral stops only
when total PI demand would move farther outside VR2/VR1. A following transfer
`(1+s*TA3)/((1+s*TA2)*(1+s*TA4))` has its own memories and an independent external
VRMIN/VRMAX clip. Feedback senses that bounded regulator output through
`KF*s/((1+s*TF1)*(1+s*TF2))`. Downstream clipping does not silently impose
integral tracking or freeze the regulator filters.

Supply comes from `abs(KP*V+j*KI*I)` and live-current commutation using the shared
piecewise diode characteristic. The diagram explicitly specifies **KP=KI=0:
VB=1**, supported as a structural constant-supply case. Regulated bridge voltage
is clipped EFDMIN/EFDMAX **before** rotating-field resistance and saturation.
Those bounds limit forcing rather than field memory. **TE=0: EFD=E0** is another
explicit source special case: the field state and its losses are bypassed,
without dividing by zero or preserving a fictitious small field time constant.

With all positive active times there are seven states: sensing, PI memory,
two regulator memories, two feedback memories and field voltage. A zero sensing,
second-feedback or regulator denominator time removes its corresponding memory.
The two denominator factors commute; when TA2=0 and TA4>0, the proper lead/lag
realization uses TA4 before the algebraic TA2 stage. Both denominator times zero
require TA3=0. No input differentiator is invented for an improper setting.

Nine ports retain the reviewed rectangular terminal/stator phasor and field-
current bases, with additive minimum excitation at the voltage-reference sum.
Actual loaded supply and required field forcing initialize PI/regulator memory;
nonzero PSS/UEL bias adjusts the voltage reference exactly once. A feasible point
must respect all three independent capability sets and have positive supply
for a nonzero field.

**23 focused checks passed in 4.54 s**, covering all matching release layouts,
unit/potential/compound supplies, TE=0, stored/runtime host equilibrium, nonzero
auxiliaries, independent response and proper zero-pole reductions. One separate
PI-versus-regulator limit check passed in 2.84 s, and selected persistence passed
in 2.89 s. No full regression or source-runtime trajectory comparison was run.

### EMAC1T rectifier transcription requires resolution

The supplied 35.2 section 6.24 prints a custom characteristic with transitions
0.51 and 0.715. As printed, its first and middle formulas disagree materially at
0.51; the last formula has a negative intercept and negative slope, yielding
negative rectification immediately at its transition. The archived independent
diagram names FEX but does not resolve those coefficients. EMAC1T remains
unreviewed. It is not silently substituted with the different five-region bridge
curve used by AC1C and other brushless controllers.


## Filtered cascaded PI static excitation

ST4C now has a distinct physical builder and modern 35/36 binding. Its capped
KG/(1+s*TG) feedback senses VA before supply multiplication, while a separate
bounded firing lag follows the inner PI. Independent source potential is KP.
PSS position 2 is between the input UEL/OEL gates. See
[FILTERED_COMPOUND_PI_EXCITATION.md](FILTERED_COMPOUND_PI_EXCITATION.md) for all
release contracts, source-unused SCL signals and take-over-controller restrictions.


## ST6B and ST6C review boundary

PSS/E 33.10 §6.60 and 35.2 §6.79 agree on the sixteen-CON order, four states,
and one OEL ICON. The native four-state realization includes the filtered
KDA/TDA derivative, PI regulator, KG/TG field feedback, KCI/KLR field-current
limit and the available-supply multiplier. The PSS/E sheets identify the first
state as sensed terminal voltage and provide no supply-source selector; the
restricted DYR assembly therefore uses terminal voltage for both sensing and
VB. This is an explicit PSS/E import restriction: an independent excitation
supply cannot be selected from these records. PSS/E OEL injection is not yet
connected, so records accompanied by OEL2C remain unsupported on ST6B. The
33.10 diagram (section 6.60, page 6-137) places alternate OEL inputs before and
after an HV gate, then includes a separate LV gate in the field path. The
current native block does not reproduce those gate selections: its OEL and UEL
ports enter the summed regulator error, and its PI/output clips are not
equivalent evidence for the source gates. Import rejects external OEL2C and
MNLEX1 controllers for ST6B until those gates are implemented. The STABNI
connected check proves only the solved operating-point residual; UEL/OEL
disturbance behavior remains unreviewed and should not be counted as a completed
limiter path. Zero KIA,
zero TR/TDA/TG, nonpositive KM or negative KFF/KDA remain rejected. The
archived NEPLAN diagram is a modified CIM/CGMES variant and is not used to add
parameters to the PSS/E record.

ST6C is now reviewed using independent primary diagrams restoring KG, the
pre-supply feedback position, current-dependent outer capability and four-way
limiter routing. J+17 is explicitly treated as VMMIN based on the physical diagram.
The supplied derivative extension is retained. See
[CURRENT_LIMITED_FIELD_EXCITATION.md](CURRENT_LIMITED_FIELD_EXCITATION.md).


## Bounded PID brushless excitation

AC8B now has a physical five-memory builder and reviewed matching 33/35 direct
layouts (34 inherited, 36 provisional). The winding is distinct from delivered
field, including all three conducting commutation initialization branches,
magnetic loss and demagnetization. PID and amplifier stops are independent. See
[PID_BRUSHLESS_EXCITATION.md](PID_BRUSHLESS_EXCITATION.md) for full equations,
positive-resistance requirements and unverified rounded commutation boundaries.


## Three continuously evolving compensation channels

ST5B now has a reviewed eight-state physical realization and matching supplied
33/35 record contracts. The bounded lead-lag ambiguity is resolved by PAGV2
35.2 section 24.8's mathematical diagram: memory tracks clipped output through
numerator time. The shared native stage and three-channel selector are tested
independently. See [PARALLEL_CHANNEL_EXCITATION.md](PARALLEL_CHANNEL_EXCITATION.md).
AC6A/ESAC6A's distinct state conventions
remain separate questions; they are not promoted by this elementary-block result.
The 35.2 schemas preserve both source records using their explicitly listed
23-CON tables. AC6A's example record ending at J+20 conflicts with its table
through J+22. Native five-state AC6A and ESAC6A builders now share the brushless
field, current-feedback and rectifier equations, while retaining separate
second-stage memories: AC6A tracks its bounded output and ESAC6A keeps an
unrestricted lead-lag state before the output clip. The 33.10 ESAC6A/USAC6AU
diagram and the 35.2 model notes establish the shared chain and this revision
distinction. Initial DAE residuals and the structural distinction are covered
by focused tests. AC6A now has a restricted direct 35.2 binding: its 23 CONs
parameterize the revised realization, and the importer connects terminal
voltage, actual field current, stabilizer output and the separate additive UEL
signal. ESAC6A now binds its original downstream output clip through its own
native builder, with the same reviewed field/PSS/UEL connections. A GENROU
power-flow equilibrium regression covers ESAC6A; AC6A also passes without
auxiliary controls and with PSS3B/MNLEX1. External OEL composition remains
unreviewed. Profiles 33/34 remain unreviewed, and profile 36 remains
provisional.

The 33.10 USAC6AU diagram also fixes signal placement: UEL adds at the reference
summer, while the field-current feedback lead-lag subtracts after the bounded
regulator stage. PAGV2 35.2 Figure 24.38 gives the 2005 bounded lead-lag memory
equations used by AC6A. Native signal routing follows these placements, while
the PSS/E 35.2 ESAC6A source diagram supplies its legacy downstream-clip
realization.

ST5C now has an explicit modern two-ICON binding and shares the reviewed ST5B
physical kernel. Signed sums do not activate dedicated limiter channels;
strict takeover does. See PARALLEL_CHANNEL_EXCITATION.md for release evidence.

AC8C now has a reviewed supplied-35 binding (36 provisional), selectable input/
post-PID limiter gates and compound supply loaded by the exciter winding current
equivalent. It shares AC8B's reviewed bounded PID and rotating-field equations.
See COMPOUND_PID_EXCITATION.md for exact references and remaining restrictions.

DC4C now has a reviewed supplied-35 binding and a shared native rotating-PID
kernel with a separately loaded compound supply. Automatic KE calibration remains
unreviewed. See COMPOUND_COMMUTATOR_EXCITATION.md for equations and restrictions.

AC7B now has a physical cascaded PID/PI realization and matching supplied 33/35
27-CON binding (34 inherited, 36 provisional). Mixed feedback, VFE rate feedback,
KP=0 unity-supply bypass and the separate -KL*VFE forcing floor are explicit.
See CASCADED_BRUSHLESS_EXCITATION.md. AC7C now adds explicitly selected
compound/self-excited power and five takeover points; its ambiguous source KP=0
rectified-potential case remains declined.

AC9C now has a seven-state native composition and public catalogue entry for
the terminal-voltage transducer, PID, field-current PI, dual rectifier sources,
controlled bridge, freewheel path, chopper/thyristor stage and rotating field.
The two terminal-fed potential-source magnitudes follow PSS/E 35.2 Model
Library §6.14: phase-shifted `KP*Vt + j*(KI1 + KP*XL)*It` and `KI2*It`; focused
phasor tests include the documented 0.001 pu floor on the second channel. The
documented OEL/UEL positions 1 and 2 route to the summation point or downstream
high/low gates. PSS/E lists selector values 1 through 3 but does not define
position 3 in its notes; PowerWorld's independent 2016 reference calls it a
second gate, which is insufficient to assign that meaning to PSS/E. The source
table describes J+19 as minimum freewheel feedback despite printing the symbol
`KE`, while J+23 is exciter `KE`; the importer maps those positions directly.
The restricted 35.2 DYR binding covers both documented power stages, OEL/UEL
selector positions 1/2, both SW1 sources, and initialization from the solved
machine field operating point. Chopper initialization evaluates its three
threshold regions against the implied PI output and seeds the consistent
branch. Selector position 3, separate external OEL/UEL records, and profiles
33/34/36 remain unsupported.

ST8C now has a five-state native template and a restricted PSS/E 35.2 direct
binding. The model uses separate source magnitudes and channel ceilings, with
each rectifier channel loaded by `KC*IFD/source`; its field voltage is
`EFD=VA*VB1+VB2`. SW1 positions 1/2 select terminal-derived `y` or `KP`, and
the current source retains its 0.001 pu floor. Documented OEL/UEL positions
1/2 are implemented; SCL is accepted as unused for positions 1–3. The source
manual does not define limiter position 3, so it is rejected. The importer
connects machine field current and terminal phasors. Focused tests verify the
native nominal residuals, both SW1 attachments, and the exact 35.2 schema.
The generic host-equilibrium residual helper does not resolve the machine's
state-dependent stator phasors, so it is not evidence of a solved imported
ST8C operating point. Profiles 33/34/36 and source-simulator trajectory
equivalence remain unverified.
