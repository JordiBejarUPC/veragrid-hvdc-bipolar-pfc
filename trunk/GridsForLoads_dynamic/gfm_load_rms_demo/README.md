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

Because S0 is open in the static data, the initial power flow sees two islands: the external source with the Thevenin line, and the energised island. The island takes the RES as its angle reference through the default `PromotePv` island-reference policy. The exchange through the open breaker is zero, so this is the same operating point as the former single-branch representation.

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

All converter-frame quantities in this RMS demo use a voltage-aligned `dq`
convention: `vd` is the in-phase voltage component and `vq` is the quadrature
component driven to zero by the PLL. Consequently, `id` carries active current
at alignment and `iq` carries reactive current with the model's stated sign
convention. This is a coordinate relabelling of the source EMT controller; it
does not change its physical equations, gains, limits or power response.

### `models/external_grid.py`

This file contains the official constant external voltage source and the S0 synchronisation-breaker switch. The source fixes its voltage magnitude and angle in the 50 Hz synchronous frame. The external-grid Thevenin impedance is not defined here: it is a normal Line using VeraGrid's standard RMS line template, assigned in `gfm_load_rms_demo.py`.

The breaker is a `SwitchDevice` hierarchy split into the GridForLoads-specific `RMS breaker switch`, which owns the two-terminal electrical equations, and VeraGrid's official Basic `gradlim_const`, which converts the qualified close command into the switch engagement `e`. It exposes active and reactive power at both terminals, in the standard line output order `Pf, Qf, Pt, Qt`. The external-grid measurement PLL is defined inside the complete GFM-load hierarchy, not inside the generator model.

Its close command is driven by the synchronism-qualified breaker output of the grid-forming-load synchroniser. Consequently, requesting synchronisation does not force an immediate closure: the breaker closes only after the external-grid and GFM-load terminal PLL phase and frequency differences satisfy the synchronization conditions for the configured qualification time.

After qualification, the engagement increases from 0 to 1 over 10 ms. This is a numerical continuation of the RMS topology change: the current VeraGrid RMS event path does not perform a separate network-consistency initialization when an internally qualified procedural command changes a branch. The continuation lets each accepted network solution seed the next Newton solve. It does not represent breaker arcing or electromagnetic switching dynamics, and it does not alter the synchronism criterion. The CSV exposes the engagement as `breaker_electrical_engagement`.

The switch current `I` obeys `(1 - e)(y - g0) I = (e y + (1 - e) g0) y (Vf - Vt)`, where `y` is the admittance of the series Thevenin line and `g0 = 1e-8 pu` is the open-state snubber conductance:

- Open (`e = 0`): only the `1e-8 pu` snubber conductance conducts.
- Closed (`e = 1`): the switch is ideal (`Vf = Vt`) and its current is set by the network. This is a finite, well-conditioned constraint, not a very large artificial admittance.
- During the 10 ms continuation, eliminating the S0 breaker grid-side bus gives exactly `I = (e y + (1 - e) g0)(Vsource - Vpcc)`. Line plus switch therefore reproduce the engaged-branch law of the former single switched Thevenin branch, and the closing dynamics are unchanged.

The switch parameters `brk_g_series` and `brk_b_series` are the closing-continuation reference and must equal the Thevenin line admittance (`0.990099` and `-9.90099 pu` for `0.01 + j0.10 pu`). The case script and the vgblock export both derive them from the same line resistance and reactance.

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
| `3.00 s` | Parallel resistive disturbance | `P0` | `-0.025 pu` | Adds a 0.025 pu constant-impedance demand on the 4 MVA system base at 1 pu voltage. This is equivalent to 40 pu or 4 kOhm on the 20 kV, 4 MVA base, and its actual power follows `0.025*Vm^2`. |
| `3.40 s` | Parallel resistive disturbance | `P0` | `0.0` | Removes the electrical disturbance while leaving the GFM load's internal controlled DC demand unchanged. |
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
- At 3.00 s, the parallel resistor adds an external active-power demand proportional to the squared terminal voltage. The RES/GFM-load power balance, voltage and frequency react to a real network disturbance while the GFM load's internal DC-process command remains fixed. The disturbance is removed at 3.40 s.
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
