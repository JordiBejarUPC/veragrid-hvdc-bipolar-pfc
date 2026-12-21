# Thermal governors and load controllers

## Priority models

IEEEG1, GGOV1 and LCFB1 enable valve/turbine frequency-response studies and load
control interactions. Read the downloaded NERC application guide and IEEE
PES-TR1 report before making a source binding. The older PSERC report provides
additional context; its historical recommendations are not current policy.

## Required distinctions

- IEEEG1 includes valve motion limits and several steam stages. Its source
  header can identify a second machine for cross-compound operation. A single
  mechanical output cannot silently discard the second shaft's fractions.
- GGOV1 includes more than a speed-droop lag: actuator, turbine and operating
  limit/control paths must be preserved. The existing ANDES substitution to
  TGOV1 is not a reviewed equivalent and will not be adopted.
- LCFB1 modifies load references. It belongs in the governor assembly, not as a
  standalone synchronous generator or an unrelated device attribute.
- Turbine MW rating, machine MVA rating and network MVA base are different.
  Initialization, limits, droop and delivered power must use their intended
  bases exactly once.
- Deadband, nonresponsive/baseload operation, valve rates and state stops need
  independent trajectories or transfer-function checks as applicable.

## Current implementation boundary

IEEEG1 and direct-35 IEEEG1D now have reviewed single-shaft bindings. The native
kernel exposes both shaft powers and their total, but importing a shared
cross-compound mechanical assembly remains unsupported. Both referenced machine
identities are inhibited, including the exact secondary unit ID, to avoid silently
activating half the coupled plant. Four steam lags become algebraic at zero time;
valve stops preserve inward recovery at exact boundaries.

LCFB1 now has a native template and an enabled measured-power binding to a
single-shaft IEEEG1. The optional frequency flag contributes bias to the power
error. Its PI correction adds to the initial valve reference; the adapter converts
this to the native governor's total-power reference using the steam-fraction sum.
Electrical setpoint and mechanical reference differ when losses are nonzero.
The source power-disabled flag semantics are not established sufficiently for
activation. IEEEG1D and other governor hosts are not yet connected to this loop.

### GGOV1 audit and correction

IEEE PES-TR1 section 3.1.2.3 / Figure 3-5 specifies three competing demands:
speed/power governor, acceleration limiter and fuel/load limiter. Nonselected
controllers track the selected fuel command; independent free-running integrators
are not equivalent. Fuel flow may depend on shaft speed; droop can use electrical
power, true valve position, requested position or no feedback. The load limiter
measures fuel flow, rather than electrical power. Temperature detection belongs
inside this path, rather than an unrelated fourth low-value-select input.

The former helper ignored Rselect/Flag and used unrelated temperature and
acceleration inputs. It has now been replaced by the physical tracked kernel,
with explicit feedback/fuel enums and separate electrical/mechanical operating
points. GGOV1 and direct-35 GGOV1D have reviewed restricted bindings. Valve and
total load-PI slew limits are implemented; acceleration and transport delay remain
unsupported, and degenerate source load gains remain unreviewed. The fixed
load-cap requirement and equations are derived in [GGOV1.md](GGOV1.md).

The source schemas explicitly allow signed RSELECT while keeping other ICON
fields unsigned. The native catalogue uses four actual physical inputs; saved
declarative graphs retain their previous equations. See GGOV1.md for migration,
release limits and independent closed-loop checks. No source-runtime comparison
is claimed.

## Legacy continuation

Profile 33 now has separate GGOV1DU, IEEEG1SDU and IEEEG3DU source contracts.
The physical kernels are reused with their reviewed base/deadband conversions;
original USRMDL records remain intact. The source-table discrepancies and
cross-compound identity correction are recorded in LEGACY_WRAPPERS.md.

TGOV3 now has a source-oriented six-memory native realization. Its speed path,
T3 governor integrator, UO/UC rate bounds, PMAX/PMIN stops and T4/T5/T6 turbine
chain follow the PSS/E 33.10 §7.36 diagram and 35.2 §7.43 state/constant sheet.
The intercept-valve timing uses `TI` as the absolute event start; `TA` closes,
`TB` starts reopening and `TC` completes reopening. Its plot specifies only the
points `(0,0)`, `(0.3,0.8)` and `(1,1)`, so the native builder linearly
interpolates them. The DYR binding supports the matching 33.10 and 35.2 direct
records, seeds its six states from solved machine torque, and leaves the
out-of-record `TI` event at 9999 seconds by default; users can set the native
event when a fast-valving scenario is intended. The chart interpolation and
default event are explicit restrictions, so source-trajectory equivalence is
not claimed. PSS/E 34 remains unreviewed. TGOV3D/TGOV3DU now share this kernel
with the documented asymmetric speed deadband and turbine-rating conversion.
Positive TRATE scales the turbine pu output through MW, while zero uses machine
MVA; both 35.2 direct and 33.10 wrapper records are covered. Their valve chart
and fast-valving restrictions are inherited from TGOV3. The exact `T1=T2=0`
speed-path reduction is supported; a nonzero numerator with zero `T1` is
rejected.


## Deadband family and nonlinear hydraulic correction

GASTD, IEESGOD, HYGOVD and TGOV1D and their four profile-33 wrappers now have
reviewed bindings. The shared HYGOV parent now implements the filtered PI output
rate, actual-gate droop and nonlinear column rather than the previous reset-lag
approximation. Reference units, source footnote/typo discrepancies and independent
frequency-response evidence are documented in DEADBAND_GOVERNORS.md.


## Three-stage rational speed regulation

IVOGO now shares only the physical rational-stage equations with IVOST. Its
input, role, backward turbine-load initialization, reference offset and output
units are different. Mechanical power and torque are separate native outputs;
the source host connects torque after the explicit speed/base conversion.
See [RATIONAL_FILTER_CONTROLS.md](RATIONAL_FILTER_CONTROLS.md) for source
restrictions, frozen symbolic initial demands and loaded-network RMS evidence.
