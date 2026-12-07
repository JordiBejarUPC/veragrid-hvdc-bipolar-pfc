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

The system contains four buses:

- **External grid source:** connection point of the stiff external voltage
  source.
- **S0 breaker grid side:** node between the external-grid Thevenin impedance
  and the synchronisation breaker S0.
- **Island PCC:** common coupling point of the island, renewable energy source
  and synchronisation breaker.
- **GFM load terminal:** terminal shared by the grid-forming load and parallel
  resistive disturbance, connected to the island PCC through a feeder.

The principal components are:

- An external grid represented by a constant ideal voltage source.
- The external-grid Thevenin impedance `0.01 + j0.10 pu`, a normal Line with
  the standard RMS line template.
- The synchronisation breaker S0, a Switch between the Thevenin impedance and
  the island PCC, open at `t = 0`.
- An aggregated RES capable of grid-forming and grid-following operation.
- A grid-forming load with retained DC-link, inner-current and outer
  grid-forming dynamics.
- A switchable constant-resistance disturbance connected in parallel at the
  GFM-load terminal.
- A short feeder between the island PCC and GFM-load terminal.

The system base is `4 MVA`, the nominal frequency is `50 Hz`, and all four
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

Create these four buses:

| Bus | Nominal voltage | Static role |
|---|---:|---|
| `External grid source` | `20 kV` | Slack/reference bus |
| `Island PCC` | `20 kV` | Island coupling point |
| `GFM load terminal` | `20 kV` | GFM-load and disturbance terminal |
| `S0 breaker grid side` | `20 kV` | Node between the Thevenin impedance and S0 |

## 2. Add the static devices

Add the following devices before assigning any dynamic model:

| Physical object | Static type and connection | Static configuration |
|---|---|---|
| `External ideal voltage source` | Generator at `External grid source` | `P=0 MW`, `vset=1 pu`, `Snom=1000 MVA`, `freq=50 Hz` |
| `Aggregated RES` | Generator at `Island PCC` | `P=0.4016275123096 MW`, `vset=0.9989792068037 pu`, `Snom=4 MVA`, `freq=50 Hz` |
| `Grid-forming load` | Load at `GFM load terminal` | `P=0.4016275123096 MW`, `Q=-0.0335352008792 Mvar` |
| `Parallel resistive disturbance` | Load at `GFM load terminal` | Initially `P=0 MW`, `Q=0 Mvar` |
| `External grid Thevenin impedance` | Line from `External grid source` to `S0 breaker grid side` | `r=0.01 pu`, `x=0.10 pu`, `b=0`, `rate=100 MVA` |
| `S0 external-grid synchronization breaker` | Switch from `S0 breaker grid side` to `Island PCC` | Inactive (open), `rate=100 MVA`, default `r`/`x` |
| `GFM load feeder` | Line from `Island PCC` to `GFM load terminal` | `r=0`, `x=0.02 pu`, `b=0`, `rate=100 MVA` |

The resulting topology must be:

```text
External grid source
  |-- External ideal voltage source
  |
  +-- External grid Thevenin impedance (Line)
          |
       S0 breaker grid side
          |
          +-- S0 external-grid synchronization breaker (Switch, open)
                  |
               Island PCC
                  |-- Aggregated RES
                  |
                  +-- GFM load feeder -- GFM load terminal
                                           |-- Grid-forming load
                                           +-- Parallel resistive disturbance
```

S0 is inactive in the static data, so it appears open in the diagram and in
the initial power flow. The breaker is then closed by its dynamic model, not by
changing the static state. The Thevenin line carries the real `0.01 + j0.10 pu`
impedance in both the static and the dynamic model.

## 3. Configure and verify the initial power flow

Use Newton-Raphson with:

- tolerance: `1e-12`;
- maximum iterations: `50`;
- Q control: disabled;
- tap-module control: disabled;
- tap-phase control: disabled;
- remote-voltage control: disabled;
- distributed slack: disabled;
- single-node islands: not ignored.

Before adding the dynamics, confirm that the external source bus is the
reference, S0 is open, and the island is supplied from the RES side. With S0
open the power flow has two islands; the energised island takes the RES as its
angle reference through the default `PromotePv` island-reference policy.

The RES `vset` and the grid-forming-load `P`, `Q` are not round numbers on
purpose. Every dynamic state of the RES and of the GFM load has an explicit
initialization computed from this power flow, and the consistent Newton
initialization keeps those states fixed. The case therefore starts in steady
state only if the power flow is the equilibrium of the controls (fixed
`sqrt(2)` voltage references and `0.1 pu` DC demand), which is the point given
in the table above. The load `Q` is negative because the load converter
injects reactive power at that point. With `vset=1 pu`, `P=0.40 MW`, `Q=0` the
simulation still runs, but it starts with a spurious transient.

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

Components reused by several devices use the shared convention:

```text
00_component__shared_gridforloads_component.vgblock
```

For example:

```text
04_res_rms_virtual_admittance__res_complete_converter_rms__aggregated_res.vgblock
00_rms_pll__shared_gridforloads_component.vgblock
```

Empty names are rejected by the exporter; it does not generate
`unnamed_block` archives.

## 6. Exported GridForLoads hierarchy

### External ideal voltage source — `GeneratorDevice`

- **No complete user-defined device model is exported.**
- Use the official RMS `Voltage source` model from the Dynamic Library.

This avoids packaging a maintained VeraGrid source inside a user archive. The
official ideal source provides `Vm`, `Va`, `P` and `Q`. Its `Vm` and `Va` are
connected to explicit remote-measurement inputs of the complete GFM-load model;
the external-grid PLL itself is already inside that load hierarchy.

### Aggregated RES — `GeneratorDevice`

- Complete `RES_complete_converter_RMS` device model.
  - `RES RMS electrical plant` — `NoDevice`.
  - One instance of the shared `RMS PLL` — `NoDevice`.
  - `RES RMS internal oscillator` — `NoDevice`.
  - `RES RMS virtual admittance` — `NoDevice`.
  - `RES RMS mode transition` — `NoDevice`.
  - `RES RMS current limiter` — `NoDevice`.
  - `RES RMS current controller` — `NoDevice`.

### Grid-forming load — `LoadDevice`

- Complete `GFM_complete_load_RMS` device model.
  - `GFM RMS electrical plant` — `NoDevice`.
  - `GFM RMS DC-load control` — `NoDevice`.
  - Two independent instances of the shared `RMS PLL` — `NoDevice`: one for
    the GFM-load terminal and one for the external grid.
  - `GFM RMS synchronizer` — `NoDevice`.
  - `GFM RMS LAGFM controller` — `NoDevice`.
  - `GFM RMS virtual admittance` — `NoDevice`.
  - `GFM RMS current limiter` — `NoDevice`.
  - `GFM RMS current controller` — `NoDevice`.

### Synchronisation breaker S0 — `SwitchDevice`

- Complete `Grid_breaker_RMS` device model.
  - `RMS breaker switch` — `NoDevice`.
  - Official Basic `gradlim_const` — `NoDevice`, obtained from the Dynamic Library.

The complete device is a thin root interface over one exported GridForLoads
component and one official GUI block. The custom component owns the
two-terminal switch equations; the library gradient limiter owns the gradual
engagement used after the synchroniser qualifies the closing command. The
open-state snubber conductance and the closing-continuation reference are
parameters of the switch block, not additional physical components.

The external-grid Thevenin impedance is not part of this archive. It is the
separate `External grid Thevenin impedance` Line with the official RMS line
model.

### Shared RMS PLL — `NoDevice`

`00_rms_pll__shared_gridforloads_component.vgblock` is the only exported PLL
definition. The RES midpoint PLL, GFM-load terminal PLL and external-grid PLL
have identical equations, parameters and initialization; only their measured
signals and independent state instances differ. Import this archive once and
place three instances when assembling the complete system manually.

## 7. Blocks obtained from the Dynamic Library

Select these from the current VeraGrid Dynamic Library instead of importing a
copied `.vgblock`:

- RMS bus model for `External grid source` (`initialize_bus_rms`);
- RMS bus model for `Island PCC` (`initialize_bus_rms`);
- RMS bus model for `GFM load terminal` (`initialize_bus_rms`);
- RMS bus model for `S0 breaker grid side` (`initialize_bus_rms`);
- official RMS line model for `GFM load feeder`
  (`get_line_rms_template`);
- official RMS line model for `External grid Thevenin impedance`
  (`get_line_rms_template`);
- official RMS `Constant impedance load` model for
  `Parallel resistive disturbance`;
- official RMS `Voltage source` model for `External ideal voltage source`.
- Basic `gradlim_const` from `Limits and nonlinearities → Rate limiter` for
  the S0 electrical engagement. Configure `gradmin=-20` and `gradmax=20`
  (`20 pu/s`, a `50 ms` engagement ramp).

Using the official library versions prevents the demo from accumulating stale
copies of maintained catalogue models.

In the Dynamic Library, select `Devices → Loads → Constant impedance load`.
Do not select the neighbouring `Load`: that is the constant-power model and
does not reproduce `P,Q proportional to Vm^2`. The constant-impedance entry is
the official GUI exposure of
`get_voltage_dependent_power_rms_template(..., ConstantImpedance)` used by the
scripted demo.

## 8. Import and assign the dynamic models

Import and assign these three files from `device_models/`:

| Archive | Assign to |
|---|---|
| `01_res_complete_converter_rms__aggregated_res.vgblock` | `Aggregated RES` |
| `02_gfm_complete_load_rms__grid_forming_load.vgblock` | `Grid-forming load` |
| `03_grid_breaker_rms__s0_external_grid_synchronization_breaker.vgblock` | `S0 external-grid synchronization breaker` (Switch) |

For `External ideal voltage source`:

1. Assign the official RMS `Voltage source` from the Dynamic Library.

Do not add a PLL to the external generator. The external-grid PLL is already
an independent instance inside the complete `GFM_complete_load_RMS` archive.

Then assign the official RMS bus, line (feeder and Thevenin impedance) and
constant-impedance load models listed in the previous section.

The S0 switch dynamic model uses:

- open-state snubber conductance `brk_g_open`: `1e-8 pu`;
- closed state: ideal switch (equal terminal phasors);
- closing-conductance reference `brk_g_close`: `10 pu`;
- engagement rate: `20 pu/s`.

After qualification, the engagement increases from 0 to 1 over `50 ms`. The
switch is purely resistive: its current obeys
`(1 - e) I = (e gc + (1 - e) g0)(Vf - Vt)`, with `gc` the closing-conductance
reference and `g0` the snubber conductance. During the ramp it is a series
resistance `(1 - e) / (e gc)` that decays to zero, like a pre-insertion
resistor. This is a numerical continuation of the RMS topology change, not a
breaker-arcing model. It lets each accepted network solution seed the next
Newton solve because the current RMS procedural event path does not perform a
separate network-consistency initialisation when an internally qualified
signal changes the network.

The switch does not depend on the Thevenin line impedance. With `gc = 10 pu`
the first `0.25 ms` step of the `50 ms` ramp leaves about `20 pu` of switch
resistance; in the tests a first step that left `1 pu` or less made the RMS
Newton solve fail. A slower ramp merges the two networks more gently: the RES
PLL frequency excursion at closure shrank monotonically from the `10 ms` to
the `20 ms` and the `50 ms` ramp.

## 9. Assemble the RES and GFM load from component blocks

Assigning the complete device archives preserves all connections automatically.
Use this section only when the objective is to reconstruct the two devices
manually from the separately exported blocks. In that workflow, do not also
assign the corresponding complete-device archive: each physical equation and
controller must appear exactly once.

The `Connection label` column gives the shared label used by the scripted case.
The source and destination columns give the actual block ports visible in the
imported components.

Import `00_rms_pll__shared_gridforloads_component.vgblock` once. Create three
instances and rename them by role so the wiring remains unambiguous:

1. `RES midpoint PLL`;
2. `GFM-load terminal PLL`;
3. `External-grid PLL`.

All three instances use the same ports: `pll_vm`, `pll_va`, `pll_th` and
`pll_w`. They must remain separate instances because each PLL owns independent
angle and integral states.

**Initialization signals.** Each electrical plant publishes its initial
operating point on three outputs: `th0`, the frame angle at which the control
is at rest, and `ed0`, `eq0`, the converter voltage that holds the reactor
currents steady. The block that owns the frame angle (the RES internal
oscillator, the LAGFM controller) and the current controller read them through
inputs of the same name. These three connections per device carry no control
action: they appear only in the initialization equations of the receiving
block, so every block is initialized from its own ports. They are marked
"initialization only" in the tables below and they must be connected. If one is
missing, the receiving block has no initial value and the RMS initialization
stops with a `Failed to evaluate explicit init equation ... with unresolved
vars` error.

Component archives exported before these outputs existed wrote the same
initial values as equations that referenced variables of other blocks. Those
equations are only valid inside the complete device archives: in a manual
assembly they fail with that same error. If a device was assembled from the
earlier archives, delete and re-import these six blocks and connect them again:
`RES RMS electrical plant`, `RES RMS internal oscillator`,
`RES RMS current controller`, `GFM RMS electrical plant`,
`GFM RMS LAGFM controller` and `GFM RMS current controller`. The other nine
component archives are unchanged.

### 9.1 Aggregated RES

Create a root model named `RES_complete_converter_RMS` with
`DeviceType.GeneratorDevice`. Add these component archives as children:

1. `01_res_rms_electrical_plant__res_complete_converter_rms__aggregated_res.vgblock`
2. One `RMS PLL` instance from the shared archive, renamed `RES midpoint PLL`.
3. `03_res_rms_internal_oscillator__res_complete_converter_rms__aggregated_res.vgblock`
4. `04_res_rms_virtual_admittance__res_complete_converter_rms__aggregated_res.vgblock`
5. `05_res_rms_mode_transition__res_complete_converter_rms__aggregated_res.vgblock`
6. `06_res_rms_current_limiter__res_complete_converter_rms__aggregated_res.vgblock`
7. `07_res_rms_current_controller__res_complete_converter_rms__aggregated_res.vgblock`

Connect them as follows:

| Source block.port | Destination block.port | Connection label | Meaning |
|---|---|---|---|
| `RES RMS electrical plant.res_mvm` | `RES midpoint PLL.pll_vm` | `res_mvm` | Midpoint RMS voltage magnitude measured by PLL |
| `RES RMS electrical plant.res_mva` | `RES midpoint PLL.pll_va` | `res_mva` | Midpoint voltage angle measured by PLL |
| `RES midpoint PLL.pll_th` | `RES RMS mode transition.res_pll_th` | `res_pll_th` | GFL-frame angle |
| `RES midpoint PLL.pll_w` | `RES RMS mode transition.res_pll_w` | `res_pll_w` | GFL-frame angular frequency |
| `RES RMS internal oscillator.res_osc_th` | `RES RMS mode transition.res_osc_th` | `res_osc_th` | Primitive-GFM angle |
| `RES RMS internal oscillator.res_osc_w` | `RES RMS mode transition.res_osc_w` | `res_osc_w` | Primitive-GFM angular frequency |
| `RES RMS electrical plant.res_md` | `RES RMS virtual admittance.res_md` | `res_md` | Measured d-axis midpoint voltage |
| `RES RMS electrical plant.res_mq` | `RES RMS virtual admittance.res_mq` | `res_mq` | Measured q-axis midpoint voltage |
| `RES RMS internal oscillator.res_osc_w` | `RES RMS virtual admittance.res_osc_w` | `res_osc_w` | GFM virtual-admittance frame speed |
| `RES RMS virtual admittance.res_va_idr` | `RES RMS mode transition.res_va_idr` | `res_id_gfm` | Primitive-GFM d-axis current reference |
| `RES RMS virtual admittance.res_va_iqr` | `RES RMS mode transition.res_va_iqr` | `res_iq_gfm` | Primitive-GFM q-axis current reference |
| `RES RMS mode transition.res_tr_idr` | `RES RMS current limiter.res_tr_idr` | `res_idr` | Blended d-axis reference |
| `RES RMS mode transition.res_tr_iqr` | `RES RMS current limiter.res_tr_iqr` | `res_iqr` | Blended q-axis reference |
| `RES RMS electrical plant.res_id` | `RES RMS current controller.res_id` | `res_id` | Measured d-axis current |
| `RES RMS electrical plant.res_iq` | `RES RMS current controller.res_iq` | `res_iq` | Measured q-axis current |
| `RES RMS current limiter.res_lim_idl` | `RES RMS current controller.res_lim_idl` | `res_idl` | Limited d-axis reference |
| `RES RMS current limiter.res_lim_iql` | `RES RMS current controller.res_lim_iql` | `res_iql` | Limited q-axis reference |
| `RES RMS mode transition.res_tr_w` | `RES RMS current controller.res_tr_w` | `res_w` | Selected controller-frame speed |
| `RES RMS mode transition.res_tr_th` | `RES RMS electrical plant.res_tr_th` | `res_th` | Selected plant-frame angle |
| `RES RMS mode transition.res_tr_w` | `RES RMS electrical plant.res_tr_w` | `res_w` | Selected plant-frame speed |
| `RES RMS current controller.res_cc_ed` | `RES RMS electrical plant.res_cc_ed` | `res_ed` | Converter d-axis voltage command |
| `RES RMS current controller.res_cc_eq` | `RES RMS electrical plant.res_cc_eq` | `res_eq` | Converter q-axis voltage command |
| `RES RMS electrical plant.res_th0` | `RES RMS internal oscillator.res_th0` | `res_th0` | Initial frame angle (initialization only) |
| `RES RMS electrical plant.res_ed0` | `RES RMS current controller.res_ed0` | `res_ed0` | Initial d-axis converter voltage (initialization only) |
| `RES RMS electrical plant.res_eq0` | `RES RMS current controller.res_eq0` | `res_eq0` | Initial q-axis converter voltage (initialization only) |

That is 25 connections. Every output of every RES block is used: none stays
unconnected.

Expose the RES root interface exactly as follows:

| Root role | Child variable |
|---|---|
| Input and external mapping `Vm` | `RES RMS electrical plant.res_vm` |
| Input and external mapping `Va` | `RES RMS electrical plant.res_va` |
| Output and external mapping `P` | `RES RMS electrical plant.res_p` |
| Output and external mapping `Q` | `RES RMS electrical plant.res_q` |
| Optional diagnostic output | `RES RMS mode transition.res_tr_w` |

Keep the component parameters stored in the exported blocks. In particular,
the mode-transition archive is already configured to start with
`gfm_command=1`, `gfl_command=0`, `gfm_weight=1` and `gfl_weight=0`; the two
timed events at `2.00 s` reverse those commands.

The plant parameters `res_ini_vdr`, `res_ini_vqr`, `res_ini_r` and `res_ini_x`
are copies of the virtual-admittance parameters `res_va_vdr`, `res_va_vqr`,
`res_va_r` and `res_va_x` (`sqrt(2)`, `0`, `0.01 pu`, `0.10 pu`). The plant
needs them to compute `res_th0` and cannot read the parameters of another
block. They are used by nothing else. If a virtual-admittance value is edited,
edit the plant copy as well; a mismatch does not break the simulation, it only
makes it start with a small transient.

### 9.2 Grid-forming load

Create a root model named `GFM_complete_load_RMS` with `DeviceType.LoadDevice`.
Add these component archives as children:

1. `01_gfm_rms_electrical_plant__gfm_complete_load_rms__grid_forming_load.vgblock`
2. `02_gfm_rms_dc_load_control__gfm_complete_load_rms__grid_forming_load.vgblock`
3. One shared `RMS PLL` instance renamed `GFM-load terminal PLL`.
4. A second shared `RMS PLL` instance renamed `External-grid PLL`.
5. `05_gfm_rms_synchronizer__gfm_complete_load_rms__grid_forming_load.vgblock`
6. `06_gfm_rms_lagfm_controller__gfm_complete_load_rms__grid_forming_load.vgblock`
7. `07_gfm_rms_virtual_admittance__gfm_complete_load_rms__grid_forming_load.vgblock`
8. `08_gfm_rms_current_limiter__gfm_complete_load_rms__grid_forming_load.vgblock`
9. `09_gfm_rms_current_controller__gfm_complete_load_rms__grid_forming_load.vgblock`

Connect the load-terminal measurement and voltage-control chain:

| Source block.port | Destination block.port | Connection label | Meaning |
|---|---|---|---|
| `GFM RMS electrical plant.gfl_vm` | `GFM-load terminal PLL.pll_vm` | `gfl_vm` | Load-terminal RMS magnitude |
| `GFM RMS electrical plant.gfl_va` | `GFM-load terminal PLL.pll_va` | `gfl_va` | Load-terminal voltage angle |
| `GFM RMS electrical plant.gfl_md` | `GFM RMS virtual admittance.gfl_md` | `gfl_md` | Internal measured d-axis voltage |
| `GFM RMS electrical plant.gfl_mq` | `GFM RMS virtual admittance.gfl_mq` | `gfl_mq` | Internal measured q-axis voltage |
| `GFM RMS virtual admittance.gfl_va_idr` | `GFM RMS current limiter.gfl_va_idr` | `gfl_idr` | d-axis current reference |
| `GFM RMS virtual admittance.gfl_va_iqr` | `GFM RMS current limiter.gfl_va_iqr` | `gfl_iqr` | q-axis current reference |
| `GFM RMS current limiter.gfl_lim_idl` | `GFM RMS current controller.gfl_lim_idl` | `gfl_idl_ref` | Limited d-axis current reference |
| `GFM RMS current limiter.gfl_lim_iql` | `GFM RMS current controller.gfl_lim_iql` | `gfl_iql_ref` | Limited q-axis current reference |
| `GFM RMS electrical plant.gfl_igd` | `GFM RMS current controller.gfl_igd` | `gfl_igd` | Measured grid-side d-axis current |
| `GFM RMS electrical plant.gfl_igq` | `GFM RMS current controller.gfl_igq` | `gfl_igq` | Measured grid-side q-axis current |
| `GFM RMS LAGFM controller.gfl_lag_w` | `GFM RMS current controller.gfl_lag_w` | `gfl_w` | Controller-frame angular frequency |
| `GFM RMS current controller.gfl_cc_ed` | `GFM RMS electrical plant.gfl_cc_ed` | `gfl_ed` | Converter d-axis voltage command |
| `GFM RMS current controller.gfl_cc_eq` | `GFM RMS electrical plant.gfl_cc_eq` | `gfl_eq` | Converter q-axis voltage command |
| `GFM RMS electrical plant.gfl_ed0` | `GFM RMS current controller.gfl_ed0` | `gfl_ed0` | Initial d-axis converter voltage (initialization only) |
| `GFM RMS electrical plant.gfl_eq0` | `GFM RMS current controller.gfl_eq0` | `gfl_eq0` | Initial q-axis converter voltage (initialization only) |

Connect the DC-energy and LAGFM chain. Two rows with the same source indicate a
fan-out: connect that one output to both destinations.

| Source block.port | Destination block.port | Connection label | Meaning |
|---|---|---|---|
| `GFM RMS electrical plant.gfl_vdc` | `GFM RMS DC-load control.gfl_vdc` | `gfl_vdc` | DC-link voltage feedback |
| `GFM RMS electrical plant.gfl_vdc` | `GFM RMS LAGFM controller.gfl_vdc` | `gfl_vdc` | LAGFM energy feedback |
| `GFM RMS electrical plant.gfl_pc` | `GFM RMS LAGFM controller.gfl_pc` | `gfl_pc` | Converter active-power feedback |
| `GFM RMS DC-load control.i_dc_load_command_dc` | `GFM RMS electrical plant.i_dc_load_command_dc` | `gfl_idl` | Applied DC-load current |
| `GFM RMS DC-load control.i_dc_load_command_dc` | `GFM RMS LAGFM controller.i_dc_load_command_dc` | `gfl_idl` | DC-load current used by LAGFM |
| `GFM RMS synchronizer.frequency_adjustment_sy` | `GFM RMS LAGFM controller.frequency_adjustment_sy` | `gfl_sync` | Temporary synchronization correction |
| `GFM-load terminal PLL.pll_w` | `GFM RMS LAGFM controller.gfl_pll_w` | `gfl_pll_w` | Measured terminal angular frequency |
| `GFM RMS LAGFM controller.gfl_lag_th` | `GFM RMS electrical plant.gfl_lag_th` | `gfl_th` | Internal load-forming angle |
| `GFM RMS LAGFM controller.gfl_lag_w` | `GFM RMS electrical plant.gfl_lag_w` | `gfl_w` | Internal load-forming angular frequency |
| `GFM RMS electrical plant.gfl_th0` | `GFM RMS LAGFM controller.gfl_th0` | `gfl_th0` | Initial frame angle (initialization only) |

Connect the synchronization measurement chain:

| Source block.port | Destination block.port | Connection label | Meaning |
|---|---|---|---|
| `External-grid PLL.pll_th` | `GFM RMS synchronizer.grid_pll_th` | `gfl_th_grid` | External-grid measured angle |
| `External-grid PLL.pll_w` | `GFM RMS synchronizer.grid_pll_w` | `gfl_w_grid` | External-grid measured angular frequency |
| `GFM-load terminal PLL.pll_th` | `GFM RMS synchronizer.gfl_pll_th` | `gfl_pll_th` | Load-terminal measured angle |
| `GFM-load terminal PLL.pll_w` | `GFM RMS synchronizer.gfl_pll_w` | `gfl_pll_w` | Load-terminal measured angular frequency |

Expose the GFM-load root interface exactly as follows:

| Root role | Child variable |
|---|---|
| Input and external mapping `Vm` | `GFM RMS electrical plant.gfl_vm` |
| Input and external mapping `Va` | `GFM RMS electrical plant.gfl_va` |
| Additional input `grid_pll_vm` | `External-grid PLL.pll_vm` |
| Additional input `grid_pll_va` | `External-grid PLL.pll_va` |
| Output and external mapping `P` | `GFM RMS electrical plant.gfl_p` |
| Output and external mapping `Q` | `GFM RMS electrical plant.gfl_q` |
| Output `breaker_closed` | `GFM RMS synchronizer.breaker_closed_sy` |

Do not connect `grid_pll_vm` or `grid_pll_va` to the load terminal. They must
remain additional root inputs and receive the remote external-source voltage
through the cross-device connections below.

The three tables add up to 29 connections. Five outputs are diagnostics and
stay unconnected:

| Output left unconnected | Meaning |
|---|---|
| `GFM RMS electrical plant.gfl_mvm` | RMS magnitude of the internal measurement-node voltage (plotted by the scripted case) |
| `GFM RMS electrical plant.gfl_mva` | Angle of the internal measurement-node voltage |
| `GFM RMS electrical plant.gfl_icd` | Converter-side d-axis current |
| `GFM RMS electrical plant.gfl_icq` | Converter-side q-axis current |
| `GFM RMS DC-load control.P_system_dc` | DC demand on the system base (plotted by the scripted case) |

The plant parameters `gfl_ini_vdr`, `gfl_ini_vqr`, `gfl_ini_r` and `gfl_ini_x`
are copies of the virtual-admittance parameters `gfl_va_vdr`, `gfl_va_vqr`,
`gfl_va_r` and `gfl_va_x` (`sqrt(2)`, `0`, `0.04 pu`, `0.40 pu`). The plant
needs them to compute `gfl_th0` and cannot read the parameters of another
block. They are used by nothing else. If a virtual-admittance value is edited,
edit the plant copy as well; a mismatch does not break the simulation, it only
makes it start with a small transient.

### 9.3 Synchronisation breaker S0

Create a root model named `Grid_breaker_RMS` with `DeviceType.SwitchDevice`.
Import this GridForLoads-specific component archive:

1. `01_rms_breaker_switch__grid_breaker_rms__s0_external_grid_synchronization_breaker.vgblock`

Then add `Basic → Limits and nonlinearities → Rate limiter → gradlim_const`
from the Dynamic Library. Do not import or create a copied `.vgblock` for the
limiter. Configure:

| Gradient-limiter option | Value |
|---|---:|
| `gradmin` | `-20` |
| `gradmax` | `20` |

Connect the two blocks as follows:

| Source block.port | Destination block.port | Connection label | Meaning |
|---|---|---|---|
| `gradlim_const.yo` | `RMS breaker switch.yo_brk_engagement` | `brk_engagement` | Switch engagement `e` |

The engagement input of the imported `RMS breaker switch` is shown as
`yo_brk_engagement`: as for every other component input, the archive keeps
the name of the signal that drives it in the scripted case.

Expose the root interface exactly as follows. Map the outputs by name, not by
position: `Qf` must receive `brk_qf` and `Pt` must receive `brk_pt`.

| Root role | Child variable |
|---|---|
| Input and external mapping `Vmf` | `RMS breaker switch.brk_vmf` |
| Input and external mapping `Vaf` | `RMS breaker switch.brk_vaf` |
| Input and external mapping `Vmt` | `RMS breaker switch.brk_vmt` |
| Input and external mapping `Vat` | `RMS breaker switch.brk_vat` |
| Input `close` | `gradlim_const.yi` |
| Output and external mapping `Pf` | `RMS breaker switch.brk_pf` |
| Output and external mapping `Qf` | `RMS breaker switch.brk_qf` |
| Output and external mapping `Pt` | `RMS breaker switch.brk_pt` |
| Output and external mapping `Qt` | `RMS breaker switch.brk_qt` |
| Diagnostic output `electrical_engagement` | `gradlim_const.yo` |

The switch outputs are ordered `brk_pf, brk_qf, brk_pt, brk_qt`, the same
order as the standard line `OUTPUT_CONN` (`Pf, Qf, Pt, Qt`).

The switch is intentionally not a finite closed-conductance switch such as the
EMT switch template. In series with the Thevenin line, a large closed
conductance would make the line-plus-switch branch effectively closed at a tiny
engagement, turning the `50 ms` continuation into a one-step closure. The RMS
breaker switch instead keeps one fixed symbolic network dimension, is ideal
when closed, and is a decaying series resistance during the continuation.

### 9.4 Restore the cross-device signals

After either assigning the complete archives or assembling the components,
restore these three circuit-level connections:

1. Official external `Voltage source.Vm` →
   `GFM_complete_load_RMS.grid_pll_vm`.
2. Official external `Voltage source.Va` →
   `GFM_complete_load_RMS.grid_pll_va`.
3. `GFM_complete_load_RMS.breaker_closed` → `Grid_breaker_RMS.close`.

The first two scripted connections are named `gfl_grid_vm` and `gfl_grid_va`.
S0 is therefore closed by qualified synchronization rather than by a fixed-time
breaker event.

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
- A load-terminal synchronous-reference-frame PLL.
- A second synchronous-reference-frame PLL which measures the external source
  through the complete model's explicit `grid_pll_vm` and `grid_pll_va` inputs.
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

A network phasor is projected as `d = sqrt(2) Vm cos(va - theta)` and
`q = sqrt(2) Vm sin(theta - va)`, so the phasor seen from the frame is
`d - j q` and the power injected at a converter terminal is
`P = (vd id + vq iq) / 2`, `Q = (vd iq - vq id) / 2`. Both plant archives use
this reactive-power sign. Earlier archives reported the opposite sign to the
network, which made the converter reactors look capacitive from the grid side
and caused a ringing frequency transient when S0 closed; replace any plant
archive imported before this correction. The reactive-power output is not an
input of any control block.

### External grid and synchronisation breaker

The implementation in `../models/external_grid.py` contains the constant
external voltage source and the S0 breaker switch. The Thevenin impedance is
the separate Line with the official RMS line model. The source is an ideal
constant phasor, not GENCLS: it has no rotor, inertia or additional
machine-reactance states. Together with the `0.01 + j0.10 pu` Thevenin line it
is the intended fundamental-frequency Thevenin source seen from the island PCC.

The measurement PLL is owned by the complete GFM-load model. This keeps all
load synchronization controls in one GUI hierarchy while still measuring the
true source-side voltage through explicit `grid_pll_vm` and `grid_pll_va`
connections.

Requesting synchronisation does not close S0 immediately. The close command is
issued only after the external-grid and GFM-load terminal PLL phase and
frequency differences satisfy the synchronisation limits for the configured
qualification time.

### Shared functions

`../models/common.py` contains only the synchronous-reference-frame PLL shared
by the RES, the GFM-load terminal measurement and the load-owned external-grid
measurement, plus the typed symbolic connection helper used to preserve stable
Dynamic Model Editor labels.

## 11. Create the RMS event sequence

Create one RMS event group named `RMS webinar sequence`. Enable forced step
alignment for every event.

The **Target variable** column gives the exact case-sensitive symbolic name to
select in the RMS event editor. The shorter control names used elsewhere in
this document are descriptive names and must not be used to create a different
variable with the same meaning.

| Time | Device | Owning component | Target variable (exact name) | Value | Meaning |
|---:|---|---|---|---:|---|
| `0.50 s` | Grid-forming load | `GFM RMS DC-load control` | `power_command_dc` | `1.0` | Starts the internal demand ramp |
| `2.00 s` | Aggregated RES | `RES RMS mode transition` | `res_tr_cg` | `0.0` | Starts removing primitive-GFM participation; this is the primitive-GFM command, not the slew-limited weight `res_tr_kg` |
| `2.00 s` | Aggregated RES | `RES RMS mode transition` | `res_tr_cl` | `1.0` | Starts enabling GFL participation; this is the GFL command, not the slew-limited weight `res_tr_kl` |
| `3.00–3.10 s` | Parallel resistive disturbance | Official constant-impedance RMS load model | `P0` | `-0.025 pu` | Connects a `0.1 MW` equivalent resistor with a `100 ms` ramp event (end time `3.10 s`, transition type `Ramp`); RMS powers use injection sign |
| `3.40–3.50 s` | Parallel resistive disturbance | Official constant-impedance RMS load model | `P0` | `0.0` | Disconnects the resistor with a `100 ms` ramp event (end time `3.50 s`, transition type `Ramp`) |
| `4.00 s` | Grid-forming load | `GFM RMS synchronizer` | `sync_start_command_sy` | `1.0` | Enables external-grid synchronisation |

The two RES commands pass through internal `2 pu/s` slew limiters, so the
GFM-to-GFL transfer is progressive from `2.00` to approximately `2.50 s`. The
GFM-load demand also uses its internal ramp rather than an instantaneous power
jump. The resistor events are ramps because the island has no shunt element:
its node voltages follow the converter inductor currents, so a load change in
a single `0.25 ms` step would appear as a one-sample `L dI/dt` voltage spike.
The `100 ms` length is one period of the damped `10 Hz` mode between the RES
PLL and the GFM load: a ramp of that length excites the mode very little (RES
PLL overshoot of `0.04 Hz`, against `0.18 Hz` with a `5 ms` ramp). It softens
the disturbance; it does not change any control.

After synchronisation starts, S0 closes automatically only after phase and
frequency errors remain within tolerance for the `0.5 s` qualification
interval. The S0 switch then engages over `50 ms`.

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

1. Set the circuit base and create the four buses.
2. Add the two generators, two loads, Thevenin line, S0 switch and GFM feeder
   using the static parameters in Part A.
3. Run and verify the initial power flow.
4. Assign official bus, line (feeder and Thevenin impedance) and
   `Constant impedance load` models from the Dynamic Library.
5. Generate and import the three complete device archives.
6. Assign the official RMS voltage source to the external generator.
7. Assign the three imported device models to their matching devices. If the
   RES or GFM load is being built manually, import its component archives and
   follow Section 9 instead of assigning its complete archive.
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
- connects external-source `Vm`/`Va` to the load-owned external-grid PLL and
  connects the GFM-load synchroniser to the breaker;
- creates the event sequence;
- defines power-flow and RMS options;
- saves `../gfm_load_rms_demo.veragrid`;
- runs the power flow and RMS simulation when executed directly;
- exports numerical signals and plots;
- reports total execution time.

### Model-definition files

- `../models/gfm_load.py`: grid-forming load.
- `../models/res_converter.py`: hybrid primitive-GFM/GFL RES converter.
- `../models/external_grid.py`: ideal external source and S0 breaker switch.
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
| `3.00–3.50 s` | The parallel resistor ramps in over `100 ms`, stays connected until `3.40 s` and ramps out over `100 ms`. It is a real network disturbance proportional to `Vm²`; the GFM load's internal DC command remains unchanged. |
| From `4.00 s` | The synchroniser reduces external-grid/GFM-terminal phase and frequency errors. |
| After qualification | S0 close latches and the switch engages over `50 ms`. |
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
