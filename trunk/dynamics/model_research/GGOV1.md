# Tracked fuel-valve governor: equation and compatibility review

```mermaid
flowchart LR
    S[Speed and droop] --> G[Speed regulator]
    P[Fuel measurement] --> L[Tracked load limiter]
    A[Acceleration limiter when KA and ASET are positive] --> M[Low-value selector]
    G --> M
    L --> M
    M --> V[Valve dynamics]
    V --> D[Optional fuel transport delay]
    D --> T[Turbine power]
    M -. tracking .-> G
    M -. tracking .-> L
```

## Evidence

Read the archived IEEE PES-TR1 (January 2013), section 3.1.2.3, Figure 3-5
(PDF page 37), alongside the supplied 33.10 section 7.12 and 35.2 sections
7.12/7.13. The supplied 35.2 application guide section 18.18 explicitly assigns
Rup/Rdown to the output of the load PI controller. The archived PowerWorld
block-diagram sheet (PDF page 138) and downloaded HTML reference provide an
independent comparison. Their historical platform limitations are not adopted:
the 2017 diagram explicitly omits several rate inputs, whereas the native
realization implements valve and load-demand slew bounds.

The IEEE report specifies tracking through selected-command feedback. It does
not support replacing the complete model with TGOV1. No implementation code
from ANDES, OpenIPSL or another simulator was copied.

## Native realization

`governors/ggov1.py` replaces the former helper. The asymmetric speed-deadband
variant is `governors/ggov1d.py`. The generic catalogue now has 125 entries;
the fuel-governor batch reached 62/445 reviewed source bindings. One native entry is new; GGOV1 already
existed but its equations were not suitable for a reviewed binding.

Let w be absolute speed, u the selected travel-limited command, v actual valve
stroke, Pe measured electrical power and r permanent droop. The combined error
is speed/load reference plus supervisory reset, minus speed deviation and r
times the selected droop measurement. An optional asymmetric speed deadband
precedes this sum; the existing symmetric error deadband follows it. The source
selects measured Pe, v, u or zero for permanent-droop feedback.
In GGOV1D, the inspected PSS/E binary uses the deadband output in the
acceleration, fuel and damping paths too; w in those formulas denotes one plus
that adjusted deviation. The numerical deadband thresholds and equality behavior
still need an independent PSS/E run.

Speed demand is `Kp*error + filtered_derivative + I`. The integral memory obeys
`dI/dt = (Ki/Kp)*(u-I)`, with directional integral-state stops. When this regulator
is selected, that feedback realizes PI action and includes the documented
interaction with derivative action. When another demand wins, the same equation
tracks its selected command. Independent unconstrained `Ki*error` integration
would lose that takeover behavior. Kp must be positive in this realization; Ki=0
uses a proportional operating-point reference offset. Positive derivative gain
requires a positive derivative-filter time; zero gain removes the filter state.

Valve velocity is `clip((u-v)/Tact, Rclose, Ropen)`. Valve-position stops act
separately and release inward immediately. Fuel is v for speed-independent
sources, or v*w for shaft-driven sources. Turbine power follows
`Kturb*(fuel-Wfnl)` through its lead/lag. Positive Dm subtracts Dm*(w-1) from
mechanical power. Negative Dm instead multiplies fuel in the load measurement
path by `w**Dm` and does not add mechanical damping.

The load limiter senses fuel through temperature lead/lag followed by the
positive-time measurement state z. Its fixed limit reference gives error
`e = Ldref/Kturb + Wfnl - z`. Represent total PI demand as state y and reconstruct
its integral memory as `J = y-Kpload*e`. Then:

```
e_dot = -(temperature-z)/Tfload
tracking = (Kiload/Kpload)*(u-J)
y_dot = clip(Kpload*e_dot + tracking, Rdown, Rup)
load_demand = clip(y, Vmin, 1)
u = clip(min(speed_demand, load_demand), Vmin, Vmax)
```

Without active slew clipping this is exactly the tracked PI realization; its
proportional and integral contributions both enter the slew bound. Clipping only
the integral derivative would leave an uncontrolled proportional output rate.
The fixed load reference is a construction coefficient, not an exposed live
signal; varying it would require a reviewed reference-rate/event realization.
With `Kiload=0`, tracking is zero while the proportional error-rate response
and slew limits remain active; this proportional-only branch is supported.
Enabled load control still requires positive `Tfload`. `Kpload=0` pure-integral
operation remains unsupported because its source initialization/tracking
convention has not been established. Both-zero source gains are not activated
through the DYR binding.

Supervisory reset integrates `Kimw*(Pmwset-Pe)` without the 1.1*r bounds used by
another platform. The supplied source diagram omits those bounds. Initial
Pmwset is electrical power; initial fuel and speed reference derive separately
from mechanical power, including machine losses. The importer freezes the native
operating-point parameter on the selected turbine base. Positive TRATE selects
turbine MW; zero selects machine MVA. The mechanical network output is converted
back to system base exactly once.

## Interfaces and persistence

The native builder has four physical open inputs: absolute speed, electrical
power, speed/load reference and electrical-power setpoint. Enabled acceleration
limiting adds two trial-sampling inputs, which the DYR adapter binds. Outputs retain
mechanical power, valve stroke and selected command. The previous unreviewed
five-input helper exposed separate acceleration and temperature measurements
that did not match the physical diagram. Callers constructing fresh graphs must
use the corrected four-input interface. Previously saved declarative graphs are
not rewritten, so loading them does not silently replace their equations.

Construction parameters select feedback, fuel characteristic, deadband structure
and zero-time branches. Serialized graphs preserve the chosen realization.
Changing structural parameter signs or zeros requires rebuilding the graph.

## Source profiles and deliberate restrictions

- GGOV1: two integer ICONs and 33 CONs match both supplied snapshots. Profiles
  33/34/35/36 parse this layout; 34/36 lack independent model-library manuals.
- RSELECT alone permits signed integer ICON values. FLAG and unrelated index
  fields remain unsigned; quoted/floating selectors are rejected. Conversion
  accepts only -2/-1/0/1 and a binary fuel flag.
- GGOV1D: direct 35 layout adds DBH/DBL, yielding 35 constants; 36 inherits it
  provisionally. Direct 33/34 assignments remain unsupported. Legacy GGOV1DU
  user-model headers are retained without aliases or automatic substitution.
- Nonzero TENG uses accepted-sample delay history; timing accuracy and PSS/E
  equivalence remain unverified.
- Positive KA and ASET enable the trial-sampled acceleration override. The
  inspected PSS/E GGOV1 routine bypasses it if either is zero. Its numerical
  trial behavior and other releases remain to be compared with source runs.
- Source load Kpload and Tfload must be positive; Kiload may be zero. Pure-integral
  load control, both-zero source bypass, and the disabled-source initialization
  convention remain unsupported.
- Constant load-power limit only; no event mapping that changes Ldref is claimed.
- External LCFB1 remains limited to its separately reviewed IEEEG1 assembly.

## Validation

Focused RMS/import/parser/catalogue/persistence checks: 244 passed,
771 deselected. Native checks include independent closed-loop frequency responses
for each droop and fuel choice, PI/PID-only structures, the active fuel-load loop,
positive/negative Dm, total PI slew clipping, valve stops/recovery, separate
symmetric/asymmetric deadbands, tracking takeover, equilibrium and exact zero-time
branches. Source checks exercise both ratings, nonzero losses, all feedback/fuel
choices, stored/runtime graphs, release headers, signed-field scope and atomic
rejection of unreviewed combinations. JSON persistence covers both native models.
Broad RMS/PSSe/catalogue/symbolic regression: **2,294 passed in 390.57 seconds**.
The exact command and archive validation are recorded in PROGRESS.md.

No running source-simulator reference comparison is available. The realization is
supported by diagrams, equation derivation and independent numerical checks;
source-runtime equivalence, especially finite-step limiter takeover, is unverified.

## Legacy wrapper integration (now implemented for profile 33)

The supplied 33.10 section 7.13 uses `USRMDL` with subroutine `GGOV1DU` and
allocation tuple `(IC, IT, NI, NC, NS, NV) = (5, 0, 2, 35, 10, 22)`.
Its payload is the two signed/unsigned selectors followed by the same 33 physical
constants and DBH/DBL. The explicit wrapper binding is now implemented without renaming the source
record. See [LEGACY_WRAPPERS.md](LEGACY_WRAPPERS.md) for allocation validation,
release boundaries, related governors, source preservation and regression checks.
