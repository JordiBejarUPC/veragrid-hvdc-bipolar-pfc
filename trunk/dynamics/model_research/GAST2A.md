# GAST2A source review and implementation handoff

## Source contract

PSS/E 33.10 and 35.2 provide the same direct record: 31 ordered CONs and no
ICONs. The parser schemas and a native RMS template are present; the record is
not yet connected to an import binding. PSS/E 35.2 Model Library §7.7 lists 13
states:

1. Speed governor
2. Valve positioner
3. Fuel system
4. Radiation shield
5. Thermocouple
6. Temperature control
7. Turbine dynamics
8–9. Combustor delay
10–11. Turbine/exhaust delay
12–13. Fuel-controller delay

The 31 constants, in record order, are `W, X, Y, Z, ETD, TCD, TRATE, T,
MAX, MIN, ECR, K3, A, B, C, TAUF, KF, K5, K4, T3, T4, TAUT, T5, AF1,
BF1, AF2, BF2, CF2, TR, K6, TC`. `Z=1` selects droop and `Z=0` is
isochronous. TRATE is in MW; governor limits and turbine output are on the
turbine rating. PSS/E 35.2 Model Library §7.7, printed pages 315–316, is the
authoritative field and state contract.

## Equation evidence

The archived PowerWorld Block Diagrams 17, PDF page 136, reproduces the GAST2A
diagram and its two turbine functions. It shows:

- Speed governor: `W (s X + 1) / (s Y + Z)`, with MAX/MIN bounds.
- Valve positioner: `A / (C + s B)`; fuel system: `1 / (1 + s TAUF)`.
- Fuel feedback subtracts `KF * Wf`; `K6` adds the minimum-fuel flow.
- Temperature path: `(1 + s T5) / (s TAUT)`, thermocouple
  `1 / (1 + s T4)`, radiation shield `K4 + K5 / (1 + s T3)`.
- Fuel control, combustor and turbine exhaust include `T`, `ECR`, and `ETD`
  delay blocks; turbine dynamics use `1 / (1 + s TCD)`.
- `f1 = TR - AF1 * (1 - wf1) - BF1 * speed` and
  `f2 = AF2 - BF2 * wf2 - CF2 * speed`.
- Temperature control takes over the low-value speed-control gate when the
  exhaust-temperature error changes from positive to negative; the diagram
  footnote specifies a handover to the speed-governor output on the reverse
  crossing.

IEEE PES-TR1 §3.1.2.2 describes GAST2A as a legacy proportional-governor model
for GE Mark II/IV controls and does not supply its detailed equations. The
Siemens parameter/state tables and the archived independent diagram are
therefore required together; this model must not be aliased to GAST or GGOV1.

## Current native realization and remaining gates

The native `build_gast2a_template` realizes the listed governor, positioner,
fuel system, radiation shield, thermocouple, temperature-control integrator,
turbine dynamics, and paired states for the three delay blocks. Its default
construction point passes zero state/algebraic residual checks and its speed
reference has the expected opening sign. GAST2A is registered in the RMS
template factory and dynamic editor.

The catalogue default approximates each delay with two cascaded lags. The DYR
binding instead selects the transport delays shown in the independent diagrams:
fuel-controller, combustor and exhaust signal history, with exhaust delayed
after the temperature function. Runtime uses the most recent accepted sample at
or before the requested delayed time without interpolation, so accuracy depends
on integration step size. Negative delays are rejected. Connected tests exercise
all three paths, but their network has pre-event drift. The temperature-control
crossing/handover rule also needs source-event validation.

1. Derive the solved reference and initial temperature/fuel states from machine
   shaft power, TRATE, and source turbine equations; verify zero residuals over
   feasible and limit-active operating points.
2. Connect the controller to a field-dynamic machine using the turbine-rating
   to system-base conversion. Reject nonpositive TRATE and unsupported Z values.
3. Validate the delay and temperature-handover behavior against PSS/E or a
   source-equivalent reference; add machine-host integration tests.
   Revisions 33.10 and 35.2 are bound only for the restricted temperature
   equilibrium described in the import coverage report.

No PSS/E trajectory equivalence is claimed. See `SOURCES.md` for archived
primary manuals and the independent PowerWorld diagram.
