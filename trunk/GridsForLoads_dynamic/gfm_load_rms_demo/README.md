# Grid-Forming Load RMS Demonstration

## Project context

This demonstration system was created within Task T4.3 of the GridForLoads project. It provides a compact RMS-domain case for demonstrating how a controllable electrical load can provide grid-forming functionality and support an islanded electrical system.

The case is derived from the complete electromagnetic-transient GridForLoads model located in `trunk/GridsForLoads_dynamic/complete_GFL_model`. The complete EMT model is intended for detailed waveform-level validation, whereas this RMS version removes switching-frequency and instantaneous three-phase phenomena to obtain a substantially faster simulation suitable for interactive demonstrations and webinars.

## Demonstration objective

The main objective is to show that a grid-forming load can become the voltage and frequency-forming device of an island after the renewable energy source changes from grid-forming to grid-following operation.

The demonstration follows this sequence:

1. Begin from an already energised island supplied by a grid-forming renewable energy source.
2. Increase the demand of the grid-forming load using its original controlled demand ramp.
3. Transfer the renewable energy source from grid-forming to grid-following operation.
4. Apply a load-demand disturbance.
5. Show that the grid-forming load maintains the island voltage and frequency.
6. Synchronise the island with an external Thevenin-equivalent grid and close the grid breaker.

The RMS case intentionally does not reproduce the initial black-start and transformer-energisation sequence of the complete EMT benchmark. Those phenomena require instantaneous three-phase quantities and are outside the scope of this reduced demonstration.

## Electrical system

![Grid-forming load RMS demonstration network](RMS_system_GFM_webinar.png)

*Single-line diagram of the reduced RMS system. The external grid and its Thevenin impedance are on the left, followed by the synchronisation breaker. The RES, the grid-forming load and resistive load are connected to the energised island on the right.*

The system contains four buses:

- **External grid source:** connection point of the stiff external voltage source.
- **S0 breaker grid side:** node between the external-grid Thevenin impedance and the synchronisation breaker S0.
- **Island PCC:** common coupling point of the island, the renewable energy source and the synchronisation breaker.
- **GFM load and resistive load terminal:** terminal of the grid-forming and resistive load, connected to the island PCC through a feeder.

The principal components are:

- An external grid represented by the official ideal constant-voltage RMS source.
- The external-grid Thevenin impedance `0.01 + j0.10 pu`, modelled as a normal Line with the standard RMS line template, between the external grid source and the S0 breaker grid side.
- The synchronisation breaker S0, modelled as a Switch between the S0 breaker grid side and the island PCC. It is open at `t = 0`, so it is visible as an open breaker in the static diagram and power flow.
- An aggregated renewable energy source capable of grid-forming and grid-following operation.
- A grid-forming load with retained DC-link and outer grid-forming dynamics.
- A switchable constant-resistance disturbance connected in parallel at the grid-forming-load terminal.
- A short feeder between the island PCC and the grid-forming load.

The network base power is 4 MVA and the nominal frequency is 50 Hz. All four buses use a nominal voltage of 20 kV.

Because S0 is open in the static data, the initial power flow sees two islands: the external source with the Thevenin line, and the energised island. The island takes the RES as its angle reference through the default `PromotePv` island-reference policy. The exchange through the open breaker is zero, so this is the same operating point as the former single-branch representation. The island set-points (`vset` of the RES and `P`, `Q` of the grid-forming load) are the equilibrium of the dynamic controls, as explained under "Explicit initialization".

## RMS modelling approach

The models retain the control and electrical states that determine active power, reactive power, voltage, frequency, current limiting, synchronisation and control-mode transitions. The conversion changes the balanced EMT `abc` coordinates to a positive-sequence phasor network with internal peak-valued `dq` dynamics; it does not replace the GFM-load inner control chain by a static voltage-source equivalent.

The following EMT details are deliberately removed:

- Instantaneous phase-domain `abc` waveforms.
- Explicit `abc` to `dq` and `dq` to `abc` transformations.
- Semiconductor switching and carrier-frequency effects.
- Ideal-source delays associated with the EMT switching implementation.
- The inverse `dq` to `abc` voltage reconstruction and the explicit Clarke/Park phase transformations, because the RMS network and controller communicate directly through equivalent phasor/`dq` quantities.
- The 10 microsecond sampled voltage-command and DC-current delays. At the 0.25 ms RMS step, retaining them as one accepted-step delay would make them 25 times too large; the corresponding signals are therefore continuous in the RMS envelope.
- Transformer energisation, magnetic inrush and black-start transients.
- The diode-rectifier branch of the complete EMT benchmark.

This reduction preserves the system-level behaviour required by the demonstration while avoiding the computational cost of resolving every electrical cycle with a 10 microsecond EMT time step.

## Model files

### `gfm_load_rms_demo.py`

This is the main case script. It:

- Builds the physical network and all devices.
- Assigns the RMS dynamic models to their corresponding devices.
- Connects the external source `Vm`/`Va` measurements to the grid-forming-load
  PLL and connects the load synchroniser to the grid breaker.
- Creates the event sequence.
- Defines the initial power-flow and RMS simulation options.
- Saves the assembled system as `gfm_load_rms_demo.veragrid`.
- Runs the power flow and RMS simulation when executed directly.
- Exports the principal signals and demonstration plots.
- Reports the total execution time.

The RMS simulation is configured for eight seconds using the DAE Backward Euler integration method and a fixed 0.25 ms time step. This gives four samples per 1 ms GFM-load current-control time constant while remaining 25 times larger than the 10 microsecond EMT step. The sequence is designed to leave a post-connection interval after the synchronism-qualified breaker closes.

### `models/gfm_load.py`

This file contains the RMS-envelope representation of the grid-forming load. It includes:

- Two separate `R=0.02 pu`, `X=0.20 pu` RL sections represented by one balanced common-current `dq` state pair. The converter-side and grid-side section currents are reconstructed algebraically.
- The internal controller measurement node and the active 1 MOhm branch across the converter-side RL section. Its differential current is constrained to its exact rotating-frame fast manifold: the eliminated approximately `0.087 us` mode lies far above the bandwidth of the `0.25 ms` RMS simulation, while its fundamental-frequency current and losses remain represented.
- The original dynamic virtual admittance, expressed by its exact minimal two-state coupled `dq` realization.
- The original circular current limiter with its physical axis priority and current limit.
- The original two-state current PI, voltage feed-forward and rotating-frame cross-coupling compensation.
- The DC-link capacitor and its voltage state.
- The controlled DC load and its demand ramp.
- The Load-Altering Grid-Forming Mechanism (LAGFM).
- The internal frequency and phase dynamics.
- A terminal synchronous-reference-frame phase-locked loop.
- An external-grid synchronous-reference-frame PLL inside the complete GFM-load
  hierarchy. Its explicit `grid_pll_vm` and `grid_pll_va` inputs are connected to the
  external source bus, so it remains independent of the load-terminal PLL while
  the breaker is open.
- The external-grid synchroniser. As in the source Simulink model, it compares the internal external-grid PLL against the GFM-load terminal-voltage PLL before issuing the breaker-close command. The internal LAGFM angle is not used as the breaker-side phase measurement.
- Terminal active and reactive power calculations.

The plant impedances, virtual-admittance coefficients, limiter, PI gains, DC-energy controller, LAGFM gains, signs, limits and power-base conversions are retained from the validated EMT model. Balanced `abc` electrical states are transformed to their corresponding `dq` states and the redundant transfer-function realization is reduced without changing its input-output dynamics. The model starts from an energised low-demand operating condition instead of reproducing the EMT black-start sequence.

The effective benchmark settings are used rather than the generic template defaults: the GFM-load virtual admittance is `0.04+j0.40 pu` and the peak-current limit is `0.5*1.1*sqrt(2) pu` on the 4 MVA system base. These are the same overrides applied by the complete EMT case scripts.

The EMT black-start sequence only raises the DC-load command, so its original one-way ramp limiter is retained without modification. The temporary disturbance is applied electrically by connecting a separate parallel resistor; it does not alter the GFM load's internal DC-process command.

### `models/res_converter.py`

This file contains the RMS-envelope model of the aggregated renewable energy source. It includes:

- A fundamental-frequency `dq` electrical plant using the series-equivalent EMT resistance and inductance.
- A synchronous-reference-frame PLL.
- The internal grid-forming oscillator.
- The grid-forming virtual admittance.
- The original transition logic between primitive grid-forming and grid-following operation.
- The original slew-limited mode transfer.
- The current-reference limiter.
- The converter current PI controller.
- Terminal active and reactive power calculations.

At the beginning of the demonstration, the renewable energy source operates in primitive grid-forming mode and establishes the initial island voltage and frequency. During the event sequence, it transfers to grid-following mode so that the grid-forming load becomes responsible for forming the island.

### Explicit initialization

Every dynamic state of the RES and of the GFM load (21 states in the assembled case) has an explicit `init_eqs` entry; none is left for the consistent Newton initialization to solve. The entries are the steady state of each block written from the power-flow result: the plant currents from the terminal `P`, `Q` and voltage, the midpoint voltage from the series drop `(R + j w L) i`, the virtual-admittance current references from `Y_va (v_ref - v_mid)`, the limiter states equal to their unsaturated inputs, the PI integrators from the converter voltage that the plant needs, and the oscillator and LAGFM angles from the internal voltage behind the plant and virtual-admittance impedances. The former RES seeds (zero current reference, `xi_d = sqrt(2)`, `xi_q = 0`) were not the operating point of a RES that supplies the island load from `t = 0` and produced a false 50 Hz `dq` transient of about 0.3 s; they have been replaced by these expressions, not removed.

Every `init_eqs` entry uses only variables of its own block. Two initial values depend on another block: the frame angle of the oscillator and of the LAGFM controller, and the converter voltage of the current controllers, which both follow from the plant impedance. Each plant therefore publishes them as outputs (`th0`, `ed0`, `eq0`) and the receiving blocks read them through inputs of the same name that appear only in their initialization equations; no control equation reads them. The frame angle also depends on the virtual-admittance reference and impedance, so each plant keeps a copy of those four values (`ini_vdr`, `ini_vqr`, `ini_r`, `ini_x`), which the assembly functions take from the virtual-admittance block. This is what allows the devices to be assembled block by block in the GUI: an initialization equation that referenced a variable of another block was lost when the blocks were imported one by one, and the RMS initialization then stopped with an unresolved-variable error.

The consistent Newton initialization holds every explicitly initialized state fixed and only re-solves the algebraic variables. The start is therefore flat only when the power-flow operating point is itself an equilibrium of the controls, whose references are fixed (`sqrt(2)` voltage references, `0.1 pu` DC demand). `gfm_load_rms_demo.py` sets that point in the static data: `vset = 0.9989792068037 pu` at the Island PCC and `P = 0.1004068780774 pu`, `Q = -0.0083838002198 pu` for the grid-forming load (the RES injects the same `P`, because the feeder is lossless; the load `Q` is negative because the load converter injects reactive power at this point), with a power-flow tolerance of `1e-12`. These numbers are the equilibrium of the unchanged control laws; they have to be recomputed (run the case without events until it settles and read the island voltage and the GFM-load `P`, `Q`) whenever a reference, a gain that affects the steady state or an impedance changes. With them the island voltage at `t = 0` is within `1e-7 pu` of its settled value and both PLLs start locked at exactly 50 Hz.

Only initial values change: the control equations, gains, limits and the GFM-to-GFL transition are untouched. The island now starts on the power-flow angle reference, which rotates all island angles by a constant `+0.0304 rad` (`1.74 deg`) with respect to the earlier Newton-solved start. The island has no absolute angle reference, so powers, voltages and frequencies are identical up to the synchronisation (differences below `1e-4 pu` and `5e-3 Hz` up to 6 s); the synchroniser simply meets its phase criterion 26 ms earlier, and the closure transient and the final operating point are the same.

All converter-frame quantities in this RMS demo use a voltage-aligned `dq`
convention: `vd` is the in-phase voltage component and `vq` is the quadrature
component driven to zero by the PLL. Consequently, `id` carries active current
at alignment and `iq` carries reactive current with the model's stated sign
convention. This is a coordinate relabelling of the source EMT controller; it
does not change its physical equations, gains, limits or power response.

### Reactive-power sign of the converter plants

Both plants project a network phasor on the control frame as `d = sqrt(2) Vm cos(va - theta)` and `q = sqrt(2) Vm sin(theta - va)`, so the phasor seen from the frame is `d - j q`. Their reactor equations, `L did/dt = ed - vd - R id - w L iq` and `L diq/dt = eq - vq - R iq + w L id`, are exactly `L dI/dt = E - V - (R + j w L) I` for the phasors `V = vd - j vq` and `I = id - j iq`. The complex power injected at the terminal is therefore `S = V conj(I) / 2`, that is `P = (vd id + vq iq) / 2` and `Q = (vd iq - vq id) / 2`.

Earlier versions of both plants reported `Q = (vq id - vd iq) / 2` to the network, the opposite sign. This output is not an input of any control block: it only goes to the network reactive-power balance and to the initialization. Seen from the network, the wrong sign turned the converter reactors and the virtual impedances into capacitive elements. In the island both converters carried the same error and it largely cancelled, so the islanded part of the sequence looked normal. Once the breaker connected the island to the external grid, whose line is represented with the correct sign, the mismatch became visible: the closure rang at about 46.5 Hz for 0.3 to 0.5 s, the RES PLL swung to 49.29 Hz, the island settled above the source voltage (1.0044 pu) while the source absorbed reactive power (`-0.043 pu`), and a slower breaker ramp made the transient worse or made the Newton solve fail.

With the physical sign the control laws, gains, limits and the GFM-to-GFL transition are unchanged; only the reactive-power equation of each plant and the initial values derived from it change. The islanded sequence is practically the same (frequencies within 0.006 Hz, active power and DC-link voltage within 0.001 pu, island voltage under load 0.973 pu instead of 0.976 pu), every reactive-power trace changes sign, and the grid-connected end state is the physical one: the PCC settles at 0.9969 pu, below the 1 pu source, and the source injects `+0.032 pu` of reactive power into the island.

### `models/external_grid.py`

This file contains the official constant external voltage source and the S0 synchronisation-breaker switch. The source fixes its voltage magnitude and angle in the 50 Hz synchronous frame. The external-grid Thevenin impedance is not defined here: it is a normal Line using VeraGrid's standard RMS line template, assigned in `gfm_load_rms_demo.py`.

The breaker is a `SwitchDevice` hierarchy split into the GridForLoads-specific `RMS breaker switch`, which owns the two-terminal electrical equations, and VeraGrid's official Basic `gradlim_const`, which converts the qualified close command into the switch engagement `e`. It exposes active and reactive power at both terminals, in the standard line output order `Pf, Qf, Pt, Qt`. The external-grid measurement PLL is defined inside the complete GFM-load hierarchy, not inside the generator model.

Its close command is driven by the synchronism-qualified breaker output of the grid-forming-load synchroniser. Consequently, requesting synchronisation does not force an immediate closure: the breaker closes only after the external-grid and GFM-load terminal PLL phase and frequency differences satisfy the synchronization conditions for the configured qualification time.

After qualification, the engagement increases from 0 to 1 over 50 ms. This is a numerical continuation of the RMS topology change: the current VeraGrid RMS event path does not perform a separate network-consistency initialization when an internally qualified procedural command changes a branch. The continuation lets each accepted network solution seed the next Newton solve. It does not represent breaker arcing or electromagnetic switching dynamics, and it does not alter the synchronism criterion. The CSV exposes the engagement as `breaker_electrical_engagement`.

The switch is purely resistive. Its current `I` obeys `(1 - e) I = (e gc + (1 - e) g0)(Vf - Vt)`, where `gc = 10 pu` is the closing-conductance reference `brk_g_close` and `g0 = 1e-8 pu` is the open-state snubber conductance `brk_g_open`:

- Open (`e = 0`): only the `1e-8 pu` snubber conductance conducts.
- Closed (`e = 1`): the switch is ideal (`Vf = Vt`) and its current is set by the network. This is a finite, well-conditioned constraint, not a very large artificial admittance.
- During the 50 ms continuation the switch is a series resistance `(1 - e) / (e gc)` that decays to zero, like a pre-insertion resistor. It limits the closing current and damps the exchange between the island and the external grid while they merge.

The switch is independent of the Thevenin line: none of its parameters has to follow the line impedance. An earlier version referenced the continuation to the line admittance, which made the partially engaged switch an inductive impedance `z (1 - e) / e`. In this RMS formulation a quasi-static reactance is an undamped rotation for the retained converter `dq` current states, so the closure rang at about 47 Hz for 0.3 s and the PLL frequencies showed excursions down to 48.77 Hz. The resistive switch removed that excursion and roughly halved the grid power swings without changing the pre-closure trajectory or the closure instant. Together with the physical reactive-power sign of the converter plants (see the section above) and the 50 ms ramp, the closure now stays within 49.90-50.03 Hz (RES PLL) and 49.99-50.09 Hz (GFM load) and the RES PLL is back within 0.02 Hz of 50 Hz about 55 ms after the engagement starts (6.0415 s in the reference run). The remaining excursion is the response to the voltage difference across the open breaker at the closing instant, about 0.027 pu: the island runs at 0.973 pu against the 1 pu source, because the synchroniser matches phase and frequency but not voltage magnitude, and the PCC leads the source by 0.39 degrees, because the synchroniser measures the phase at the GFM-load terminal, behind the feeder, and qualifies the closure with -0.23 degrees there. The PLL frequency is the derivative of the measured angle, about 0.55 Hz per degree of angle step, so a small phasor step is already visible.

The 50 ms ramp and `gc = 10 pu` are a tested combination: the first 0.25 ms step leaves about 20 pu of switch resistance, and in the tests a first engagement step that left 1 pu or less made the RMS Newton solve fail. The partially engaged switch is a pre-insertion resistance, so a slower ramp merges the two networks more gently. With a 10 ms, 20 ms and 50 ms ramp the RES PLL stayed within 49.67-50.14 Hz, 49.79-50.10 Hz and 49.90-50.03 Hz, and the GFM-load frequency within 49.93-50.17 Hz, 49.97-50.13 Hz and 49.99-50.09 Hz. An earlier statement that slower ramps were worse or failed was a consequence of the inverted reactive-power sign of the converter plants, not a property of the switch.

The external source is an ideal constant phasor rather than GENCLS: there are no rotor, inertia or additional machine-reactance states. Together with the `0.01 + j0.10 pu` Thevenin line it is exactly the intended Thevenin source at fundamental frequency.

### `models/common.py`

This file contains only functionality shared by the RES and grid-forming-load device models:

- The RMS synchronous-reference-frame PLL implementation shared by the RES,
  the GFM-load terminal measurement and the GFM load's external-grid measurement.
- The typed symbolic connection helper used to connect child-model ports while preserving stable Dynamic Model Editor labels.

## Event sequence

All event times are measured from the beginning of the eight-second RMS simulation.

The **Target variable** entries below are the exact case-sensitive symbolic
names shown by the RMS event editor.

| Time | Device or automatic action | Target variable (exact name) | Value | Purpose |
|---:|---|---|---:|---|
| `0.00 s` | Energised island initial condition | — | — | The RES starts in grid-forming mode and supplies the island. The external-grid breaker is open. |
| `0.50 s` | Grid-forming load | `power_command_dc` | `1.0` | Starts the demand increase. The original DC-load controller applies its internal ramp rather than an instantaneous power jump. |
| `2.00 s` | Aggregated RES | `res_tr_cg` | `0.0` | Changes the primitive-GFM command from 1 to 0 and starts the internal 2 pu/s slew limiter. Do not apply the event to the resulting weight `res_tr_kg`. |
| `2.00 s` | Aggregated RES | `res_tr_cl` | `1.0` | Changes the GFL command from 0 to 1 and starts the complementary internal 2 pu/s slew limiter. Do not apply the event to the resulting weight `res_tr_kl`. |
| `3.00 s` to `3.10 s` | Parallel resistive disturbance | `P0` | `-0.025 pu` (100 ms ramp) | Adds a 0.025 pu constant-impedance demand on the 4 MVA system base at 1 pu voltage. This is equivalent to 40 pu or 4 kOhm on the 20 kV, 4 MVA base, and its actual power follows `0.025*Vm^2`. The event uses the `Ramp` transition type with `end_time = 3.10 s`. |
| `3.40 s` to `3.50 s` | Parallel resistive disturbance | `P0` | `0.0` (100 ms ramp) | Removes the electrical disturbance while leaving the GFM load's internal controlled DC demand unchanged. The event uses the `Ramp` transition type with `end_time = 3.50 s`. |
| `4.00 s` | Grid-forming load | `sync_start_command_sy` | `1.0` | Starts the external-grid synchronisation process. |
| Automatically after qualification | Synchronisation logic | — | — | The breaker-close output latches only after the external-grid and GFM-load terminal PLL phase and frequency differences have remained within tolerance for 0.5 s. Do not create a separate timed event for this closure. |
| Breaker closure to `8.00 s` | Grid-connected settling | — | — | Demonstrates stable active/reactive power, voltage, frequency and DC-link behaviour after reconnection. |

## Expected interpretation and validation procedure

Because the inner-control and Thevenin revisions change the saved symbolic
system, previously generated result files are not validation evidence for this
version. A new complete run should be checked against the following expected
system-level behaviour:

- During the initial demand ramp, the RES supplies the island while voltage and frequency remain controlled.
- Between 2.00 and 2.50 s, the RES transfers smoothly from grid-forming to grid-following control and the GFM load assumes responsibility for the island voltage and frequency. A small temporary depression and recovery in reactive power and voltage is expected during this interval: the two control contributions are slew-weighted while the RES control reference moves from its internal GFM oscillator frame to its PLL frame. The response is bounded and settles after the handover; it is not an unstable mode.
- At 3.00 s, the parallel resistor adds an external active-power demand proportional to the squared terminal voltage. The RES/GFM-load power balance, voltage and frequency react to a real network disturbance while the GFM load's internal DC-process command remains fixed. The disturbance is removed from 3.40 s.
- The resistor is connected and disconnected as a 100 ms ramp of its conductance, not as a one-step change. The island has no shunt element, so every node voltage is tied to the converter inductor-current states: a one-step change of the resistor current forces `L dI/dt` through the reactors within one 0.25 ms step and produces a single-sample voltage spike (a dip of about 0.06 pu on connection and an overshoot of about 0.06 pu on disconnection in the tests). The complete EMT model shows the same dip as a sub-millisecond `L/R` transient, which the RMS envelope cannot resolve. The ramp length is chosen for the frequency response. After the RES handover the island has a damped mode of about 10 Hz (period 97 ms, each half cycle about 2.7 times smaller than the previous one) between the RES PLL in GFL operation and the GFM load. A change much faster than that period excites it fully: with a 5 ms ramp the RES PLL swung to 49.71 Hz after the connection and to 50.18 Hz after the disconnection, an overshoot of 0.18 Hz around the 49.895 Hz at which the GFM-load frequency settles while the resistor is connected, and the PCC voltage moved within 0.965-0.986 pu. A ramp of one period of the mode excites it very little: with the 100 ms ramp the RES PLL stays within 49.857-50.041 Hz (overshoot of 0.04 Hz), the GFM-load frequency within 49.880-50.016 Hz, the PCC voltage within 0.972-0.979 pu and the DC-link voltage within 0.977-1.002 pu. In the tests a 50 ms ramp left an overshoot of 0.12 Hz and a 200 ms ramp 0.02 Hz. The steady values with the resistor connected are the same for every ramp length. The controls, their gains and the mode itself are not altered: the disturbance is only applied more gently, so this sequence no longer shows the step response of the island. The EMT cases switch their resistor with a breaker, which is a step: the simplified EMT case (resistor of about 10 % of the load) shows the RES PLL between 49.44 Hz and 50.92 Hz after the connection.
- From 4.00 s, the synchroniser reduces the external-grid/GFM-load phase and frequency errors. Once both errors remain within tolerance for 0.5 s, the close command latches and the breaker remains closed.
- After connection, the intended response has bounded active/reactive power exchange and settles toward the stiff-grid frequency. The exact closure time and final numerical values must be checked in the results generated after the parallel-resistor modification.

The new `gfm_load_va_limiter_current_controller_plant.png` figure and the
corresponding CSV columns expose every boundary of the restored GFM-load inner
chain. They should be used to compare virtual-admittance references, limiter
outputs, measured currents and PI voltage commands against cycle-averaged EMT
`dq` signals before declaring the RMS conversion validated. The RMS case is not
a validation of switching harmonics, phase-domain waveforms, breaker
electromagnetic transients, transformer inrush or rectifier behaviour. Those
phenomena remain within the scope of the complete EMT benchmark.

## Expected outputs

After a successful execution, the case directory contains:

- `gfm_load_rms_demo.veragrid`: the complete network, RMS models and event sequence saved for inspection in VeraGrid.
- `results/signals.csv`: extended active/reactive power, parallel-resistor demand, total-load demand, frequency, voltage, dq, control-mode, DC-link, phase-error and breaker signals.
- `results/power_frequency_ac_dc_voltage_overview.png`: compact overview of power sharing, frequency, AC voltages and DC-link voltage.
- `results/full_sequence_power_frequency_voltage_current.png`: six-panel `P/f`, `Q/vdq` and `id/iq` view of the complete event sequence.
- `results/startup_res_handover_power_frequency_voltage_current.png`: detailed view of startup and the RES control handover.
- `results/parallel_resistor_disturbance_power_frequency_voltage_current.png`: detailed view of the temporary parallel-resistor disturbance.
- `results/control_handover_detail.png`: RES GFM/GFL weights, power, frequency and voltage during the mode transfer.
- `results/gfm_load_dc_energy_response.png`: DC demand, GFM-load consumption, parallel-resistor demand, total AC demand, DC-link voltage and LAGFM frequency response.
- `results/grid_synchronization_phase_frequency_breaker_power.png`: phase error, GFM-load frequency, breaker state and grid power exchange during grid synchronisation.
- `results/gfm_load_va_limiter_current_controller_plant.png`: direct diagnostic view of virtual-admittance references, limited references, measured currents, PI voltage commands and internal/terminal voltages.

The principal quantities of interest are:

- RES active power and frequency.
- Grid-forming-load active power and internal frequency.
- External-grid active power after synchronisation.
- Island-PCC voltage magnitude.
- Grid-forming-load DC-link voltage.
- Grid-to-island phase-angle error.
- Synchronisation-breaker status.

## Intended use

This reduced case is intended for live demonstrations, controller-level analysis and rapid verification of the GridForLoads grid-forming-load concept. It complements rather than replaces the complete EMT benchmark. Detailed phase-domain waveform comparisons, breaker transients, transformer inrush and nonlinear rectifier behaviour must continue to be studied with the full EMT model.

## Practical usage guide

For normal use, run `gfm_load_rms_demo.py` from the configured VeraGrid Python environment or from the project IDE. This is the only file that needs to be executed: it builds the network, attaches the RMS dynamic models, creates the event sequence, runs the power flow and RMS simulation, saves the assembled case and generates the result files.

The files under `models/` are model definitions and should not be executed directly:

- `models/gfm_load.py` defines the grid-forming load.
- `models/res_converter.py` defines the hybrid GFM/GFL RES converter.
- `models/external_grid.py` defines the official ideal source and the S0
  breaker switch; the Thevenin impedance is a standard Line and the
  source-measurement PLL belongs to `models/gfm_load.py`.
- `models/common.py` contains shared symbolic connections and PLL functionality.

After a successful run, inspect:

1. `gfm_load_rms_demo.veragrid` to open the complete saved network and its dynamic models in VeraGrid.
2. `results/signals.csv` for the exported numerical signals.
3. `results/full_sequence_power_frequency_voltage_current.png` for the complete event sequence.
4. `results/control_handover_detail.png` for the RES GFM-to-GFL transfer.
5. `results/gfm_load_dc_energy_response.png` for the demand disturbance and GFM-load energy response.
6. `results/grid_synchronization_phase_frequency_breaker_power.png` for synchronisation, breaker closure and post-connection behaviour.
7. `results/gfm_load_va_limiter_current_controller_plant.png` for the restored virtual-admittance, current-limiter, current-PI and two-section plant chain.

The expected workflow is therefore: run `gfm_load_rms_demo.py`, confirm that the simulation converged and reached 8.0 s, inspect the generated plots, and then open `gfm_load_rms_demo.veragrid` when the network or the GUI-friendly model hierarchy needs to be examined interactively.

If a run stops before 8.0 s, its CSV and plots are partial results and should not be interpreted as a completed demonstration. The warning concerning an unavailable or outdated optional GSLV installation does not by itself mean that the RMS simulation failed; the convergence message and final retained time determine whether the run completed.

For construction from the GUI, use
`vgblock_exports_rms/README.md`. It identifies every official-library model and
every exported device/component archive, and gives the complete port-to-port
wiring tables needed to rebuild the RES and GFM load from their smaller
blocks. For the parallel disturbance, select `Devices → Loads → Constant
impedance load` from the RMS Dynamic Library. The neighbouring `Load` entry is
constant power and is not equivalent to the required `P,Q proportional to
Vm^2` law.
