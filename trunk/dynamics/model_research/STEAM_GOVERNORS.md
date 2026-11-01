# TGOV4 and TGOV5 source review

## Reviewed source contracts

The supplied PSS/E 33.10 `DOCS 33/MODELS.pdf` identifies TGOV4 in section 7.38
and TGOV5 in section 7.39. PSS/E 35.2 `DOCS 35/ModelLibrary.pdf` identifies
them in sections 7.45 and 7.46. Both releases specify the same ordered fields:

| Model | 33.10 / 35.2 source header | CONs | Native/import status |
| --- | --- | ---: | --- |
| TGOV4 | `NCV`, `NIV`, `MODE` | 52 | Native thermal template; DYR import pending |
| TGOV5 | linked machine `JBUS`, `M` | 49 | Pending |

`M` is a one- or two-character machine identifier and must retain leading
zeros. The versioned parsers preserve the exact order and gate profiles 34/36.
TGOV4 has a native thermal template; neither governor has a DYR import binding.

## TGOV4 implementation evidence and limits

The Siemens 35.2 TGOV4 diagram is on printed page 413 (PDF page 423); the data
table is on printed pages 410–412. It describes the speed/load-reference path,
separate control-valve and intercept-valve demand/flow paths, HP/reheat/LP steam
stages, boiler pressure and fuel-delay controller, plus optional PLU and EVA
logic. The state table assigns 17 states, including the two optional PLU/EVA
rate integrators. Mode 0 disables those two modes, but it does not remove the
steam and boiler controls. An implementation must preserve valve counts and
characteristics, linked flow stages, operating-point initialization, and the
source's discrete close/timer logic before enabling import.

PSS/E PAGV2 §18.15.3 (printed pp. 265–266) gives the valve laws. For a valve
position `x`, the flow area is `K*(1-exp(-A*x))`; `K` and `A` are solved during
initialization from the source point at 80% flow. The position-demand curve is
`-ln((K-u)/K)/A`, where `u` is control signal. The source recommends linear
valves near the 0.8 position point and warns that nonlinear curves with a point
below 0.2 have small-position error. `KCAL` scales maximum total flow area to
maximum mechanical power. The native valve component implements both the
nonlinear laws and their linear (`0.8`) reduction; parameter points below the
manual's recommended `0.2` minimum remain rejected.

PAGV2 §18.15.2 explicitly permits neglecting the boiler pressure controller by
setting `KP=KI=0`; `CB` must remain positive, and drum pressure still responds
to main-steam-flow changes. This is a source-documented configuration for a
restricted first binding, not a reason to delete the drum-pressure state.

The native TGOV4 valve bank implements the source exponential valve-flow law
and inverse nonlinear demand law. Their independent curve coefficients are
solved from their respective 80% calibration points, with the linear `0.8`
case handled directly. Ordered demand offsets, individual T3/TIV tracking
servos, source opening/closing rates, and 0/1 position stops are represented.
The bank owns one state per valve and normalizes aggregate flow to unit output
at unit control signal. Focused tests check both calibrations, offset behavior,
flow normalization, servo limits, and equilibrium initialization. The bank
supports the source CV/IV count limits when configured accordingly.

The native TGOV4 steam-train component now implements the Siemens block-diagram
HP flow path (`KCAL × CV area × boiler pressure` through T4), bounded reheat
pressure tracking through T5, IV-area-gated LP flow through T6, and the K1/K2/
residual turbine-power recombination. Initial HP, reheat, LP, and mechanical
power values are derived from configured solved input areas and boiler pressure,
so the three state derivatives start at zero. Focused tests cover steady-state
initialization, path response, PRMAX limiting, zero-time algebraic reductions,
and invalid constants.

The native boiler component now includes the five listed controller/storage
memories: PI integral state, TFuel, TFD1, TFD2, and drum pressure. It cascades
the PI output through all three fuel lags, integrates fuel minus main-steam flow
through `1/Cb`, and feeds the pressure error from a pressure reference initialized
at the solved operating point. With `KP=KI=0`, the fuel path still leaves drum
pressure responsive to steam-flow imbalance as specified. The diagram shows a
the diagram sends drum pressure and the `Kb × main steam flow` product to a
subtractor, so the component uses `Pboiler = Pdrum - Kb * mSHP` and derives drum
pressure as `Pboiler + Kb * mSHP`. This reading follows the explicit Figure 18.11
signal polarity; a PSS/E trajectory comparison is still outstanding. The
`build_tgov4_thermal_train` host connects the compensated-speed CV path,
separate IV droop/offset path, valve banks, HP/reheat/LP steam dynamics and
boiler pressure. Optional PLU/EVA monitors now drive per-valve delay/fast-close/
hold/reopen logic. Focused initialization and runtime tests pass, but
source-driven operating-point calculation, complete DYR field mapping, mode 1,
and PSS/E trajectory comparison remain open.

## TGOV5 implementation evidence and limits

The Siemens 35.2 TGOV5 data table is on printed pages 414–415; the following
diagram is on printed page 416. The model has 17 listed states, boiler-pressure
and staged fuel/steam dynamics, and a linked-machine header. Its `KL`/`KMW`
selectors and coupled machine power routing must be represented explicitly; a
single-shaft TGOV1/TGOV3 substitution would discard source behavior.

The current work only closes source-layout parsing. Neither model is counted as
a reviewed import binding, and no simulation trajectory equivalence is claimed.

## TGOV4 continuation checkpoint — 2026-10-29

`InternationalStandardModel.TGOV4` now exposes the connected native thermal
chain through the standard template factory and dynamic editor. The default
builder is a composition harness using example starting values; it is not a
DYR record builder and must not imply that all source fields have been mapped.
The focused RMS test builds the catalogue entry and checks the 11-state mode-0
example's state residuals at initialization.

The DYR schema is available for 33.10 and 35.2 (3 ICONs, 52 CONs). Runtime
binding remains pending. The available boiler description defines `KP`, `KI`,
`TFuel`, `TFD1`, `TFD2`, `Cb`, and `Kb`, and says zero `KP` and `KI` disable
pressure control while drum pressure remains dynamic. Figure 18.11 shows the
`Kb × main steam flow` product subtracted from drum pressure, yielding
`Pboiler = Pdrum - Kb * mSHP`; the initialized drum pressure is therefore
`Pboiler + Kb * mSHP`. The implementation and focused test now use that diagram
polarity. This is equation-level diagram evidence, but a PSS/E trajectory
comparison remains outstanding.

The machine-to-governor operating point is also not closed. The connected
machine torque base, `KCAL` calibration, reheat `PRMAX`, and initial CV/IV split
must be reconciled against source initialization. Do not seed arbitrary valve
positions or assume IV fully open to claim a record-level equilibrium. The
current settings accept a solved operating point but do not derive it from the
linked generator.

### Next continuation tasks

1. Inspect all 52 CONs and three ICONs in both supplied model-library sheets;
   retain the profile 34/36 gates. Record units, ranges, and implementation
   status for every field.
2. Compare the diagram-derived `Kb` pressure drop against PSS/E initialized
   states and a small steam-flow disturbance; retain the source comparison as
   open evidence.
3. Compare relay-triggered close-start delays, fast closing, individual closed
   timers, and reopen paths against PSS/E, including repeated pickups and
   threshold dropout. Relay outputs now connect to the per-valve close/hold/
   reopen paths, but source trajectory validation remains open.
4. Derive the machine-linked CV/IV positions and governor references from
   machine mechanical power and source equations. Check low load, the PRMAX
   corner, non-unit KCAL, and infeasible bounds without arbitrary defaults.
5. Add 33.10 and 35.2 DYR conversion only after initialization and activated
   logic are reviewed. Reject unsupported selector combinations and keep their
   records visible in the conversion report.
6. Promote coverage only after focused equation/import tests, initialization
   residuals, and machine power-base mapping pass. Update
   `PSSE_FILE_FORMATS.md` and regenerate `MODEL_COVERAGE.csv`; state explicitly
   whether PSS/E trajectory equivalence was measured.

The 11-state catalogue test is specifically a one-CV, one-IV, mode-0 example.
The source Model Library lists 17 states: the two PLU/EVA washout memories are
the rate-integrator states. The native maximum composition also has 17 states
with four CVs, two IVs, three steam states, five boiler states, one governor
compensation memory, and the two washout memories. Native catalogue exposure
supports experiments but does not establish source import coverage. PLU timer,
relay latch, and per-valve close/reopen scheduling now have focused runtime
tests. Source trajectory validation, solved machine initialization, DYR
binding, and source equivalence remain open. Close-start delay and zero-position
detection use numeric/timestep approximations that need source comparison. The
six RMS solver/problem files are outside this work and must remain untouched.

### 2026-10-29 relay/filter implementation update

PAGV2 Figure 18.11 was rendered from the supplied 35.2 PDF and read at source
resolution. Its two filter blocks are washouts `Tr*s/(1+Tr*s)`, with separate
rate-filter memories for generator current (PLU) and electrical power (EVA).
The diagram also shows EVA unbalance as reheat pressure minus generator power,
and PLU unbalance as reheat pressure minus generator current. These monitor
states and signed outputs are now implemented in `build_tgov4_relay_monitors`
and can be connected to the thermal composite with `relay_settings`; generator
current remains a host input, while mechanical power and reheat pressure are
internal connections. Those washout memories are the two rate-integrator
states listed in the PSS/E state table. The PLU path now requires sustained rate
pickup, then rate plus unbalance, and holds its latch until unbalance falls
below threshold. EVA requires its rate and unbalance conjunction. Relay outputs
are connected to per-valve close/reopen scheduling (implemented in the later
checkpoint below).

A maximum-valve assembly using four CVs, two IVs, boiler, steam, and both relay
washout memories passes state and algebraic equilibrium residual checks with
17 states, matching the PSS/E state table. The native catalogue's default still
uses one CV, one IV and mode 0 (11 states). Focused TGOV4 and schema test counts
are recorded in `PROGRESS.md`; DYR binding and PSS/E trajectory comparison
remain pending.

### TGOV4 source-field closure matrix

| Source fields | Current native evidence | Still required before source binding |
| --- | --- | --- |
| `K`, `T1`, `T2`, `T3`, `UO`, `UC`, `KCAL`, `T4`, `K1`, `T5`, `K2`, `T6`, `PRMAX` | Speed path, rate-limited valve banks, steam bowl/reheat/crossover path | Record-to-settings mapper and solved valve positions from machine power |
| `KP`, `KI`, `TFUEL`, `TFD1`, `TFD2`, `KB`, `CB` | Five boiler memories; additive `Kb` pressure-drop diagram polarity | Verify pressure initialization and compare dynamics to PSS/E |
| `TIV`, `UOIV`, `UCIV`, `R`, `OFFSET` | Intercept valve bank and separate speed droop path | Record-to-settings mapper and solved intercept reference |
| `CV_POSITION_DEMAND`, `CV2_OFFSET`–`CV4_OFFSET`, `IV_POSITION_DEMAND`, `IV2_OFFSET`, `CV_VALVE`, `IV_VALVE` | Independent nonlinear demand/flow characteristics and ordered offsets in valve-bank settings | Map each source curve and offset to the active `NCV`/`NIV` bank entries |
| `TRPLU`, `TREVA` | Two washout states and signed rate outputs; current input plus internally connected power/reheat inputs | Map source fields and verify filter outputs against PSS/E |
| `PLU_RATE_LEVEL`, `TIMER`, `PLU_UNBALANCE_LEVEL`, `EVA_RATE_LEVEL`, `EVA_UNBALANCE_LEVEL` | Two washout rate states, sustained PLU timer and unbalance-reset latch, EVA rate/unbalance conjunction | Verify relay/valve transitions against PSS/E trajectory |
| `CV_CLOSE_START`, `CV_CLOSE_RATE`, `CV1_CLOSED_TIME`–`CV4_CLOSED_TIME`, `IV_CLOSE_START`, `IV_CLOSE_RATE`, `IV1_CLOSED_TIME`–`IV2_CLOSED_TIME` | Relay-triggered per-valve delay, fast close, closed-time hold, and return to governor demand | Compare event timing and internal statuses against PSS/E; close-start currently updates on accepted procedural steps and closed-position uses a numerical threshold |
| `MIN_LOAD_REFERENCE`, `LOAD_REFERENCE_RAMP_RATE` | Not represented | Implement the minimum reference and ramping behavior where the diagram/model logic requires it |
| `NCV`, `NIV`, `MODE` | Native valve-bank counts are bounded to four CV/two IV; modes 0/2/3 supported, mode 1 rejected | Implement user-controlled mode inputs and verify internal statuses against PSS/E |

The parser exposes three DYR ICONs and all 52 CONs for v33 and v35. The four
additional ICON entries marked `X` in the Model Library are internal PSS/E
status variables, not fields in the source record; reproduce them as runtime
relay state only after the mode logic is implemented.

PowerWorld's independent official TGOV4 diagram (archived as
`sources/powerworld_block_diagrams_15.pdf`, PDF page 174) confirms the PLU
unbalance sum is reheat pressure minus generator current. The monitor equation
was corrected accordingly. It also confirms both rate paths are washout filters
and the PLU path includes Timer → AND → LATCH, while EVA uses an AND gate and
joins the valve action through OR. PSS/E Model Library 35.2 separately lists
PLU and EVA washout memories are the two listed rate states in the Model Library.
Its state table also lists internal status and time variables, but the behavior
text and diagrams provide the timing transitions. Threshold conjunctions are
exposed as monitors only; they do not yet actuate valves.
