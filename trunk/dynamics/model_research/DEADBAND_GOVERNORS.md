# Gas, steam and nonlinear hydraulic deadband governor families

## Completed family scope

Eight additional source bindings are implemented: direct-35 GASTD, IEESGOD,
HYGOVD and TGOV1D, and profile-33 GASTDU, IEESGODU, HYGOVDU and TGOV1DU.
The native catalogue adds four entries and reuses the shared physical stages.
The HYGOV parent kernel is corrected rather than propagating its old loop into
HYGOVD. This batch reaches 73/445 reviewed source identifiers and 129 native
catalogue entries; it does not complete the remaining 372 source identifiers.

| Family | CONs | Profile-33 allocation (IC,IT,NI,NC,NS,NV) | Source authority |
| --- | --- | --- | --- |
| GASTD / GASTDU | 12 | 5,0,0,12,3,2 | 35.2 section 7.9; 33.10 section 7.9 |
| IEESGOD / IEESGODU | 14 | 5,0,0,14,5,2 | 35.2 section 7.30; 33.10 section 7.27 |
| HYGOVD / HYGOVDU | 15 | 5,0,0,15,4,3 | 35.2 section 7.18; 33.10 section 7.15 |
| TGOV1D / TGOV1DU | 10 | 5,0,0,10,2,2 | 35.2 section 7.41; 33.10 section 7.34 |

Direct 36 layouts inherit 35 provisionally. Direct 33/34 layouts remain
unsupported; legacy wrappers remain reviewed only in 33. The complete calling
contract, subroutine name, raw payload and source tokens remain separate from
the reused physical builder. The older GASTDU example misspells USRMDL as URSMDL,
and the HYGOVDU example prints HYDGOVDU. These spelling errors are recorded;
they do not become automatic aliases in the parser.

## Shared deadband and mechanical damping

For speed deviation d, the controlled deviation is
`max(d-DBH,0)+min(d-DBL,0)`, with DBL <= 0 <= DBH. Both-zero thresholds remove
the switching expression structurally, preserving the equilibrium Jacobian.
This stage belongs to the native control realization, not the import layer.

Gas, simple-steam and hydraulic damping still use **raw** speed deviation.
Blocking the control input must not disable mechanical damping inside the band.
IEESGOD has no independent mechanical damping coefficient. Deadbands precede
the gas inverse-droop path or steam speed compensation; limits and physical
steam/fuel states retain the parent equations.

## HYGOV correction

The former helper filtered speed alone and approximated desired gate with a
reset lag. Its temporary feedback used gate minus water flow. That is not the
supplied filtered PI governor diagram. The corrected equations use filtered
error e, desired gate c, actual gate g and water flow q:

```
e_dot = (speed_load_reference - controlled_speed - R*g - e)/Tf
c_dot = directional_stop(c, clip((e_dot + e/Tr)/r, -VELM, VELM), GMIN, GMAX)
g_dot = (c-g)/Tg
h = (q/g)^2
q_dot = (1-h)/Tw
Pm = At*(q-qNL)*h - Dturb*g*raw_speed_deviation
```

The desired-gate derivative is exactly the PI transfer
`(1+s*Tr)/(r*Tr*s)` driven by filtered error. Its **total output**, including
proportional action, receives velocity and position limits before the separate
actual-gate servo. Hydraulic head uses the physical ratio q/g, without a small
denominator substituted for gate position. The domain requires positive actual
gate. Nonnegative bounded demand and positive initial gate give asymptotic
closure through the servo; a closed-gate equilibrium at zero flow is outside
this realization. Conventional turbine operation requires positive times,
droops and gain; no pump/turbine mode is invented.

Nominal-head equilibrium has `gate=flow=Pm0/At+qNL` and
`speed_load_reference=R*gate`. The reference is in speed units. The previous
helper treated it as gate position. Port count/order remains speed/reference
and mechanical power/gate/flow, but new callers must use the corrected reference
units. Saved declarative graphs are not rewritten when loaded.

An independent frequency-response check closes the filtered PI/servo loop
through actual-gate droop. Linearizing the nonlinear water column at gate g0
produces flow lag `1/(1+s*g0*Tw/2)` and the operating-point-dependent inverse
power numerator. Tests vary gain, no-load flow and water time, so a generic
positive first-order turbine lag cannot pass as an equivalent.

## Simple-steam valve and power bases

TGOV1D has a non-windup valve lag followed by `(1+s*T2)/(1+s*T3)` and independent
raw-speed damping. Its native power-reference port makes the operating-point
scaling explicit; the adapter derives the frozen reference from machine torque.
The source's speed-reference convention is not exposed as an unexplained gain
inside a native input label. Positive T1/T3 are required.

All four variants include TRATE with the explicit definition that zero selects
MBASE. Positive TRATE therefore selects the declared turbine MW base for their
internal power quantities; the network output is scaled once to system base.
The TGOV1D footnote still says generator MVA while the added TRATE description
selects a turbine rating. The binding follows the explicit TRATE selector and
records the conflicting footnote here. The 33.10/35.2 related-family definitions
and independent simulator turbine-rating fields corroborate this interpretation.
No source-runtime comparison is claimed to resolve numerical implementation
particulars beyond the reviewed equations.

## Public research and platform boundaries

The archive includes separate primary simulator references for gas, staged
steam, simple steam and hydraulic deadband families, with URLs, bytes and hashes
in SOURCES.md. The first guessed gas URL returned 404; the actual model page is
GAST_PTI and GASTD and was retrieved successfully. No 404 body was saved.

The HYGOV reference also describes platform-specific extensions to its parent
model. Those nonlinear gate/blade curves, alternate deadbands and autocorrection
rules are not added to the supplied twelve/fifteen-constant source layouts.
The supplied model sheets and previously archived IEEE turbine-governor report
remain the equation/layout authority for the implemented scope.

## Validation evidence

- Forty independent native checks cover zero-band transfer functions, unequal
  pickup thresholds, damping inside the band, nonlinear hydraulic response,
  total PI stops/velocity and water acceleration direction.
- Focused native/import/catalogue/persistence run: **222 passed**.
- Initial existing regression selection after replacing the hydraulic kernel:
  **272 passed, 540 deselected**.
- Real power-flow equilibrium checks exercise all eight direct/legacy bindings,
  machine/turbine bases and stored/runtime graphs. Invalid ratings/deadband
  signs and printed keyword/name typos cannot activate incomplete assemblies.
- Full RMS/PSSe/catalogue/symbolic regression is running; final result belongs
  in PROGRESS.md.

The 445-entry MODEL_COVERAGE.csv ledger records every supplied main/legacy
identifier, independent native-catalogue availability, reviewed binding status
and each parser-profile layout. Its executable checker detects a stale ledger.
Pending rows do not count as implementations.
