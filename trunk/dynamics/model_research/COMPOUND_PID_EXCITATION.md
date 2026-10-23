# Compound-fed PID rotating excitation

## Source contract and independent references

The supplied 35.2 section 6.13 defines AC8C with 27 CONs and five ICONs:
OEL, UEL, SCL, PSS and SW1. OEL/UEL/SCL accept positions 1–3; PSS and SW1
accept 1–2. The supplied source explicitly leaves the depicted SCL signals
unused: validation retains that selector without inventing an SCL controller.
Earlier 33/34 layouts remain unreviewed; 36 inherits provisionally.

Independent evidence is archived as [PowerWorld description](sources/powerworld_ac8c_reference.html),
[regulator/source diagram](sources/powerworld_ac8c_diagram_1.svg),
[rotating-field diagram](sources/powerworld_ac8c_diagram_2.svg) and
[EMTP specification](sources/emtp_ac8c_reference.pdf). The
[MathWorks description](https://uk.mathworks.com/help/simscape-electrical/ref/smac8c.html)
independently explains the supplied winding and power-source components.
Only physical diagrams/descriptions were used, without executable model code.
Platform-specific automatic limit relaxation and time-step corrections are not
silently introduced into the continuous native equations.

## Physical implementation

The existing AC8B PID/winding kernel now accepts an explicit compound circuit.
Its independent potential is KP; the terminal compound potential is
`abs(KP*exp(j*theta)*(V+j*XL*I)+j*KI*I)`. Source-bridge loading is
`KC1*VFE/potential`, where VFE is the **exciter winding current equivalent**.
This is distinct from the generator IFD used by the output diode bridge.
Available supply is the loaded potential capped at VBMAX. It multiplies the
bounded amplifier demand before the winding balance. Consequently steady
amplifier demand is winding loss divided by available supply, and PID demand
is that quantity divided by KA.

The source and output diode bridges remain separate. Limiters can add signed
voltage error, take over before PID, or take over **after PID and before KA/TA**.
Minimum gates precede maximum gates. The PSS alternate point is immediately
after the input minimum gate. Moving pre-gate outputs bypass absent takeover
controllers exactly. Actual MNLEX connects at the chosen UEL point; the selected
operating point must remain feasible. Source provenance stays in PsseCircuit.

Ten inputs and five outputs match the documented native wrapper. Five full-order
memories are retained, with exact disabled PID/zero-time reductions inherited
from the reviewed kernel. Native docstrings contain physical behavior, units,
ports, initialization and capabilities without source-product attribution.
Saved generated graphs are not rewritten; fresh catalogue instances use the
reviewed physical interface.

## Validation and remaining limits

57 focused checks cover all native limiter/PSS locations, independent source
loading calculations, all 36 full-machine location/source combinations and the
release contract. The AC8B shared-kernel regression passed 23 checks. A separate
44-check selected run covers disturbed limiter ordering, affected ST4C wiring,
AC8C persistence and editor interfaces. Compatible actual MNLEX connections are
checked separately at all three UEL locations in stored and cloned graphs.

No executable vendor trajectory comparison is available. Rounded diode branch
transitions retain their existing piecewise definitions. Automatic KE calibration,
invalid saturation samples, improper derivative action and unreviewed auxiliary
controllers remain unsupported rather than guessed. Initial available supply
must be positive, and field/PID/amplifier/gate capabilities must admit the initial
operating point. Continuous zero-supply excursions retain winding memory.
