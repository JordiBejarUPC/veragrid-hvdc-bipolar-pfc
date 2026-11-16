# Simplified islanded EMT demonstration

This case is a compact electromagnetic-transient demonstration of a grid-forming load. It is part of Task T4.3 of the European **GridForLoads** project and is derived from the validated models in `complete_GFL_model`.

The purpose of the case is to preserve the physically relevant converter and controller dynamics while removing the components that make the complete 23 s black-start benchmark unnecessarily expensive for a live demonstration. This case does **not** perform a black start: it begins from a balanced, already-energized island.

## Physical system

The 33 kV, 4 MVA island contains only:

- the complete RES converter model used by the full EMT benchmark;
- breaker S3 and the complete grid-forming-load model;
- breaker S4 and a balanced 0.2 MW grounded-star resistive load;
- three EMT buses: the PCC, the GFM-load terminal and the resistor terminal.

The external grid, grid synchronizer connection, transformer, upstream impedances and six-pulse diode rectifier are not present. Removing them reduces the network equations and shortens the event sequence. It does **not** simplify the RES controller or the GFM-load controller.

At `t=0`, the RES is the island-forming device, S3 is already closed, all connected buses are at nominal voltage, and the GFM-load converter is energized with its DC link at nominal voltage. Its active-power demand starts at zero, which gives the EMT initializer a genuine steady operating point rather than a disguised startup transient. Because this no-load solution is known analytically, the script supplies explicit `1 angle 0 pu` seeds to the PCC and GFM terminal and zero current/power seeds. The RES bus is only the initialization angle reference; it is not an external grid or an additional physical voltage source.

Both converter models are instantiated directly from:

- `complete_GFL_model/models/res_converter.py`
- `complete_GFL_model/models/gfm_load.py`

The GFM-load current limit, virtual admittance and current-controller parameters use the same 4 MVA-base values as the complete benchmark. The simulation also retains the same 10 microsecond fixed step and DAE trapezoidal integration method.

## Event sequence

| Time | Event | Purpose |
|---:|---|---|
| 0–0.1 s | Energized no-load island | Verify the initialized operating point before applying a command. |
| 0.1–1.6 s | GFM-load active demand ramps up | Establish the normal loaded operating point using the unchanged 1.5 s controller ramp. |
| 1.8–2.3 s | RES changes softly from GFM to GFL | Transfer voltage/frequency-forming responsibility to the load using the unchanged slew rate. |
| 2.5 s | S4 connects the 0.2 MW resistor | Apply a moderate active-power disturbance. |
| 2.8 s | S4 disconnects the resistor | Demonstrate recovery after load rejection. |
| 3.1 s | Simulation ends | Retain a post-disturbance interval. |

The essential demonstration is the interval after 2.3 s: the RES is grid following, the GFM load is the island-forming device, and the resistor pulse tests whether it maintains voltage and frequency.

## Files and outputs

- `emt_simplified.py` builds the physical network, adds the events, saves the `.veragrid` file, runs the EMT simulation and creates the result plots.
- `emt_simplified.veragrid` is generated beside the script when `emt_simplified.py` is run.
- `results/csv/signals.csv` contains the exported physical and controller signals.
- `results/plots/island_power_frequency_and_dc_response.png` shows the complete sequence.
- `results/plots/resistive_disturbance_response.png` focuses on GFM-load support during the resistor pulse.
- `results/plots/resistive_connection_abc_waveforms.png` shows the EMT phase waveforms around S4 closure.
- `results/solver_status.txt` records convergence and numerical simulation time.

The overview and disturbance plots show faint instantaneous EMT traces together with clearly labelled one-cycle averages. RES powers use positive network injection, while GFM-load and resistor powers use positive consumption, so the power balance can be read directly without mixing sign conventions. The raw unfiltered signals remain available in the CSV.

Run the case from the VeraGrid repository root with the same Python environment used by VeraGrid. The script intentionally uses the complete-model package imports, so the repository root must be available on the Python import path in the normal project configuration.

## Interpretation

A successful result should show:

1. a stationary, already-energized island before the first event;
2. a stable demand ramp of the already-connected GFM load;
3. a smooth RES GFM-to-GFL transition;
4. the GFM load maintaining the island when the resistor is connected and disconnected;
5. balanced 50 Hz phase waveforms throughout the disturbance.

This case is intended for a fast, meaningful EMT demonstration. The complete benchmark remains the reference whenever transformer inrush, diode-rectifier behaviour or synchronization with an external grid must be studied.

The `10 us` step is intentionally retained because several controls contain one-step delays. Increasing the step would change those physical delays and would no longer represent the same controller. The compact 3.1 s sequence reduces the numerical workload from 500,000 to 310,000 fixed steps. The driver also creates the selected `StructuralCompiled` solver through VeraGrid's EMT solver factory; constructing `JitAdSolver` directly would ignore that selection. Faithful EMT execution can nevertheless take several minutes depending on the computer, so retain a validated result set as a webinar fallback rather than changing the model physics.
