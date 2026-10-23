# Bounded PID brushless excitation

## Source and equation evidence

AC8B has matching twenty-one-CON direct layouts in the supplied Model Library
33.10 section 6.2 and ModelLibrary 35.2 section 6.11. The older sheet includes
the full physical diagram, including PID/amplifier capability separation,
field-current ceiling and commutation branches. The independently downloaded
[PowerWorld AC8B reference](sources/powerworld_ac8b_exciter_reference.html)
provides additional model/parameter context. Original bytes and source hashes
are recorded in SOURCES.md. No third-party model implementation was copied.

The ordered source fields are TR, KPR, KIR, KDR, TDR, VPIDMAX, VPIDMIN, KA, TA,
VRMAX, VRMIN, KC, KD, KE, TE, VFEMAX, VEMIN, E1, SE1, E2, SE2. There are no
ICONs in this direct assignment. Profiles 33/35 agree; 34 inherits that unchanged
contract and 36 remains provisional. This is not the source's separate ESAC8B
DC-field realization or the sampled outer-loop AC8BBU2 wrapper.

## Native realization

Voltage sensing precedes the error sum containing reference and additive PSS,
UEL and OEL inputs. A bounded parallel regulator has transfer
`KPR+KIR/s+s*KDR/(1+s*TDR)`. Its integral stops according to total PID demand,
including proportional and derivative contributions. The independent bounded
amplifier is `KA/(1+s*TA)`. PID and amplifier capabilities are not interchangeable.

The rotating winding obeys
`TE*dVE/dt = VR - KE*VE - magnetic_loss(VE) - KD*IFD`.
Magnetic excess is a thresholded quadratic fitted through E1*SE1 and E2*SE2.
Both zero factors remove saturation exactly. The lower memory stop is VEMIN;
the upper stop uses total equivalent field VFE reaching VFEMAX. Positive KE
makes the equivalent upper-state comparison
`VE >= (VFEMAX-KD*IFD-magnetic_loss)/KE` well defined. A current step can move
that ceiling past winding memory; outward motion stops while inward recovery
remains available. Continuous memory is not reset to a moving algebraic bound.

The loaded diode bridge delivers `EFD=VE*FEX(KC*IFD/VE)`, retaining unloaded,
linear, square-root, final-linear and blocked regions. The existing shared
rectifier function and explicit safe-division rule are reused. There is no
substitute DC-exciter field equation or constant rectifier-efficiency alias.

### Initial commutation inversion

Let C=KC*IFD0 and E=initial delivered field. Three conducting candidates follow
directly from the piecewise physical equations:

- First linear region: `VE0=E+0.577*C`.
- Middle region: `VE0=sqrt((E²+C²)/0.75)`.
- Final linear region: `VE0=E/1.732+C`.

Each candidate's region is checked by its corresponding loading ratio; nonpositive
loading selects the unloaded VE0=E branch. Winding resistance, magnetic excess and
current demagnetization then determine initial amplifier/PID forcing. This keeps
internal VE and delivered EFD distinct and preserves all three conducting regimes.
Published rounded commutation constants have narrow transition discontinuities;
they are retained rather than silently smoothed. Exact transition/gap operating
points and vendor executable comparisons remain unverified. RMS initialization
must satisfy the actual graph residuals, not merely these candidate expressions.

Active integral action stores the initial PID demand at zero error. Without
integral action, the reference contains the required proportional initial error.
Derivative memories start at the actual steady error. Separate initial voltage,
field current, field voltage and total auxiliary bias are frozen from the host.
The machine's live rotor current drives both commutation and demagnetization.

## Domain and interface

KA, KE, TE and VFEMAX must be positive; sensing/amplifier times, PID gains,
commutation, demagnetization and lower field stop are nonnegative. Enabled
derivative action requires positive TDR. There must be proportional or integral
steady action. Saturation requires two positive increasing samples or both
factors zero. Automatic zero-KE calibration and single-zero saturation sample
configurations remain outside this reviewed implementation.

Positive sensing/amplifier times with active I/D channels give five continuous
memories. Disabled I/D channels and zero sensing/amplifier times reduce exactly;
no artificial small lag is introduced. Six input ports are sensed voltage,
reference, supplement, field current, UEL and OEL. Three outputs are delivered
field, equivalent field and bounded PID demand. Fresh native catalogue interfaces
replace the previous generated graph; saved serialized graphs are not rewritten.
Source-specific records/reports remain owned by PsseCircuit, not device metadata.

## Checks

Focused checks reconstruct initial field through all three conducting regions
and unloaded/negative-loading cases, independently derive the PID/amplifier/
field transfer, verify loaded winding equilibria, move a current ceiling past
continuous memory and check inward recovery. Magnetic samples reproduce both
calibrated losses. PID and amplifier stops recover independently. Actual-machine
checks cover supplied early/modern schemas, live rotor current, nonzero PSS/UEL
bias and stored/cloned graphs. Catalogue persistence and editor-safe interfaces
are checked separately. No whole-suite run is required for each model.
