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

## Next modern variant: AC7C remains pending

The supplied 35 sheet has 33 CONs and six ICONs, including four OEL locations,
three UEL/SCL locations, two PSS locations and two independent supply selectors.
The archived [modern diagram](sources/powerworld_ac7c_diagram_1.svg),
[rotating-field detail](sources/powerworld_ac7c_diagram_2.svg) and
[parameter page](sources/powerworld_ac7c_reference.html) expose a loaded compound
supply versus KR*EFD self-excitation and a further OEL gate after inner PI.
The exact KP=0 convention in conjunction with these new selectors needs separate
review; no AC7B alias or guessed modern binding has been introduced.
