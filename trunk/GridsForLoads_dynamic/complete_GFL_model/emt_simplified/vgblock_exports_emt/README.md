# GridForLoads simplified EMT `.vgblock` exports

This directory is the destination for the reusable symbolic blocks used by the
simplified islanded GridForLoads EMT demonstration. The export set belongs to
the **EMT domain**. It is generated independently by:

```powershell
.\.venv1\Scripts\python.exe trunk\GridsForLoads_dynamic\complete_GFL_model\emt_simplified\export_blocks_to_vgblock.py
```

The exporter stops after building and connecting the symbolic model. It does
not run the EMT simulation, its initialization, or the 10-microsecond time-step
loop.

## Classification rule

- A complete converter/load block is exported with the `DeviceType` of its
  physical network device.
- Every separately exported plant, PLL, transform, controller, limiter,
  synchronizer, or other child uses `DeviceType.NoDevice`.
- Standard templates already maintained by the VeraGrid Dynamic Library are
  not exported as user blocks. They are listed below and must be obtained from
  the library when assembling the model in the GUI.

As in VeraGrid's native templates and GUI exporter, template `code` is left
empty. The hierarchy identifier belongs only to the generated file name.

Generated archives are separated into `device_models/` and
`component_models/`. A device archive contains its entire hierarchy; each
component archive exposes one internal level independently and retains any
children below that level.

## Exported GridForLoads hierarchy

### RES island-forming converter — `GeneratorDevice`

- **`RES_complete_converter`** — exported as a device model.
  - `RES_electrical_plant` — `NoDevice` export.
  - `RES_PLL` — `NoDevice` export.
  - `RES_internal_oscillator` — `NoDevice` export.
  - `RES_qd_measurement` — `NoDevice` export.
  - `RES_GFL_power_reference` — `NoDevice` export.
  - `RES_virtual_admittance` — `NoDevice` export.
  - `RES_mode_transition` — `NoDevice` export.
  - `RES_current_limiter` — `NoDevice` export.
  - `RES_current_controller` — `NoDevice` export.

### Two-megawatt grid-forming load — `LoadDevice`

- **`GFM_complete_load`** — exported as a device model.
  - `GFM_load_electrical_plant` — `NoDevice` export.
  - `GFM_dc_load_control` — `NoDevice` export.
  - `GFM_grid_PLL` — `NoDevice` export.
  - `GFM_synchronizer` — `NoDevice` export.
  - `GFM_LAGFM_controller` — `NoDevice` export.
  - `GFM_qd_measurement` — `NoDevice` export.
  - `GFM_virtual_admittance` — `NoDevice` export.
  - `GFM_current_limiter` — `NoDevice` export.
  - `GFM_current_controller` — `NoDevice` export.

The exported controls above are the GridForLoads/GRACE implementations used by
the validated complete EMT model. They are not replaced by similarly named
generic catalogue controls.

## Blocks taken directly from the VeraGrid Dynamic Library

The following standard models participate in `emt_simplified` but deliberately
have no `.vgblock` duplicate:

- the official EMT bus model for the island PCC;
- the official EMT bus model for the GFM-load terminal;
- the official EMT bus model for the resistive-load terminal;
- the official EMT switch model used by S3, the GFM-load connection breaker;
- the official EMT switch model used by S4, the resistive-load breaker;
- the official three-phase shunt-R EMT model used by the disturbance resistor.

Use these models from the current VeraGrid Dynamic Library. Their parameter
values — closed/open conductance, zero-current opening, resistance, and terminal
mapping — are still configured by `emt_simplified.py` after insertion.

## Complete GUI reconstruction guide

### 1. Circuit settings and topology

Create an EMT circuit with:

- system base: `4 MVA`;
- nominal frequency: `50 Hz`;
- nominal line-to-line voltage: `33 kV`;
- base impedance: `272.25 ohm`.

Build this islanded topology:

```text
                         +-- S3 -- GFM load terminal -- 2 MW GFM load
Island PCC 33 kV --------+
  |                      +-- S4 -- Resistive load terminal -- 0.2 MW shunt R
  |
  +-- RES island-forming converter
```

There is no external grid, transformer, or diode rectifier in this simplified
case. The island is already energized at `t=0`; this is not a black-start case.

### 2. Complete physical-device inventory

| Physical object | Type and connection | Static configuration | Dynamic model and source |
|---|---|---|---|
| `Island PCC 33 kV` | Bus, island reference | `Vnom=33 kV`, slack/reference enabled | Official EMT bus model from the VeraGrid Dynamic Library (`get_bus_emt_template`) |
| `GFM load terminal 33 kV` | Bus | `Vnom=33 kV` | Official EMT bus model from the Library |
| `Resistive load terminal 33 kV` | Bus | `Vnom=33 kV` | Official EMT bus model from the Library |
| `RES island-forming converter` | Generator at the island PCC | `P=0`, `Q=0`, `vset=1 pu`, Q control, `Snom=4 MVA`, `freq=50 Hz`, `Pmin=0`, `Pmax=4 MW` | Assign exported `RES_complete_converter` (`GeneratorDevice`) |
| `S3 GFM-load connection breaker` | Switch from island PCC to GFM-load terminal | `r=0.001/272.25 pu`, `x=0`, initially active/closed | Official EMT switch model from the Library, configured as described below |
| `2 MW grid-forming load` | Grounded-star load at the GFM-load terminal | Static `P=Q=P1=P2=P3=Q1=Q2=Q3=0`; controlled demand belongs to the dynamic model | Assign exported `GFM_complete_load` (`LoadDevice`) |
| `S4 resistive-load breaker` | Switch from island PCC to resistive-load terminal | `r=0.01/272.25 pu`, `x=0`, initially inactive/open | Official EMT switch model from the Library, configured as described below |
| `0.2 MW three-phase resistive disturbance` | Grounded-star load at resistive terminal | `P=0.2 MW`, `Q=0`; `P1=P2=P3=0.2/3 MW`, all phase Q values zero | Official three-phase shunt-R EMT model (`get_shunt_r_emt_template`) |

### 3. Official switch configurations

Use the VeraGrid EMT switch block for both breakers; do not import a copied
switch `.vgblock`.

For S3:

- signal controlled: no;
- seed from power-flow active state: no;
- initially closed: yes;
- manual closed conductance: `272.25 / 0.001 = 272250 pu`;
- open conductance: `272.25 / 1e9 = 2.7225e-7 pu`;
- closed parallel conductance: `2.7225e-7 pu`;
- algebraic branch: yes;
- model name: `S3_GFM_load_breaker_EMT`.

For S4:

- signal controlled: no;
- seed from power-flow active state: no;
- initially closed: no;
- manual closed conductance: `272.25 / 0.01 = 27225 pu`;
- open conductance: `2.7225e-7 pu`;
- closed parallel conductance: `2.7225e-7 pu`;
- algebraic branch: yes;
- zero-current opening: yes;
- zero-current threshold: `1e-9 pu`;
- model name: `S4_resistive_load_breaker_EMT`.

### 4. Which `.vgblock` files must be assigned

Import and assign only the two complete files under `device_models/`:

1. `RES_complete_converter` to `RES island-forming converter`;
2. `GFM_complete_load` to `2 MW grid-forming load`.

The files under `component_models/` expose the plants, PLLs, synchronizer,
transforms, virtual admittances, limiters, and current controllers for inspection
or reuse. Do **not** insert them in addition to the complete model because each
complete archive already owns those children and their internal connections.

The official bus, switch, and shunt-R blocks are selected directly from the
Dynamic Library and assigned to the remaining physical devices.

### 5. GridForLoads parameter overrides

After assigning the complete models, apply these instance values through their
event/general parameters.

For `GFM_complete_load`:

| Parameter | Value |
|---|---:|
| `r_virtual_emt_pu_GFM_virtual_admittance` | `0.04` |
| `x_virtual_emt_pu_GFM_virtual_admittance` | `0.40` |
| `i_max_emt_pu_GFM_current_limiter` | `0.5 × 1.1 × sqrt(2) = 0.7778174593` |
| `r_filter_emt_pu_GFM_current_controller` | `0.02` |
| `x_filter_emt_pu_GFM_current_controller` | `0.20` |
| `power_command_GFM_dc_load_control` | `0.0` |
| `power_minimum_GFM_dc_load_control` | `0.0` |
| `power_ramp_GFM_dc_load_control` | `0.0` |

For `RES_complete_converter`:

| Parameter | Value |
|---|---:|
| `P_initial_RES_electrical_plant` | `0.0` |
| `Q_initial_RES_electrical_plant` | `0.0` |
| `gfm_command_RES_mode_transition` | `1.0` |
| `gfl_command_RES_mode_transition` | `0.0` |
| `gfm_weight_RES_mode_transition` | `1.0` |
| `gfl_weight_RES_mode_transition` | `0.0` |

These values initialize an already energized, unloaded island with the RES in
primitive-GFM operation and the GFM load energized at `Vdc=1 pu` but initially
drawing no active DC power.

### 6. EMT initialization

The scripted case uses an analytical no-load initial point:

- island PCC: `1 angle 0 pu`;
- GFM-load terminal: `1 angle 0 pu`;
- isolated resistive-load terminal: `0 pu` while S4 is open;
- all initial branch currents and power injections: zero.

When reconstructing from the GUI, use the same operating point or an equivalent
consistent EMT initialization. S3 must be closed and S4 open at `t=0`.

### 7. EMT event sequence

Create an event group named `EG_simplified_islanded_EMT_demo`:

| Time | Device | Target | Value | Meaning |
|---:|---|---|---:|---|
| `0.10 s` | 2 MW GFM load | `power_command_GFM_dc_load_control` | `1.0` | Starts the controller's internal active-power ramp |
| `1.60001 s` | 2 MW GFM load | `power_minimum_GFM_dc_load_control` | `0.1` | Enables the minimum demand after the ramp |
| `1.80 s` | RES | `gfm_command_RES_mode_transition` | `0.0` | Ramps primitive-GFM weight down through the internal slew limiter |
| `1.80 s` | RES | `gfl_command_RES_mode_transition` | `1.0` | Ramps GFL weight up through the internal slew limiter |
| `2.50 s` | S4 | switch closed mode | `1.0` | Connects the `0.2 MW` resistive disturbance |
| `2.80 s` | S4 | switch closed mode | `0.0` | Disconnects the disturbance using zero-current opening |

Use step transitions with forced step alignment. The apparent ramps are
generated inside the original GridForLoads controllers, not by ramp-type events.

### 8. Numerical configuration

To reproduce the scripted simulation, configure:

- simulation time: `3.1 s`;
- fixed step: `10 microseconds`;
- integration method: DAE trapezoidal;
- solver: Structural Compiled;
- initialization: automatic EMT initialization;
- initialization Newton tolerance: `1e-11`;
- runtime Newton tolerance: `1e-7`;
- Newton fallback: enabled.

### 9. Recommended GUI construction order

1. Set the 4 MVA, 50 Hz circuit base and create the three 33 kV buses.
2. Add the generator, two switches, GFM load, and resistive load with the
   topology and static properties shown above.
3. Assign official bus, switch, and shunt-R blocks from the Dynamic Library.
4. Import the two complete custom `.vgblock` archives and assign them to the
   RES and GFM-load devices.
5. Apply the switch configuration and custom model parameter overrides.
6. Confirm the initial energized topology: S3 closed and S4 open.
7. Add the event group and six events.
8. Configure the EMT solver and save the resulting `.veragrid` project.

## File-name convention

Device files put the complete model before the physical device. Component
files put the indexed component path first and append the complete model and
physical-device context, for example:

```text
04_gfm_synchronizer__gfm_complete_load__2_mw_grid_forming_load.vgblock
```

This makes the reusable component immediately visible when files are sorted by
name. The archive metadata retains the same readable model name,
`DeviceType.NoDevice` for components, and the EMT domain.
