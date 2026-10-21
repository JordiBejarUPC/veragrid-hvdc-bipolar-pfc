# Filtered compound-source cascaded PI excitation

## Evidence

The supplied 35.2 ModelLibrary section 6.76 establishes ST4C's twenty-one CONs,
five ICONs, five continuous states and the explicit note that its displayed SCL
signals are not used. It does not provide a complete equation diagram on that
sheet. Independent physical diagrams and unit descriptions are archived:

- [PowerWorld ST4C diagram](sources/powerworld_st4c_exciter_diagram.pdf), first
  page (the second page describes another generic rotating-exciter submodel and
  is not included in this native static model).
- [Erwan Guichard, RTE, Collaborative Open-Source Dynamic Simulation Library](sources/colib_st4c_model_description.html),
  published 2024-05-04: physical signal descriptions, units and distinctions from
  ST4B. Its implementation links were not followed as implementation evidence.

No third-party model implementation code was copied. Both archived artifacts
retain attribution and their exact payload hashes in SOURCES.md. Attempts to
retrieve the UCD anti-windup doctoral thesis from two institutional endpoints
failed; no failed payload is counted as an archived specification. The linked
institutional IEEE-standard endpoint also rejected access during online research.
These failures do not justify inventing equations or claiming vendor benchmarks.

## Physical realization

The voltage PI is KPR+KIR/s with total-demand non-windup limits VRMIN/VRMAX.
Its demand opposes bridge feedback before a second bounded PI KPM+KIM/s with
VMMIN/VMMAX limits. A **separate firing lag** 1/(1+s*TA) has its own
VAMIN/VAMAX directional stops. Only then is its output VA multiplied by
available rectified field supply VB.

Feedback is KG*VA/(1+s*TG), externally capped at VGMAX. **The feedback senses
VA before the supply multiplier**, not delivered EFD. Its memory can exceed
VGMAX and recover; clipping does not add an undocumented feedback-memory stop.
This differs from the reviewed ESST4B realization and is not implemented as a
model-name alias. There are five continuous memories with active PI integrals,
positive TR and TA. Zero TR/TA and integral gains remove their memories exactly;
TG remains strictly positive and KPR is positive as specified by the source sheet.

For terminal supply, potential is
`abs(KP*exp(j*theta)*(V+j*XL*I)+j*KI*I)`. For independent supply it is **KP**,
not unity and not terminal magnitude. The commutating rectifier uses actual
field current; VBMAX caps loaded available voltage. THETAP is in degrees.
Terminal current phasors are converted to machine base exactly once.

UEL and OEL each have three physical insertion choices: signed error addition,
regulator-input take-over, or take-over after the inner PI. The high UEL gate
precedes the low OEL gate at both take-over locations. PSS selection 1 adds before
the input UEL gate; selection 2 adds **between** the input UEL and OEL gates.
It is not an addition at the outer PI output. Native enums represent these
choices explicitly. Five exposed outputs provide field and four pre-gate
signals, so an absent take-over controller bypasses a moving actual signal
without a fabricated numerical infinity or a frozen operating-point value.

Separate voltage, field, supplement and additive-limiter operating-point values
seed the two integrals, firing state, filtered feedback and reference. A nonzero
initial field requires positive available supply and feasible regulator/firing
capabilities. Pure proportional reductions use the corresponding initial error,
rather than preserving a disabled integral as a hidden bias.

## Import boundary and compatibility

Only the supplied modern 35 direct layout is activated; profile 36 inherits it
provisionally. Profiles 33/34 retain unreviewed payload and do not silently gain a
modern schema. ICON order is PSS, OEL, UEL, SCL, SW1. CON order is TR, KPR, KIR,
VRMAX, VRMIN, KPM, KIM, VMMAX, VMMIN, TA, VAMAX, VAMIN, KG, TG, VGMAX, KP, KI,
XL, THETAP, KC, VBMAX. All five ICONs are validated, including the source's
retained but unused SCL selection. SCL signals are not connected because the
source sheet explicitly says they are unused; a supplied unreviewed SCL model
continues to block the machine through the normal assembly policy.

Compatible MNLEX controllers connect at the actual selected additive or take-over
point. Native current/voltage units are preserved rather than changing their
signal into another control quantity. The earlier blanket take-over restriction
was lifted after complete-machine checks covered actual limiting signals at all
three UEL locations, including compatible nonzero PSS bias and cloned graphs.
As for all limited models, the initial gates and regulator/bridge capabilities
must admit the requested power-flow operating point. Absent take-over controllers
continue to use moving exact bypass. Source-specific outcomes remain owned by
PsseCircuit.conversion_report, without adding metadata to device classes.

Fresh native ST4C templates now expose ten inputs and five outputs with physical
five-state equations. Previously saved serialized graphs are not rewritten.
Existing catalogue dispatch and exports use the updated builder; source constants
and version status remain in IO.

## Validation

Independent linearized responses include both PI loops, firing dynamics,
filtered feedback and supply multiplication for terminal and independent sources.
They cover proportional reductions and exact zero firing time. Nonlinear checks
cover each selected high/low insertion stage, conflicting gate demands,
supplement placement, independent PI stops and external feedback clipping.
Actual-machine tests include machine-base phasors, nonzero PSS/additive UEL biases,
stored/cloned graphs and exact moving bypass of absent take-over controllers.
Native JSON persistence and the catalogue persistence path are checked separately.
Vendor executable transient comparisons and switching-boundary numerical
convergence remain unverified.
