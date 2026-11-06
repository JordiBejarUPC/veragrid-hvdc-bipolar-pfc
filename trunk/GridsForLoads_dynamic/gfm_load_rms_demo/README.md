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

![Grid-forming load RMS demonstration network](RMS_system_GFL_webinar.png)

*Single-line diagram of the reduced RMS system. The external grid and its Thevenin impedance are on the left, followed by the synchronisation breaker. The RES and the grid-forming load are connected to the energised island on the right.*

The system contains three buses:

- **External grid source:** connection point of the stiff external voltage source.
- **Island PCC:** common coupling point of the island, the renewable energy source and the synchronisation breaker.
- **GFM load terminal:** terminal of the grid-forming load, connected to the island PCC through a feeder.

The principal components are:

- An external grid represented by a stiff classical source.
- A switched Thevenin branch between the external grid and the island PCC, combining the ideal synchronisation breaker with the external-grid series impedance.
- An aggregated renewable energy source capable of grid-forming and grid-following operation.
- A grid-forming load with retained DC-link and outer grid-forming dynamics.
- A short feeder between the island PCC and the grid-forming load.

The network base power is 4 MVA and the nominal frequency is 50 Hz. All three buses use a nominal voltage of 20 kV.

## RMS modelling approach

The models retain the slow and medium-frequency dynamics that determine active power, reactive power, voltage, frequency, synchronisation and control-mode transitions. Fast converter inner loops are represented by their fundamental-frequency RMS equivalent.

The following EMT details are deliberately removed:

- Instantaneous phase-domain `abc` waveforms.
- Explicit `abc` to `dq` and `dq` to `abc` transformations.
- Semiconductor switching and carrier-frequency effects.
- Ideal-source delays associated with the EMT switching implementation.
- Virtual-admittance, current-limiter and current-PI transients inside the GFM load. Their closed-loop RMS equivalent is the controlled fundamental voltage behind the combined converter impedance; the demonstration remains below the EMT current limit.
- Transformer energisation, magnetic inrush and black-start transients.
- The resistive disturbance load and diode-rectifier branch of the complete EMT benchmark.

This reduction preserves the system-level behaviour required by the demonstration while avoiding the computational cost of resolving every electrical cycle with a 10 microsecond EMT time step.

## Model files

### `gfm_load_rms_demo.py`

This is the main case script. It:

- Builds the physical network and all devices.
- Assigns the RMS dynamic models to their corresponding devices.
- Connects the grid-forming-load synchroniser to the grid breaker.
- Creates the event sequence.
- Defines the initial power-flow and RMS simulation options.
- Saves the assembled system as `gfm_load_rms_demo.veragrid`.
- Runs the power flow and RMS simulation when executed directly.
- Exports the principal signals and demonstration plots.
- Reports the total execution time.

The RMS simulation is configured for eight seconds using the DAE Backward Euler integration method and a fixed 0.5 ms time step. This includes almost 1.9 s of post-connection settling after the breaker closes in the reference result.

### `models/gfm_load.py`

This file contains the RMS-envelope representation of the grid-forming load. It includes:

- A controlled fundamental-frequency voltage source behind the exact series-equivalent converter and grid-side impedance.
- The DC-link capacitor and its voltage state.
- The controlled DC load and its demand ramp.
- The Load-Altering Grid-Forming Mechanism (LAGFM).
- The internal frequency and phase dynamics.
- A synchronous-reference-frame phase-locked loop.
- The external-grid synchroniser, using the Grid PLL and Load PLL voltage angles and frequencies exactly as in the source Simulink subsystem.
- Terminal active and reactive power calculations.

The DC-energy controller, LAGFM gains, signs, limits and power-base conversions are retained from the validated EMT model. Only the inner electrical loop is replaced by its standard RMS closed-loop equivalent, which avoids integrating millisecond and sub-millisecond EMT states in a system-level demonstration. The model starts from an energised low-demand operating condition instead of reproducing the EMT black-start sequence.

The EMT black-start sequence only raises the DC-load command, so its original ramp limiter intentionally has a zero falling rate. This compact demonstration also removes a temporary demand perturbation at 3.40 s. Its RMS-local limiter therefore uses the same EMT ramp-rate magnitude in both directions. This leaves the original EMT template unchanged while allowing the DC-link energy and LAGFM frequency to return to their nominal values before synchronization.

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
does not change its physical equations, gains, limits or power response. The
standard GENCLS external-grid model retains its own rotor-oriented machine
coordinates, which are not terminal-voltage-aligned converter coordinates.

### `models/external_grid.py`

This file contains the switched external-grid Thevenin model. Its open state represents the synchronization breaker being open; its closed state applies the external-grid impedance of `0.01 + j0.10 pu`. It exposes active and reactive power at both terminals.

Its close command is driven directly by the synchronism-qualified breaker output of the grid-forming-load synchroniser. Consequently, requesting synchronisation does not force an immediate closure: the breaker closes only after the Grid PLL and Load PLL phase and frequency differences satisfy the synchronization conditions. The internal LAGFM oscillator angle is not used as a substitute for the measured load-terminal voltage angle because the converter and feeder impedances can sustain a non-zero phase drop under load.

The external source uses the standard VeraGrid GENCLS RMS model configured as a fixed 50 Hz rotor behind a small internal reactance. Together with the closed-state impedance of the switched branch, this represents a stiff external system whose angle does not drift after the synchronization breaker closes. Combining the ideal breaker and Thevenin impedance avoids representing a topology merge with an ill-conditioned artificial admittance while preserving the impedance seen from the island PCC.

### `models/common.py`

This file contains only functionality shared by the RES and grid-forming-load device models:

- The RMS synchronous-reference-frame PLL implementation.
- The typed symbolic connection helper used to connect child-model ports while preserving stable Dynamic Model Editor labels.

## Event sequence

All event times are measured from the beginning of the eight-second RMS simulation.

| Time | Event | Purpose |
|---:|---|---|
| 0.00 s | Energised island initial condition | The RES starts in grid-forming mode and supplies the island. The external-grid breaker is open. |
| 0.50 s | GFM-load demand command set to 1.00 pu | Starts the demand increase. The original DC-load controller applies its internal ramp rather than an instantaneous power jump. |
| 2.00 s | RES primitive-GFM command changes from 1 to 0 | Starts the internal 2 pu/s slew limiter, which transfers progressively away from RES grid-forming operation until 2.50 s. |
| 2.00 s | RES GFL command changes from 0 to 1 | Starts the complementary internal 2 pu/s slew limiter, which completes the GFL transfer at 2.50 s. |
| 3.00 s | GFM-load demand command increased from 1.00 to 1.05 pu on its 2 MVA device base | Applies a 0.025 pu disturbance on the 4 MVA system base (2.00 to 2.10 MW). The internal ramp reaches the new command at approximately 3.075 s. |
| 3.40 s | GFM-load demand command restored to 1.00 pu | Removes the temporary disturbance through the RMS-local falling ramp, ending at approximately 3.475 s, and restores the nominal DC-energy equilibrium before synchronisation. |
| 4.00 s | External-grid synchronisation enabled | Starts the synchronisation process. The breaker closes automatically after the synchroniser conditions are satisfied. |
| 6.1155 s in the reference result | Synchronisation breaker closes | Closure occurs only after external-grid/GFM-load phase and frequency have remained within tolerance for the 0.5 s qualification interval. The qualification interval starts at approximately 5.6155 s in the reference result. |
| 6.1155 to 8.00 s in the reference result | Grid-connected settling | Demonstrates stable active/reactive power, voltage, frequency and DC-link behaviour after reconnection. |

## Interpretation and validation status

The reference results are physically consistent with the intended system-level behaviour:

- During the initial demand ramp, the RES supplies the island while voltage and frequency remain controlled.
- Between 2.00 and 2.50 s, the RES transfers smoothly from grid-forming to grid-following control and the GFM load assumes responsibility for the island voltage and frequency. A small temporary depression and recovery in reactive power and voltage is expected during this interval: the two control contributions are slew-weighted while the RES control reference moves from its internal GFM oscillator frame to its PLL frame. The response is bounded and settles after the handover; it is not an unstable mode.
- At 3.00 s, the DC demand rises from 1.00 to 1.05 pu on the 2 MVA load base. The plotted AC terminal power need not show the same 0.10 MW step while the system is islanded: the transient energy imbalance is supplied by the DC-link capacitor and is therefore most visible in DC-link voltage and GFM-load frequency. Both quantities recover after the command is restored at 3.40 s.
- From 4.00 s, the synchroniser reduces the external-grid/GFM-load phase and frequency errors. In the reference result, the conditions remain qualified for 0.5 s and the breaker closes at 6.1155 s.
- After connection, the breaker remains closed until 8.00 s. At the final stored sample, GFM-load frequency is 50.0000004 Hz, DC-link voltage is 1.0000002 pu, PCC voltage is 1.00523 pu and the residual phase error is 0.5435 degrees. Active/reactive power exchange with the external grid remains bounded.

These observations support the conclusion that the model works correctly for its intended purpose: an RMS, system-level demonstration of control handover, grid-forming-load response, synchronisation and stable grid connection. This is not a validation of switching harmonics, phase-domain waveforms, current-limiter transients, breaker electromagnetic transients, transformer inrush or rectifier behaviour. Those phenomena remain within the scope of the complete EMT benchmark.

## Expected outputs

After a successful execution, the case directory contains:

- `gfm_load_rms_demo.veragrid`: the complete network, RMS models and event sequence saved for inspection in VeraGrid.
- `results/signals.csv`: extended active/reactive power, frequency, voltage, dq, control-mode, DC-link, phase-error and breaker signals.
- `results/power_frequency_ac_dc_voltage_overview.png`: compact overview of power sharing, frequency, AC voltages and DC-link voltage.
- `results/full_sequence_power_frequency_voltage_current.png`: six-panel `P/f`, `Q/vdq` and `id/iq` view of the complete event sequence.
- `results/startup_res_handover_power_frequency_voltage_current.png`: detailed view of startup and the RES control handover.
- `results/gfm_load_disturbance_power_frequency_voltage_current.png`: detailed view of the temporary demand perturbation.
- `results/control_handover_detail.png`: RES GFM/GFL weights, power, frequency and voltage during the mode transfer.
- `results/gfm_load_dc_energy_response.png`: DC demand, AC consumption, DC-link voltage and LAGFM frequency response.
- `results/grid_synchronization_phase_frequency_breaker_power.png`: phase error, GFM-load frequency, breaker state and grid power exchange during grid synchronisation.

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
- `models/external_grid.py` defines the switched external-grid equivalent.
- `models/common.py` contains shared symbolic connections and PLL functionality.

After a successful run, inspect:

1. `gfm_load_rms_demo.veragrid` to open the complete saved network and its dynamic models in VeraGrid.
2. `results/signals.csv` for the exported numerical signals.
3. `results/full_sequence_power_frequency_voltage_current.png` for the complete event sequence.
4. `results/control_handover_detail.png` for the RES GFM-to-GFL transfer.
5. `results/gfm_load_dc_energy_response.png` for the demand disturbance and GFM-load energy response.
6. `results/grid_synchronization_phase_frequency_breaker_power.png` for synchronisation, breaker closure and post-connection behaviour.

The expected workflow is therefore: run `gfm_load_rms_demo.py`, confirm that the simulation converged and reached 8.0 s, inspect the generated plots, and then open `gfm_load_rms_demo.veragrid` when the network or the GUI-friendly model hierarchy needs to be examined interactively.

If a run stops before 8.0 s, its CSV and plots are partial results and should not be interpreted as a completed demonstration. The warning concerning an unavailable or outdated optional GSLV installation does not by itself mean that the RMS simulation failed; the convergence message and final retained time determine whether the run completed.
