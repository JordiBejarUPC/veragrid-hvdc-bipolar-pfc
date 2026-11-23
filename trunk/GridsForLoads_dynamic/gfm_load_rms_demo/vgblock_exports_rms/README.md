# Grid-Forming Load RMS demonstration and GUI reconstruction guide

## Project context

This demonstration system was created within **Task T4.3 of the European
GridForLoads project**. It provides a compact RMS-domain case for demonstrating
how a controllable electrical load can provide grid-forming functionality and
support an islanded electrical system.

The case is derived from the complete electromagnetic-transient GridForLoads
model in `trunk/GridsForLoads_dynamic/complete_GFL_model`. The complete EMT
model is intended for detailed waveform-level validation. This RMS version
removes switching-frequency and instantaneous three-phase phenomena to obtain a
substantially faster simulation suitable for interactive demonstrations and
webinars.

This README is self-contained. It first describes how to construct the static
network in the VeraGrid GUI and then explains how to import, assign and connect
the RMS dynamic models supplied as `.vgblock` archives.

## Demonstration objective

The main objective is to show that a grid-forming load can become the voltage-
and frequency-forming device of an island after the renewable energy source
changes from grid-forming to grid-following operation.

The demonstration follows this sequence:

1. Begin from an already energised island supplied by a grid-forming renewable
   energy source.
2. Increase the demand of the grid-forming load using its original controlled
   demand ramp.
3. Transfer the renewable energy source from grid-forming to grid-following
   operation.
4. Apply a load-demand disturbance.
5. Show that the grid-forming load maintains the island voltage and frequency.
6. Synchronise the island with an external Thevenin-equivalent grid and close
   the grid breaker.

The RMS case intentionally does not reproduce the initial black-start and
transformer-energisation sequence of the complete EMT benchmark. Those
phenomena require instantaneous three-phase quantities and are outside the
scope of this reduced demonstration.

## Electrical system

![Grid-forming load RMS demonstration network](../RMS_system_GFM_webinar.png)

*Single-line diagram of the reduced RMS system. The external grid and its
Thevenin impedance are on the left, followed by the synchronisation breaker.
The RES, grid-forming load and resistive load are connected to the energised
island on the right.*

The system contains three buses:

- **External grid source:** connection point of the stiff external voltage
  source.
- **Island PCC:** common coupling point of the island, renewable energy source
  and synchronisation breaker.
- **GFM load terminal:** terminal shared by the grid-forming load and parallel
  resistive disturbance, connected to the island PCC through a feeder.

The principal components are:

- An external grid represented by a constant ideal voltage source.
- A switched Thevenin branch between the external grid and island PCC,
  combining the synchronisation breaker with the external-grid series
  impedance.
- An aggregated RES capable of grid-forming and grid-following operation.
- A grid-forming load with retained DC-link, inner-current and outer
  grid-forming dynamics.
- A switchable constant-resistance disturbance connected in parallel at the
  GFM-load terminal.
- A short feeder between the island PCC and GFM-load terminal.

The system base is `4 MVA`, the nominal frequency is `50 Hz`, and all three
buses have a nominal voltage of `20 kV`.

## RMS modelling approach

The models retain the control and electrical states that determine active
power, reactive power, voltage, frequency, current limiting, synchronisation
and control-mode transitions. The conversion changes balanced EMT `abc`
coordinates to a positive-sequence phasor network with internal peak-valued
`dq` dynamics. It does not replace the GFM-load inner control chain with a
static voltage-source equivalent.

The following EMT details are deliberately removed:

- Instantaneous phase-domain `abc` waveforms.
- Explicit `abc` to `dq` and `dq` to `abc` transformations.
- Semiconductor switching and carrier-frequency effects.
- Ideal-source delays associated with the EMT switching implementation.
- Inverse `dq` to `abc` voltage reconstruction and explicit Clarke/Park phase
  transformations, because the RMS network and controller communicate directly
  through equivalent phasor/`dq` quantities.
- The 10 microsecond sampled voltage-command and DC-current delays. At the
  `0.25 ms` RMS step, retaining them as one accepted-step delay would make them
  25 times too large; the corresponding signals are continuous in the RMS
  envelope.
- Transformer energisation, magnetic inrush and black-start transients.
- The diode-rectifier branch of the complete EMT benchmark.

This reduction preserves the system-level behaviour needed by the
demonstration while avoiding the cost of resolving every electrical cycle with
the `10 microsecond` EMT time step.

# Part A — Build the static network in the GUI

## 1. Create the circuit

Create a new VeraGrid circuit with:

- system base: `4 MVA`;
- nominal frequency: `50 Hz`;
- intended dynamic domain: RMS.

Create these three buses:

| Bus | Nominal voltage | Static role |
|---|---:|---|
| `External grid source` | `20 kV` | Slack/reference bus |
| `Island PCC` | `20 kV` | Island coupling point |
| `GFM load terminal` | `20 kV` | GFM-load and disturbance terminal |

## 2. Add the static devices

Add the following devices before assigning any dynamic model:

| Physical object | Static type and connection | Static configuration |
|---|---|---|
| `External ideal voltage source` | Generator at `External grid source` | `P=0 MW`, `vset=1 pu`, `Snom=1000 MVA`, `freq=50 Hz` |
| `Aggregated RES` | Generator at `Island PCC` | `P=0.40 MW`, `vset=1 pu`, `Snom=4 MVA`, `freq=50 Hz` |
| `Grid-forming load` | Load at `GFM load terminal` | `P=0.40 MW`, `Q=0 Mvar` |
| `Parallel resistive disturbance` | Load at `GFM load terminal` | Initially `P=0 MW`, `Q=0 Mvar` |
| `Synchronization breaker S0 with external Thevenin impedance` | Line from `External grid source` to `Island PCC` | `r=1000 pu`, `x=0`, `b=0`, `rate=100 MVA` |
| `GFM load feeder` | Line from `Island PCC` to `GFM load terminal` | `r=0`, `x=0.02 pu`, `b=0`, `rate=100 MVA` |

The resulting topology must be:

```text
External grid source
  |-- External ideal voltage source
  |
  +-- Synchronization breaker S0 with external Thevenin impedance
          |
       Island PCC
          |-- Aggregated RES
          |
          +-- GFM load feeder -- GFM load terminal
                                   |-- Grid-forming load
                                   +-- Parallel resistive disturbance
```

The static `r=1000 pu` value keeps S0 open during the initial power flow. It is
not the closed Thevenin resistance. The dynamic branch later applies the
intended `0.01 + j0.10 pu` external-grid impedance.

## 3. Configure and verify the initial power flow

Use Newton-Raphson with:

- tolerance: `1e-9`;
- maximum iterations: `50`;
- Q control: disabled;
- tap-module control: disabled;
- tap-phase control: disabled;
- remote-voltage control: disabled;
- distributed slack: disabled;
- single-node islands: not ignored.

Before adding the dynamics, confirm that the external source bus is the
reference, the S0 static shell is effectively open, and the island is supplied
from the RES side.

# Part B — Add the RMS dynamic models

## 4. Generate the `.vgblock` archives

The reusable symbolic blocks are generated by:

```powershell
.\.venv1\Scripts\python.exe trunk\GridsForLoads_dynamic\gfm_load_rms_demo\export_blocks_to_vgblock.py
```

The exporter builds only the symbolic model hierarchy. It does not run a power
flow, RMS simulation or small-signal analysis. Before writing new archives it
removes stale `.vgblock` files from this export directory, while preserving
this README.

Generated files are divided into:

- `device_models/`: complete models that can be assigned to physical network
  devices;
- `component_models/`: independently reusable internal controllers, plants,
  PLLs, limiters and synchronisers.

Each complete device archive already contains its full child hierarchy. The
component archives expose those internal levels separately for inspection,
editing or reuse; they must not be added again when the complete device model
has already been assigned.

## 5. Export classification and naming

- A complete model uses the `DeviceType` of its physical device.
- Every separately exported internal block uses `DeviceType.NoDevice`.
- Blocks maintained by the VeraGrid Dynamic Library are not duplicated as
  standalone user blocks.
- As in VeraGrid's native and GUI exporters, template `code` is empty.
- The readable component name appears first in component file names, followed
  by the complete model and physical-device context.

Device file convention:

```text
index__complete_model__physical_device.vgblock
```

Component file convention:

```text
child_index__component__complete_model__physical_device.vgblock
```

A standalone custom control used beside an official library model has no
user-defined complete-model token:

```text
index__component__physical_device.vgblock
```

For example:

```text
04_res_rms_virtual_admittance__res_complete_converter_rms__aggregated_res.vgblock
01_external_grid_rms_pll__external_ideal_voltage_source.vgblock
```

Empty names are rejected by the exporter; it does not generate
`unnamed_block` archives.

## 6. Exported GridForLoads hierarchy

### External ideal voltage source — `GeneratorDevice`

- **No complete user-defined device model is exported.**
- Use the official RMS `Voltage source` model from the Dynamic Library.
- Import `External-grid RMS PLL` separately as `NoDevice` and add it beside the
  official source in the external generator's Dynamic Model Editor.

This avoids packaging a maintained VeraGrid source inside a user archive. The
resulting GUI hierarchy is still equivalent to the scripted composite: the
official ideal source provides `Vm`, `Va`, `P` and `Q`, while the custom PLL
provides the measured grid angle and frequency required by the synchroniser.

### Aggregated RES — `GeneratorDevice`

- Complete `RES_complete_converter_RMS` device model.
  - `RES RMS electrical plant` — `NoDevice`.
  - `RES RMS PLL` — `NoDevice`.
  - `RES RMS internal oscillator` — `NoDevice`.
  - `RES RMS virtual admittance` — `NoDevice`.
  - `RES RMS mode transition` — `NoDevice`.
  - `RES RMS current limiter` — `NoDevice`.
  - `RES RMS current controller` — `NoDevice`.

### Grid-forming load — `LoadDevice`

- Complete `GFM_complete_load_RMS` device model.
  - `GFM RMS electrical plant` — `NoDevice`.
  - `GFM RMS DC-load control` — `NoDevice`.
  - `GFM RMS terminal PLL` — `NoDevice`.
  - `GFM RMS synchronizer` — `NoDevice`.
  - `GFM RMS LAGFM controller` — `NoDevice`.
  - `GFM RMS virtual admittance` — `NoDevice`.
  - `GFM RMS current limiter` — `NoDevice`.
  - `GFM RMS current controller` — `NoDevice`.

### Synchronisation breaker and Thevenin branch — `LineDevice`

- Complete `Grid_breaker_RMS` device model.
  - Internal switched-Thevenin branch equations — `NoDevice`.

This model combines the synchronisation breaker, external-grid series
impedance and gradual electrical engagement used after the synchroniser
qualifies the closing command.

## 7. Blocks obtained from the Dynamic Library

Select these from the current VeraGrid Dynamic Library instead of importing a
copied `.vgblock`:

- RMS bus model for `External grid source` (`initialize_bus_rms`);
- RMS bus model for `Island PCC` (`initialize_bus_rms`);
- RMS bus model for `GFM load terminal` (`initialize_bus_rms`);
- official RMS line model for `GFM load feeder`
  (`get_line_rms_template`);
- official voltage-dependent-power model for `Parallel resistive disturbance`,
  configured with `VoltageDependentPowerModel.ConstantImpedance`;
- official RMS `Voltage source` model for `External ideal voltage source`.

Using the official library versions prevents the demo from accumulating stale
copies of maintained catalogue models.

## 8. Import and assign the dynamic models

Import and assign these three files from `device_models/`:

| Archive | Assign to |
|---|---|
| `01_res_complete_converter_rms__aggregated_res.vgblock` | `Aggregated RES` |
| `02_gfm_complete_load_rms__grid_forming_load.vgblock` | `Grid-forming load` |
| `03_grid_breaker_rms__synchronization_breaker_s0_with_external_thevenin_impedance.vgblock` | S0 line |

For `External ideal voltage source`:

1. Assign the official RMS `Voltage source` from the Dynamic Library.
2. Import
   `component_models/01_external_grid_rms_pll__external_ideal_voltage_source.vgblock`.
3. Open the external generator in the Dynamic Model Editor and add the imported
   `External-grid RMS PLL` as a child beside the official source equations.
4. Connect the source/root `Vm` signal to the PLL voltage-magnitude input.
5. Connect the source/root `Va` signal to the PLL voltage-angle input.

Then assign the official RMS bus models, official feeder model and official
constant-impedance load model listed in the previous section.

The S0 dynamic model uses:

- closed impedance: `0.01 + j0.10 pu`;
- open conductance: `1e-8 pu`;
- electrical engagement rate: `100 pu/s`.

After qualification, the branch admittance increases from zero to its full
Thevenin value over `10 ms`. This is a numerical continuation of the RMS
topology change, not a breaker-arcing model. It lets each accepted network
solution seed the next Newton solve because the current RMS procedural event
path does not perform a separate network-consistency initialisation when an
internally qualified signal changes a branch admittance.

## 9. Restore cross-device signals

Connections inside each complete device archive are already preserved. The two
`Vm`/`Va` connections between the official source and its PLL are created in
the previous section. Restore these three cross-device connections:

1. `External-grid RMS PLL.angle` → external-grid-angle input of
   `GFM RMS synchronizer`.
2. `External-grid RMS PLL.frequency` → external-grid-frequency input of
   `GFM RMS synchronizer`.
3. `GFM RMS synchronizer.breaker_closed` → `Grid_breaker_RMS.close`.

The first two signals correspond to `gfl_th_grid` and `gfl_w_grid` in the
scripted model. S0 is therefore closed by qualified synchronisation rather than
by a fixed-time breaker event.

## 10. Dynamic-model details

### Grid-forming load

The implementation in `../models/gfm_load.py` includes:

- Two `R=0.02 pu`, `X=0.20 pu` RL sections represented by one balanced
  common-current `dq` state pair. Converter-side and grid-side section currents
  are reconstructed algebraically.
- The internal measurement node and active 1 MOhm branch across the
  converter-side RL section. Its approximately `0.087 microsecond`
  differential mode is constrained to its exact rotating-frame fast manifold;
  fundamental-frequency current and losses remain represented.
- The original dynamic virtual admittance in its exact minimal two-state
  coupled `dq` realisation.
- The original circular current limiter with its physical axis priority.
- The original two-state current PI, voltage feed-forward and rotating-frame
  cross-coupling compensation.
- The DC-link capacitor and voltage state.
- The controlled DC load and original one-way demand ramp.
- The Load-Altering Grid-Forming Mechanism (LAGFM).
- Internal frequency and phase dynamics.
- A synchronous-reference-frame PLL.
- The external-grid synchroniser.
- Terminal active- and reactive-power calculations.

As in the source Simulink model, the synchroniser compares the retained
external-grid PLL against the GFM-load terminal-voltage PLL. It does not use the
internal LAGFM angle as the breaker-side phase measurement.

Plant impedances, virtual-admittance coefficients, limiter, PI gains, DC-energy
controller, LAGFM gains, signs, limits and power-base conversions are retained
from the validated EMT model. The effective benchmark settings are:

- virtual admittance: `0.04 + j0.40 pu`;
- peak-current limit: `0.5 × 1.1 × sqrt(2) pu` on the 4 MVA system base.

The temporary disturbance is applied electrically with the separate parallel
resistor. It does not modify the GFM load's internal DC-process command.

### Aggregated RES

The implementation in `../models/res_converter.py` includes:

- fundamental-frequency `dq` electrical plant using the series-equivalent EMT
  resistance and inductance;
- synchronous-reference-frame PLL;
- internal grid-forming oscillator;
- grid-forming virtual admittance;
- original primitive-GFM/GFL transition logic;
- original slew-limited mode transfer;
- current-reference limiter;
- converter current PI controller;
- terminal active- and reactive-power calculations.

At the beginning of the demonstration the RES is in primitive-GFM mode and
establishes island voltage and frequency. During the sequence it transfers to
GFL operation, leaving the GFM load responsible for forming the island.

All converter-frame quantities use a voltage-aligned `dq` convention: `vd` is
the in-phase voltage component and `vq` is driven to zero by the PLL. At
alignment, `id` carries active current and `iq` carries reactive current with
the documented sign convention. This is a coordinate relabelling of the source
EMT controller and does not change its physical equations, gains, limits or
power response.

### External grid and synchronisation branch

The implementation in `../models/external_grid.py` contains the constant
external voltage source, its measurement PLL and switched external-grid
Thevenin branch. The source is an ideal constant phasor, not GENCLS: it has no
rotor, inertia or additional machine-reactance states. Together with the
`0.01 + j0.10 pu` branch it is the intended fundamental-frequency Thevenin
source seen from the island PCC.

Requesting synchronisation does not close S0 immediately. The close command is
issued only after the external-grid and GFM-load terminal PLL phase and
frequency differences satisfy the synchronisation limits for the configured
qualification time.

### Shared functions

`../models/common.py` contains only the synchronous-reference-frame PLL shared
by the RES and GFM load and the typed symbolic connection helper used to
preserve stable Dynamic Model Editor labels.

## 11. Create the RMS event sequence

Create one RMS event group named `RMS webinar sequence`. Enable forced step
alignment for every event.

| Time | Device | Target | Value | Meaning |
|---:|---|---|---:|---|
| `0.50 s` | Grid-forming load | DC-load `power_command` | `1.0` | Starts the internal demand ramp |
| `2.00 s` | Aggregated RES | mode-transition `gfm_command` | `0.0` | Starts removing primitive-GFM participation |
| `2.00 s` | Aggregated RES | mode-transition `gfl_command` | `1.0` | Starts enabling GFL participation |
| `3.00 s` | Parallel resistive disturbance | constant-impedance `P0` | `-0.025 pu` | Connects a `0.1 MW` equivalent resistor; RMS powers use injection sign |
| `3.40 s` | Parallel resistive disturbance | constant-impedance `P0` | `0.0` | Disconnects the resistor |
| `4.00 s` | Grid-forming load | synchroniser `sync_start` | `1.0` | Enables external-grid synchronisation |

The two RES commands pass through internal `2 pu/s` slew limiters, so the
GFM-to-GFL transfer is progressive from `2.00` to approximately `2.50 s`. The
GFM-load demand also uses its internal ramp rather than an instantaneous power
jump.

After synchronisation starts, S0 closes automatically only after phase and
frequency errors remain within tolerance for the `0.5 s` qualification
interval. The qualified Thevenin admittance is then applied over `10 ms`.

## 12. Configure and run the RMS simulation

Use:

- simulation time: `8 s`;
- fixed step: `0.00025 s`;
- integration: DAE Backward Euler;
- initialisation: consistent Newton;
- runtime tolerance: `1e-7`;
- maximum Newton iterations: `40`.

The step provides four samples per `1 ms` GFM-load current-control time
constant while remaining 25 times larger than the `10 microsecond` EMT step.
The eight-second duration leaves a post-connection interval after S0 closes.

Save the assembled GUI model as a `.veragrid` project after the static network,
dynamic assignments, cross-device connections, events and solver settings have
all been configured.

## 13. Recommended GUI construction order

1. Set the circuit base and create the three buses.
2. Add the two generators, two loads, S0 line and GFM feeder using the static
   parameters in Part A.
3. Run and verify the initial power flow.
4. Assign official bus, feeder and constant-impedance models from the Dynamic
   Library.
5. Generate and import the three complete device archives and the standalone
   external-grid PLL archive.
6. Assign the official RMS voltage source to the external generator and add
   the imported PLL beside it.
7. Connect source `Vm`/`Va` to the PLL and assign the other three imported
   device models to their matching devices.
8. Restore the three cross-device signals.
9. Add the RMS event group and six timed events.
10. Configure the fixed-step RMS solver.
11. Save the completed `.veragrid` project and run the simulation.

# Part C — Scripted case, results and validation

## 14. Source files

### `../gfm_load_rms_demo.py`

The main case script:

- builds the physical network and devices;
- assigns the RMS models;
- connects the GFM-load synchroniser to the external-grid PLL and breaker;
- creates the event sequence;
- defines power-flow and RMS options;
- saves `../gfm_load_rms_demo.veragrid`;
- runs the power flow and RMS simulation when executed directly;
- exports numerical signals and plots;
- reports total execution time.

### Model-definition files

- `../models/gfm_load.py`: grid-forming load.
- `../models/res_converter.py`: hybrid primitive-GFM/GFL RES converter.
- `../models/external_grid.py`: ideal external source and switched Thevenin
  equivalent.
- `../models/common.py`: shared PLL and typed symbolic connections.

The files under `models/` define models and are not intended to be executed
directly.

### Export utility

- `../export_blocks_to_vgblock.py`: builds the unsimulated case and exports the
  custom device and component hierarchies in this directory.

## 15. Event-by-event expected behaviour

| Interval | Expected system behaviour |
|---|---|
| `0.00–0.50 s` | Energised island. The RES is grid forming, S0 is open and the GFM load is at low demand. |
| From `0.50 s` | The controlled DC-load demand increases through its original ramp. The RES supplies the island while voltage and frequency remain controlled. |
| `2.00–2.50 s` | The RES transfers smoothly from primitive GFM to GFL and the GFM load assumes voltage/frequency-forming responsibility. |
| `3.00–3.40 s` | The parallel resistor adds a real network disturbance proportional to `Vm²`; the GFM load's internal DC command remains unchanged. |
| From `4.00 s` | The synchroniser reduces external-grid/GFM-terminal phase and frequency errors. |
| After qualification | S0 close latches and the Thevenin admittance engages over `10 ms`. |
| Until `8.00 s` | Grid-connected settling of `P`, `Q`, voltage, frequency and DC-link voltage. |

A small temporary depression and recovery in reactive power and voltage is
expected during the RES mode handover. The two control contributions are
slew-weighted while the RES reference moves from its internal oscillator frame
to its PLL frame. The response should remain bounded and settle after the
handover; it is not an unstable mode.

At `3.00 s`, the disturbance is `0.025 pu` on the 4 MVA base at `1 pu`
voltage, equivalent to `0.1 MW`. It corresponds to `40 pu` or `4 kOhm` on the
20 kV, 4 MVA base, and its actual demand follows `0.025 × Vm²`.

## 16. Validation scope

Because inner-control and Thevenin revisions change the saved symbolic system,
previously generated results are not validation evidence for the current
version. Validate a fresh complete run against these conditions:

- demand increases through the internal ramp without loss of voltage/frequency
  control;
- the RES GFM-to-GFL transfer is bounded and settles;
- the external resistor produces the expected network power disturbance;
- the GFM load maintains island voltage and frequency after the RES handover;
- synchronisation reduces phase and frequency errors;
- breaker closure occurs only after qualification and remains latched;
- post-connection active/reactive power exchange remains bounded and settles
  toward stiff-grid frequency.

Use `gfm_load_va_limiter_current_controller_plant.png` and its corresponding
CSV columns to inspect every boundary of the GFM-load inner chain: virtual-
admittance references, limited references, measured currents, PI voltage
commands and internal/terminal voltages. These should be compared with
cycle-averaged EMT `dq` signals before declaring the RMS conversion validated.

The RMS case does not validate switching harmonics, phase-domain waveforms,
breaker electromagnetic transients, transformer inrush or rectifier behaviour.
Those phenomena remain within the complete EMT benchmark.

## 17. Expected generated outputs

After a successful scripted execution, the parent case directory contains:

- `../gfm_load_rms_demo.veragrid`: complete saved network, RMS models and event
  sequence.
- `../results/signals.csv`: active/reactive power, disturbance demand,
  frequencies, voltages, `dq` quantities, mode weights, DC link, phase error
  and breaker signals.
- `../results/power_frequency_ac_dc_voltage_overview.png`: overview of power
  sharing, frequency, AC voltage and DC-link voltage.
- `../results/full_sequence_power_frequency_voltage_current.png`: complete
  six-panel sequence.
- `../results/startup_res_handover_power_frequency_voltage_current.png`:
  startup and RES control handover.
- `../results/parallel_resistor_disturbance_power_frequency_voltage_current.png`:
  temporary parallel-resistor disturbance.
- `../results/control_handover_detail.png`: RES GFM/GFL weights, power,
  frequency and voltage during transfer.
- `../results/gfm_load_dc_energy_response.png`: DC demand, GFM-load
  consumption, resistor demand, total AC demand, DC-link voltage and LAGFM
  frequency.
- `../results/grid_synchronization_phase_frequency_breaker_power.png`: phase
  error, GFM-load frequency, breaker engagement and external-grid power.
- `../results/gfm_load_va_limiter_current_controller_plant.png`: virtual
  admittance, limiter, current PI and plant diagnostic.

The principal quantities of interest are:

- RES active power and frequency;
- GFM-load active power and internal frequency;
- external-grid active power after synchronisation;
- island-PCC voltage magnitude;
- GFM-load DC-link voltage;
- grid-to-island phase-angle error;
- synchronisation-breaker status and electrical engagement.

## 18. Practical scripted workflow

For normal scripted use, run `../gfm_load_rms_demo.py` from the configured
VeraGrid Python environment or IDE. Then:

1. Confirm that the simulation converged and reached `8.0 s`.
2. Inspect `../results/signals.csv`.
3. Inspect the complete-sequence, control-handover, DC-energy,
   synchronisation and inner-control plots.
4. Open `../gfm_load_rms_demo.veragrid` to inspect the saved network and
   GUI-friendly model hierarchy.

If a run stops before `8.0 s`, its CSV and plots are partial and must not be
interpreted as a completed demonstration. A warning about an unavailable or
outdated optional GSLV installation does not by itself indicate simulation
failure; the convergence message and final retained time determine whether the
run completed.

## Intended use

This reduced case is intended for live demonstrations, controller-level
analysis and rapid verification of the GridForLoads grid-forming-load concept.
It complements rather than replaces the complete EMT benchmark.
