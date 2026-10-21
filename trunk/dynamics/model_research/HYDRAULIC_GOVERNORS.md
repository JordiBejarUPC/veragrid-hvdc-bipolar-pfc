# Cascaded and PID hydraulic governor families

Reviewed on 2026-10-21. Six new source identifiers raise reviewed coverage from
78 to **84/445**, with **137 native catalogue entries**. Each direct or legacy
identifier has an explicit binding; generic USRMDL headers never acquire an alias
from a similar subroutine name. Native model docstrings contain physical
explanations without simulator/vendor attribution.

## Cascaded PI: HYGOV2, HYGOV2D and HYGOV2DU

The supplied 33.10 sections 7.16/7.17 and 35.2 sections 7.16/7.17 establish
sixteen parent CONs: KP, KI, KA, T1, T2, T3, T4, T5, T6, TR, r, R, VGMAX, GMAX,
GMIN, PMAX. Direct 35 HYGOV2D adds DBH, DBL, TRATE. Parent layouts match the two
supplied releases and are inherited by 34; direct HYGOV2D is unsupported in 33/34.
Profile 36 inherits 35 provisionally. The distinct profile-33 wrapper is
`USRMDL 'HYGOV2DU' 5 0 0 19 6 2`; later wrapper profiles remain unreviewed.

For controlled speed deviation d, gate g and reference ref:

- Speed channel: `(KP+KI/s)*d`.
- Gate feedback: `[R + r*TR*s/(1+TR*s)]*g`.
- Summed error: reference minus speed channel minus both gate-feedback paths.
- Governor: `KA*(1+T1*s)/(T3*s)`.
- Gate-velocity shaping: `(1+T2*s)/(1+T4*s)`.
- Actual gate integrates velocity clipped to `[-VGMAX,VGMAX]`, with separate
  directional GMIN/GMAX travel stops.
- Mechanical power: `PMAX*(1-T5*s)/(1+T6*s)*g`.

Only specified gate motion receives limits; upstream PI memories can wind up.
The water model is linear and preserves its inverse-response zero. PMAX is a
gate-to-power gain, not another output clipping operation. No nonlinear head/flow
law, extra damping or load-dependent parameter recalculation is invented.
PAGV2 35.2 section 18.7 explicitly limits this penstock approximation to small
changes near its selected loading point; supplied T5/T6 must be recalculated
for a different operating point by the case author. The native importer preserves
the supplied constants rather than silently altering them.

Initialization freezes actual mechanical power on the selected turbine base,
sets `gate0=Pm0/PMAX`, reference `R*gate0`, zero PI memories and consistent gate/
water memories. This avoids division by permanent droop and supports R=0.
Positive TRATE selects turbine MW base; zero selects machine MVA. Input/output
scaling is applied once. The shared physical speed-deadband stage removes only
excess-speed control inside its thresholds. Zero KI removes its memory exactly.

The public [family page](sources/powerworld_cascaded_hydro_reference.html) provides
independent parameter/diagram context. Some text labels on that page are
inconsistent with the supplied hydraulic block diagram (for example gas-like
T3 descriptions and GMAX described as a velocity). The supplied equations and
explicit gate/velocity limits control this implementation. Simulator numerical
autocorrections and relaxed limits are not imported.

## Hydraulic PID: PIDGOV, PIDGOVD and PIDGOVDU

The supplied 33.10 sections 7.29/7.30 and 35.2 sections 7.32/7.33 use a feedback
ICON followed by twenty parent constants: RPERM, TREG, KP, KI, KD, TA, TB, DTURB,
G0, G1, P1, G2, P2, P3, GMAX, GMIN, ATW, TW, VELMAX, VELMIN. Direct 35 PIDGOVD
adds DBH, DBL, TRATE **without dropping the feedback ICON**. Its 33 legacy header
is `USRMDL 'PIDGOVDU' 5 0 1 23 7 2`, with one actual feedback ICON in the payload.
Parent profiles match 33/35 and are inherited by 34; direct deadband assignments
are reviewed only in 35, with provisional 36 inheritance. Later wrapper profiles
remain unreviewed. Changed user allocations do not inherit a binding implicitly.

The filtered signal is **droop error**, `RPERM*(Pref-selected)/(1+s*TREG)`;
it is not a filter applied directly to shaft speed. Selected feedback is gate
position for flag one or turbine-base electrical power for flag zero. Controlled
speed deviation opposes this droop error. PI passes through a first TA filter;
a separately filtered derivative is added before a second TA filter. The total
controller transfer is `(KP+KI/s+KD*s)/(1+s*TA)^2`. Gate motion follows the
position servo `(demand-gate)/TB`, with independent signed velocity capabilities
and travel stops. PI memory is not given an undocumented tracking path.

The static turbine curve uses `(G0,0)`, `(G1,P1)`, `(G2,P2)`, `(1,P3)`. Both axes
must increase strictly, so its monotone inverse is well-defined. Native curve
construction uses piecewise-linear segments and extends the first/last segment
outside the endpoints; this convention is explicit, including negative power
below no-load gate. Supplied diagrams specify the four points but do not spell
out endpoint extrapolation. **Source-runtime endpoint behavior remains unverified**;
this implementation must not be presented as a demonstrated equivalent in that
region. Interior segments and joins have independent numerical checks.

Mechanical power is the curve output through `(1-TZ*s)/(1+TZ*s/2)`, where
`TZ=ATW*TW`, minus `DTURB*(absolute_speed-1)`. Both numerator and denominator
use the scaled water time. Raw-speed damping remains active inside a control
deadband. This fixed penstock model does not adjust inertia with gate opening.

Mechanical and electrical initial powers are frozen independently. Mechanical
power determines initial gate through curve inversion; selected gate or actual
electrical power determines reference. Initial actuator/filter memories match
gate; droop error is zero. This preserves stator losses and turbine ratings
instead of treating electrical power as mechanical power. Zero TREG becomes
algebraic; other mandated positive controller/servo/water times are not replaced
by arbitrary small constants.

Independent sources are the newly downloaded
[NEPLAN turbine-governor guide](sources/neplan_2015_turbine_governor_models.pdf),
printed page 60, and the public
[PID family page](sources/powerworld_pid_hydro_reference.html). The latter lists
platform-only TRATE on its non-deadband model; no such extra CON is invented in
the supplied twenty-CON parent layout. The source model remains machine-base
unless its actual deadband layout supplies a rating selector.

## Focused verification

HYGOV2 family checks passed **168 tests** in a focused native/family/persistence/
catalogue selection before the user requested narrower checks. Independent
frequency responses cover KI bypass, zero permanent droop, transient droop and
inverse water response. Other checks cover the asymmetric deadband, signed
motion, travel-stop recovery and upstream windup. Actual source/runtime graphs
are tested across profiles, including explicit turbine rating and R=0.

For hydraulic PID, **58 tests** initially passed and four fixture assertions
used the wrong header-property name. After correcting `integer_count` to the
actual `icon_count`, the targeted source-contract selection passed **12 tests**
with 28 unrelated cases deselected. The already-passing tests cover independent
closed-loop response for both feedback modes, zero TREG, all three curve
segments/joins, raw damping inside deadband, signed gate motion and actual
machine/source-runtime initialization with separate power bases.

The user requested no full regression after each new model. Subsequent checks
are limited to the new physical family and its source contracts. The last broad
regression remains historical evidence: **2,681 tests passed** before these six
hydraulic bindings were added. No source-simulator runtime comparison is claimed.
