# Minimum excitation limiters

## UEL1

The PSS/E 33.10 Model Library §4.4 (printed pp. 4-6–4-7) and 35.2 Model
Library §4.4 (pp. 105–106) give the same direct 15-CON order and three states.
The diagrams define

- VUR = min(KUR |IT|, VURMAX)
- VUC = min(|KUC VT - j IT|, VUCMAX)
- VUerr = VUC - VUR - KUF VF
- VUEL = clip(REFUEL + (1+s TU1)/(1+s TU2) (1+s TU3)/(1+s TU4)
  clip(KUL VUerr + integral(KUI VUerr), VUIMIN, VUIMAX), VULMIN, VULMAX)

The native template uses rectangular terminal voltage and current inputs, an
explicit field-voltage feedback input, and a REFUEL input. Zero-time lead-lag
stages reduce algebraically; an improper zero-lag/nonzero-lead pair is rejected.
The PSS/E adapter uses the generator's live terminal phasors and field-voltage
signal, and initializes the inactive PI branch at its lower stop when the
source minimum is zero. A composed GENROU/ST1C power-flow fixture checks the
full algebraic and differential residuals. The native equation test checks the
phasor formula, common-frame rotation invariance, zero-time reduction and
invalid limits.

The PSS/E binding currently covers the documented direct layouts and the
existing native exciter UEL insertion paths. REFUEL is initialized to zero;
the source sheets identify it as a VAR but do not provide an independent
user-entered DYR constant. The integration fixture verifies an inactive
operating point with VUIMIN=0; high-value-gate initialization with a negative
minimum still needs a dedicated source-equilibrium case.

## UEL2C

PSS/E 35.2 Model Library §4.6 (printed pp. 110–113) defines a separate
35.2-only direct record with four ICONs and 47 CONs. The source diagram
normalizes filtered real power by the voltage-bias signal raised to K1, looks
up the one-pu P-Q curve, and scales the result by the same signal raised to
K2. The voltage-bias signal is VTF when VTF > 1, 1 when VTF > VBIAS, and
VTF/VBIAS otherwise; negative VBIAS bypasses this logic. KADJ is initialized
from the solved P/Q point, terminal voltage, and XQ. VFB is a dedicated input
for ST7C use.

The native template maps the 35.2 DYR constants and source curve, uses the
source voltage-bias rule, and computes KADJ from the live terminal voltage and
machine-base P/Q. The PSS/E voltage, power, reactive-power, VFB, and terminal
phasor signals are connected to the UEL2C inputs. ST7C's post-gate `Vref_FBs`
is connected to VFB; ST7B retains its existing port list. The connected
GENROU/ST7C fixture passes full algebraic and differential equilibrium checks
for both template and runtime assembly, alongside all mapped-parameter tests.
ICON M+2 selects reflection across the reactive-power axis (0) or first-segment
linear extrapolation (1); the curve is piecewise linear. VULMIN/VULMAX apply
the final output clamp after internal lead-lag bounds. ICON M+3 selects fixed
KFIX at position A (1) or live KADJ at position B (2).

The binding is 35.2-only; profile 36 remains unreviewed. Zero filter and
lead/lag times are rejected because this graph realization divides by those
times. VBIAS=0 is rejected because its source normalization divides by VBIAS.
The source specifies positive times and a nonzero VBIAS for this supported
scope. The UEL2C coverage row therefore records a reviewed binding with these
explicit numerical restrictions; no PSS/E trajectory-equivalence claim is
made.
