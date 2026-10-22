# Delayed engine governors

## Evidence and implementation

The supplied Model Library 33.10 sections 7.3–7.5 and ModelLibrary 35.2
sections 7.3–7.5 define DEGOV, DEGOV1 and the deadband extension. Independent
[PowerWorld diagram](sources/powerworld_degov1_governor_diagram.pdf),
[OPAL-RT reference](sources/opal_diesel_governor_reference.html) and
[Kim et al., JAMET 45(6), 392–397 (2021)](sources/jamet_marine_diesel_generator_2021.html)
corroborate the physical controller, actuator and combustion-delay structure.
The article DOI is [10.5916/jamet.2021.45.6.392](https://doi.org/10.5916/jamet.2021.45.6.392).
Original downloaded bytes, attribution and hashes are in SOURCES.md. Failed
institutional, publisher and Typhoon downloads are recorded there explicitly.
Daccò, Falabretti and Vicario, DOI 10.1155/2023/3048966, was also consulted
online; its payload was not successfully archived and is not listed as a download.

The native implementation is independently written from transfer equations:

- Control box: `(1+s*T3)/(1+s*T1+s²*T1*T2)`.
- Fuel actuator: `K*(1+s*T4)/(s*(1+s*T5)*(1+s*T6))`.
- Throttle: external static saturation of actuator output at TMIN/TMAX.
- Shaft torque: transport-delayed bounded throttle.
- Shaft power: delayed torque times absolute shaft speed.

Two derivative-chain memories realize the control-box denominator directly,
including complex poles. Three actuator memories realize its two poles and
integrator. No numerical input differentiation or artificial short lag is used.
Static fuel saturation leaves actuator memories intact; no undocumented tracking
reset is introduced. Vendor executable saturation-recovery trajectories have not
been compared, so that nonlinear boundary remains a validation limitation.

DEGOV is isochronous. DEGOV1 subtracts DROOP times either the undelayed bounded
throttle (ICON=0) or electrical power through `1/(1+s*TE)` (ICON=1).
Electrical and mechanical operating-point values are separate, including machine
stator losses. The importer connects native torque output to the machine torque
port, avoiding a second speed multiplication. Input and output scaling uses the
machine base, or an explicitly positive turbine TRATE for deadband variants.
The reference is frozen from the actual selected operating-point feedback.

The deadband is continuous: `max(dw-DBH,0)+min(dw-DBL,0)`, before speed/droop
summation. It preserves the two signs independently. T1/T2/T5/T6 and K must be
positive; T3/T4/TE and droop must be nonnegative. TE=0 is an exact power-measurement
bypass. Invalid selectors, bounds and rating/deadband signs are rejected.

## Release-owned record contracts

| Identifier | Reviewed contract | Release boundary |
| --- | --- | --- |
| DEGOV | 10 CON, no ICON | Matching supplied 33/35 order; inherited 34; 36 provisional. |
| DEGOV1 | 12 CON, one droop-control ICON | Matching supplied 33/35 order; inherited 34; 36 provisional. |
| DEGOV1D | Parent 12 CON plus DBH, DBL, TRATE; one ICON | Direct built-in reviewed in 35; inherited provisionally in 36; not activated as a direct built-in in 33/34. |
| DEGOV1DU | USRMDL IC=5, IT=0, NI=1, NC=15, NS=6, NV=15 | Explicit supplied 33 contract only; later profiles retain generic payload. |

The 33 section heading/inventory prints `DEGOVIDU`, whereas its actual record
example calls subroutine `DEGOV1DU`. The literal wrapper name is supported.
The heading spelling remains pending in the 445-name inventory; no undocumented
subroutine alias is invented to increase the coverage count.

## Delay numerics and persistence

Positive delay uses the existing TimeDelayLogic mode and accepted-boundary history.
The output holds the most recent sample at or before `t-TD`; before history starts,
it holds the first equilibrium sample. It is a zero-order hold, not an interpolated
continuous history or a Padé approximation. Samples and release times are resolved
on accepted boundaries; studies must converge their chosen step against TD and the
fast actuator time constants. No step-independent source trajectory equivalence
is claimed. Source sheets describe a 12-step delay-table limit; the native history
is not restricted to that source allocation. It does not silently shorten TD.

The native zero-delay construction is algebraic and has no history. Imported
records require positive TD as documented by the supplied sheets. Saved graphs
use the existing procedural codec; cloned runtime graphs remap the retained torque
mode and throttle expression. The mode's startup value references actual initialized
torque, never the standalone template's numerical fallback.

Focused checks cover independent small-signal transfer functions, both droop
signals, the electrical transducer, external throttle saturation, asymmetric
speed deadband, compiled/interpreted history, persistence, source release grammar,
legacy allocation contracts and real-machine initialization with nonunit MBASE
and TRATE. A loaded-network RMS-driver check exercises the compiled runtime.
These checks do not replace vendor executable transient comparisons.
