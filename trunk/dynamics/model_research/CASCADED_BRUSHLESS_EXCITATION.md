# Cascaded brushless excitation

## Reviewed AC7B layout and equations

Supplied 33.10 section 6.1 and 35.2 section 6.9 agree on 27 CONs without ICONs.
The common schema preserves the exact order; 34 inherits and 36 is provisional.
Independent physical evidence is archived as the [primary diagram](sources/powerworld_ac7b_diagram.svg),
[parameter page](sources/powerworld_ac7b_reference.html) and
[diagram PDF](sources/powerworld_ac7b_reference.pdf). No implementation code was copied.
The adjacent [AC7C description](https://uk.mathworks.com/help/simscape-electrical/ref/smac7c.html)
independently identifies the cascaded loops and negative forcing capability.

A bounded voltage PID feeds a separately bounded field PI after subtracting
KF1 times delivered field and KF2 times winding current equivalent. Both
integrators stop only when driving their own total controller demand farther
outside its capability. KF3 rate feedback measures winding VFE and opposes
voltage error. It does not measure delivered EFD.

The field PI is multiplied by KP times actual terminal magnitude. The exact
source convention KP=0 bypasses this multiplication with unity supply. This
structural selection requires rebuilding if changed. A separate lower forcing
floor is **-KL*VFE**: it clips negative voltage rather than adding an artificial
steady damping loss. Winding dynamics integrate forcing minus VFE through TE.
VFE includes KE*VE, quadratic saturation and KD*IFD. Directional VEMIN and
VFEMAX stops preserve inward recovery. A loaded diode bridge converts VE to EFD.

Seven native inputs and three outputs are documented in the builder. Initial
VE comes from analytical diode inversion; winding loss divided by actual supply
sets field-PI demand. Each enabled integral stores its required operating demand;
proportional-only loops instead retain an explicit reference offset. Actual PSS
and MNLEX biases participate. Saturation samples may be supplied in either
order if voltage and excess field are strictly monotonic. Source provenance and
unreviewed outcomes remain on PsseCircuit, never on native devices.

## Validation and limitations

13 initial native checks passed: all integral/supply variants, independent
mixed-feedback frequency response, negative forcing floor, supply collapse and
both saturation-sample orders. 36 conversion checks passed across supplied
33/35, stored/cloned graphs, KP=0/positive and all four integral combinations,
with real PSS/MNLEX bias. Three additional native checks cover winding-stop
recovery and exact disabled paths. Eight selected checks cover these paths,
AC7B catalogue persistence, editor ports and compiled loaded-network RMS startup.
Automatic KE calibration and improper derivative data are explicitly declined.
DC4B's affected shared-kernel regression also passed 33 checks.

No executable vendor trajectory comparison or broad suite was run. High inner
feedback gains can produce stiff winding dynamics; a 30 ms equilibrium runtime
is startup evidence, not a general large-disturbance accuracy claim.

## Reviewed AC7C modern variant

The supplied 35.2 section 6.10 has 33 CONs and six ICONs: OEL, UEL, SCL,
PSS, SW1 and SW2. Although its title says AC7CU1, the literal direct record
is **AC7C**; no user-wrapper layout is invented from the title. Earlier 33/34
profiles remain unreviewed and 36 is provisional. The source-declared unused
SCL signals are retained without silently activating SCL controllers.

The archived [modern diagram](sources/powerworld_ac7c_diagram_1.svg),
[rotating-field detail](sources/powerworld_ac7c_diagram_2.svg) and
[parameter page](sources/powerworld_ac7c_reference.html) specify compound supply
versus **KR*live EFD** self-excitation. This multiplies the field-PI command,
not the outer PID command. The source bridge loads on winding VFE, whereas
the output bridge loads on generator IFD. Its KP symbol is shared with the
potential circuit rather than declared twice. The source-independent and
terminal-compound choices remain separate from self-excitation.

UEL has signed addition, input takeover and post-voltage-PID takeover choices.
OEL additionally has a takeover gate after field PI, before supply multiplication.
PSS can add before or immediately after the input minimum gate. Six native
outputs expose field plus all five pre-gate demands for exact absent-controller
bypass. Ten inputs match the phasor-based host interface. Source-native initial
field/current/sensing and actual summed biases are explicitly frozen and wired.

26 native checks passed across all limiter locations and both power arrangements,
including an independently derived transfer for live self-excitation. It includes
the incremental KR*PI0*EFD supply contribution: treating self-excitation as a
constant supply fails this check. 58 source checks passed across all location/PSS/
power choices, both physical potential choices, actual MNLEX and release/rejection
boundaries. A further 28 selected checks passed for 24 disturbed routing cases,
AC7C persistence/editor ports and both compiled loaded-network power arrangements.
The affected AC7B native batch passed all 16 checks after kernel sharing.

The modern KP=0 convention under selected rectified potential remains explicitly
**unsupported at the source adapter**, including when a current potential term
could supply voltage. Its inherited sheet note is insufficient to choose between
legacy unity bypass and the new potential circuit. Self-excitation requires
positive KR and a feasible positive initial field supply. Physical native compound
circuits retain their explicit settings. Automatic KE calibration, unreviewed
auxiliary controllers and executable vendor trajectory equivalence remain outside
the reviewed scope. No broad suite was run.
