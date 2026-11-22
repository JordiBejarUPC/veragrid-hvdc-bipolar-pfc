# ⚡ Protection Operation Sequences

A protection operation sequence follows protective devices through a **single fault scenario**: a relay detects a
fault, trips, its breaker opens, and other devices respond to the changed network. A recloser can close its switch
again; a fuse can melt and clear individual poles. VeraGrid runs **every active sequence case in the database** in
one study, with a separate independent network state and result for each case.

Use this study when a static time-current comparison is insufficient. For example, a fast recloser may temporarily
clear a fault before a downstream fuse melts, then reclose onto a fault that has either disappeared or remains.
The [protection coordination study](protection_coordination.md) instead compares primary and backup times at the
original fault conditions for all configured pairs and events. The two studies answer different questions.

This implementation is a **steady-state proof of concept**: each switching change triggers a new power-flow and
short-circuit calculation. It is not an electromagnetic-transient simulation or a certified model of a particular
relay, breaker or fuse. Presets and example settings are illustrations, not equipment settings.

## From zero to hero: a fault sequence on a 60-bus feeder

This worked chapter starts with the network and device data, enters permanent and temporary B10 fault cases in VeraGrid, and follows their switching events. It then compares two reclosing intervals using calculated results. The supplied project contains all entries; no prior protection-study experience is required. Its protection settings are illustrative.

### The VeraGrid case study

The accompanying VeraGrid project contains the complete network, protection settings and study cases used throughout this chapter. The examples use the graphical interface throughout.

1. Download the {download}`60-bus VeraGrid project <../../examples/protection/zero_to_hero_60.veragrid>` and note where you save it.
2. Start VeraGrid. Use **File → Open** and select the downloaded `.veragrid` file.
3. Open the schematic. Zoom and pan to explore the feeder; use the labelled map below to find the devices.
4. Use **File → Save As** to make your own working copy. Keep the original so you can return to the supplied settings.
5. Keep the project open while reading: the following sections refer to its schematic, device settings and study results.

The project includes saved results for the short-circuit, coordination and operation-sequence studies. To inspect them, go to **Results → Saved results in this file**, expand a session, right-click a study and select **Load results from disk**. The procedure for running the study is given alongside the worked results. After changing a setting, run the study again: the saved results still describe the original model.

### Fundamentals of distribution protection

A **distribution feeder** carries electricity from a substation to loads along a network of lines. A **bus** represents an electrical connection point; a **branch** connects two buses. In the example, branches are represented by lines or switches. The feeder is **radial**: with the switches in their normal positions, each load has one path to the source.

This arrangement makes the position of a protective device particularly important. For a fault on a lateral, a device at the entrance to that lateral can disconnect the affected section while leaving the remainder of the feeder supplied. An upstream device may also detect the fault, but its operation generally disconnects a larger part of the network.

A **fault** is an unintended electrical connection. A phase-to-ground fault, for example, may occur when an energized conductor contacts the ground. Faults alter the currents and voltages throughout the network. Their magnitude depends on the source, the impedances between the source and fault, the fault impedance and the phases involved. Consequently, a three-phase fault and a phase-to-ground fault at the same bus need not produce the same current.

A **protective relay** monitors electrical quantities and issues a trip command when its operating conditions are met. A **circuit breaker** receives that command and opens the circuit; the opening is not instantaneous, so breaker time must be included when estimating clearing time. A **fuse** interrupts current by melting and clearing the affected pole. A **recloser** combines protection and switching: after opening, it can close again following a specified interval. Reclosing can restore supply after a temporary fault, whereas a persistent fault may cause further operations.

For a given fault, the device expected to clear it first provides **primary protection**. An upstream device may provide **backup protection** if the primary does not clear it. These are roles in a particular comparison: the same device may be primary for one fault and backup for another. **Selectivity** is the ability to isolate the faulted section while leaving as much of the network in service as practicable. Coordination of operating times is one part of achieving selectivity; a protection design also requires sensitivity, speed and equipment-duty checks. See the [SEL distribution-feeder protection discussion](https://cms-cdn.selinc.com/assets/Literature/Publications/Technical%20Papers/6941_AdaptiveCoordination_DK_20200610_Web2.pdf?v=20210325-213517) and the [U.S. Department of Energy distribution-system report](https://www.energy.gov/sites/prod/files/2017/01/f34/Electricity%20Distribution%20System%20Baseline%20Report.pdf) for further background.

An overcurrent element starts to respond when its measured current exceeds a **pickup** setting. An **inverse-time** characteristic generally operates faster at higher multiples of pickup. The time-current curves used later in this chapter make that relationship visible and allow the timing of two devices to be compared.

### The 60-bus distribution system

![Labelled 60-bus topology with switches and declared fault locations](figures/protection/hero_60_topology.png)

The red stars mark the four faults considered in this chapter. The orange squares mark switches operated by protection devices. The map follows the connections in the project, although its drawing distances do not represent the electrical impedances.

| Item | This project |
|---|---:|
| System base and nominal voltage | 100 MVA; 11 kV line-to-line |
| Buses | **60**: 30 trunk buses `T00`–`T29` and three laterals of 10 buses each |
| Source | One source generator at slack bus `T00` |
| Branches | 53 lines and 6 closed, non-reduced switches: 59 branches total |
| Loads | 59 balanced constant-impedance loads, one at each non-source bus |
| Protection | Two relays, one recloser and three fuses |
| Declared studies | Four faults, five coordination pairs and five sequence cases |

The main feeder, or **trunk**, runs from `T00` to `T29`. Lateral A branches from `T06`, lateral B from `T13` and lateral C from `T20`. Each lateral contains ten buses.

Trace the path from the source to `B10`: it passes through the head breaker, the mid recloser and the B fuse. For a fault at `B10`, both the recloser and fuse are therefore relevant to the supply path. By contrast, lateral A branches off before the mid recloser, so a fault at `A10` is not downstream of that recloser. This distinction will be important when interpreting the automatically generated comparisons.

The project also contains an editable VeraGrid schematic. The following overview shows the complete feeder. Zoom in on the schematic to read the bus names and protection tags.

![VeraGrid schematic overview of the 60-bus project](figures/protection/zero_to_hero_60/schematic_overview.png)

The following detail shows the mid recloser and the fuse on lateral B. The coloured lines connect each protection tag to the branch it monitors and the switch it operates; they do not represent CT wiring.

![VeraGrid schematic detail showing the mid recloser and lateral B fuse](figures/protection/zero_to_hero_60/schematic_detail.png)

### Units, power and the per-unit base

The device settings in this example use **primary amperes** for current and **seconds** for time. The network impedances are expressed in **per unit** (p.u.): each impedance is divided by a chosen base impedance. This allows quantities at a given voltage and power base to be compared consistently.

For a three-phase system, the impedance and current bases are:

$$
Z_{\rm base}=\frac{V_{LL,\rm base}^2}{S_{3\phi,\rm base}},\qquad
I_{\rm base}=\frac{S_{3\phi,\rm base}}{\sqrt{3}\,V_{LL,\rm base}}.
$$

Here $V_{LL,\rm base}$ is the line-to-line voltage base and $S_{3\phi,\rm base}$ is the three-phase apparent-power base. With 11 kV and 100 MVA, the base impedance is $11^2/100=1.21\ \Omega$ and the base current is approximately $5{,}249\ \mathrm{A}$. For example, a line resistance of $0.030\ \Omega$ is $0.030/1.21\approx0.02479$ p.u. A value in ohms must therefore be converted before it is entered in a field expecting per-unit impedance.

The fault resistance in this project is `0.005 p.u.`, or approximately $0.00605\ \Omega$ on this base. For the tabulated relay curves, the horizontal coordinate is expressed as a **multiple of pickup**. For example, with a pickup of 100 A, a multiple of 5 represents 500 A. The plotted time-current diagram later converts these values to current in amperes.

A useful three-phase approximation for a balanced load is

$$
I \approx \frac{S_{3\phi}}{\sqrt{3}\,V_{LL}}.
$$

Here $S_{3\phi}$ is three-phase apparent power and $V_{LL}$ is line-to-line voltage. At 11 kV, 1 MVA corresponds to approximately 52.5 A. This relationship is useful for estimating balanced load current; fault current requires a short-circuit calculation. In practice, pickup settings must be assessed against load current, minimum fault current, measurement errors and equipment characteristics.

### Electrical representation of the feeder

#### Buses and source equivalent

The supplied circuit has a 100 MVA system base. Find the 30 trunk buses `T00`–`T29` and the lateral buses `A01`–`A10`, `B01`–`B10` and `C01`–`C10` on the schematic. Each bus has a nominal voltage of 11 kV; **T00** is the slack bus, the voltage reference for the calculation.

Find the generator named **Grid source** at `T00`. Select it on the schematic or in the database to inspect its properties. Its sequence impedances, in p.u. on the system base, are:

| Sequence | Resistance | Reactance |
|---|---:|---:|
| Positive (`R1`, `X1`) | 0.004 | 0.080 |
| Negative (`R2`, `X2`) | 0.004 | 0.080 |
| Zero (`R0`, `X0`) | 0.012 | 0.240 |

The positive-, negative- and zero-sequence impedances describe the source's response to the components used to represent balanced and unbalanced conditions. The positive-sequence component is associated with a balanced three-phase system; negative and zero sequences are also needed when analyzing unbalanced faults, including the phase-to-ground examples in this chapter. Their values affect the calculated fault currents.

The slack bus provides the voltage reference for the prefault power flow. The generator impedances represent a finite source impedance in the short-circuit calculation. They are a simplified equivalent for this chapter, rather than a detailed representation of a utility supply.

#### Lines and switches

Follow the trunk and each lateral on the schematic. The six connections in the next table use a **switch**; the remaining connections are the 53 identical lines. Select a switch to inspect its properties.

| Edge | Switch | Controlled by |
|---|---|---|
| `T00` → `T01` | Head breaker | Head relay |
| `T08` → `T09` | Mid recloser switch | Mid recloser |
| `T16` → `T17` | Downstream breaker | Downstream relay |
| `T06` → `A01` | Lateral A fuse switch | Lateral A fuse |
| `T13` → `B01` | Lateral B fuse switch | Lateral B fuse |
| `T20` → `C01` | Lateral C fuse switch | Lateral C fuse |

Each switch is initially closed, with `R = 0.0001 p.u.`, `X = 0.0002 p.u.` and **reducible = false**. The switches have finite impedance and are retained in the network model, allowing the phase-domain study to represent individual fuse-pole operations. A switch connection does not include an additional 150 m line.

Each line represents 0.15 km. Its positive- and negative-sequence series impedance is $0.20+j0.15\ \Omega/\mathrm{km}$; its zero-sequence impedance is $0.60+j0.45\ \Omega/\mathrm{km}$. The saved line properties express those values as **total p.u. per line**, with `length = 0.15 km`, zero line shunts and an illustrative 8 MVA rating:

| Total per 0.15 km line | p.u. on 100 MVA, 11 kV |
|---|---:|
| `R1 = R2` | 0.0247934 |
| `X1 = X2` | 0.0185950 |
| `R0` | 0.0743802 |
| `X0` | 0.0557851 |

The table gives **total** values for each line; do not multiply them by length a second time. The trunk contains 26 line sections and three switch connections; each lateral contains nine line sections and one fuse-switch connection.

#### Load representation

The circuit has one load at every bus except `T00`. Select a load on the schematic or in the database to inspect its properties. Each is represented by the constant-impedance component of a **ZIP load**: its demand decreases as voltage falls. This representation is useful in the phase-domain sequence when an individual pole becomes de-energized. The constant-power and constant-current components are zero.

At 1 p.u. voltage, the trunk loads follow the four settings in the first table, starting at `T01` with row 2 and repeating after row 4. The lateral loads follow the second table, starting at `A01`, `B01` and `C01` with row 2 and repeating after row 3. `G` and `B` denote the conductance and susceptance components of the load.

| Repeating trunk setting | G (MW at 1 p.u.) | B (MVAr at 1 p.u.) |
|---|---:|---:|
| 1 | 0.035 | -0.012 |
| 2 | 0.040 | -0.014 |
| 3 | 0.045 | -0.016 |
| 4 | 0.050 | -0.018 |

| Repeating lateral setting | G (MW at 1 p.u.) | B (MVAr at 1 p.u.) |
|---|---:|---:|
| 1 | 0.025 | -0.009 |
| 2 | 0.030 | -0.011 |
| 3 | 0.035 | -0.013 |

The negative susceptance represents inductive demand under the convention used by the model. The loads consume a total of **2.13 MW and 0.764 MVAr at 1 p.u. voltage**; their actual demand changes with voltage. For example, `T01` has `G = 0.040` and `B = -0.014`. The `P` and `Q` fields are separate load components, so entering the same values there would add demand rather than duplicate the existing representation.

As an optional check, run a three-phase power flow with reactive-power control disabled. For the supplied model, the calculation converges and phase-A voltage magnitudes are approximately **0.9920–1.0000 p.u.** Small differences may arise from solver settings. Convergence establishes that a prefault solution was obtained; it does not establish that the protection settings are adequate.

#### Entering network properties in the database

The supplied grid already contains the network. To see how its electrical data is entered, open **Model → Database**, select the object type in the tree and locate the named object in the table. The property filter above the table can be set to **All**. The table headers display property names with spaces; for example, a property referred to here as `bus_from` may appear as **bus from**.

1. Select **Substation → Bus**. The `Vnom` field gives the nominal voltage in kV and the slack-bus option identifies the reference bus. For this feeder, the 60 buses have `Vnom` of 11 kV and only `T00` is the slack. A different slack selection changes the power-flow reference and must be considered when interpreting the prefault state.
2. Select **Injections → Generator** and locate `Grid source`. Its bus reference is `T00`. Enter the positive-, negative- and zero-sequence resistance and reactance values from the source-impedance table above in their respective fields. The generator is the simplified source equivalent used in the fault calculation.
3. Select **Branches → Line**. Each row connects a `bus from` to a `bus to`. For example, `T01-T02` connects those two trunk buses. Enter the total per-unit resistance and reactance values from the line-impedance table above, the length of 0.15 km, zero shunts and the 8 MVA rating. The line impedance determines part of the impedance between the source and a fault.
4. Select **Branches → Switch** and inspect the six rows in the switch-connection table above. Their bus references place each switch in the current path; the resistance, reactance, active and reducible settings define how it is represented electrically. For example, `Lateral B fuse switch` connects `T13` to `B01`. The protection entered later refers to this switch by name.
5. Select **Injections → Load** and locate a load by its name or bus. For example, `Load T01` is connected to `T01`, with `G = 0.040` and `B = -0.014`; its constant-power and constant-current components are zero. Enter the values for the other buses using the load patterns above. These values describe prefault demand and its voltage dependence, not the protection pickup settings.

For a new model, buses can be added under **Substation → Bus**. Lines, generators and loads can be added under their respective types; the connection dialog requests the bus or buses to which the new object belongs. In the supplied project, edit the existing objects instead of adding duplicates. Save a working copy before changing the network, and rerun the studies after a change.

### Protection devices and settings

The six protection devices are already in the project. Double-click a protection tag on the schematic to open its editor, or find the device under **Database → Protection**. The tables below describe the settings you will see; there is nothing to enter before running the example. Each device monitors and operates the switch listed in the table of switch connections, using its from terminal.

#### Relays and recloser

| Device | Monitored and controlled switch | Phase pickup | Ground pickup | Breaker time |
|---|---|---:|---:|---:|
| Head relay | Head breaker | 220 A | 80 A | 0.05 s |
| Mid recloser | Mid recloser switch | 100 A | 45 A | 0.05 s |
| Downstream relay | Downstream breaker | 60 A | 30 A | 0.05 s |

Each relay and recloser has enabled phase and ground overcurrent elements. The phase element responds to phase current, while the ground element uses residual current to detect ground faults. Both use an **inverse-time** characteristic in this example. Their pickup currents differ, but the same tabulated points are used for the phase and ground curves of each device. The first column is a multiple of the respective pickup; the time multiplier is 1.

| Multiple | Head relay time (s) | Mid recloser fast time (s) | Downstream relay time (s) |
|---:|---:|---:|---:|
| 1 | 12 | 6 | 7 |
| 2 | 5 | 2 | 2.5 |
| 5 | 2 | 0.5 | 0.7 |
| 10 | 1 | 0.2 | 0.3 |
| 20 | 0.6 | 0.1 | 0.15 |

The mid recloser also has **delayed phase and ground curves**. Their points are 1 times pickup at 10 s, 2 at 4 s, 5 at 1.2 s, 10 at 0.55 s and 20 at 0.3 s. The device is configured for one fast shot, followed by delayed operation if the fault persists. It permits two reclose attempts, with intervals of **0.5 s** and **1.5 s**; voltage supervision is disabled and the reset time is 15 s. Thus, if the configured conditions require repeated operation, the sequence can reach three openings before lockout.

Between the tabulated points, VeraGrid interpolates the curves logarithmically. Above the final point, it retains the final tabulated time. A curve must be interpreted together with its pickup, time multiplier, enabled elements, controlled switch and breaker time. Further details are given in the [coordination reference](protection_coordination.md).

#### Fuses

Find **Lateral A fuse**, **Lateral B fuse** and **Lateral C fuse** on their respective fuse switches. Each has a rated current of 35 A, an additional clearing delay of 0.03 s and an active, initially closed controlled switch. These are their melting curves:

| Multiple of rated current | A and C melt time (s) | B melt time (s) |
|---:|---:|---:|
| 1 | 3 | 3 |
| 2 | 1 | 1 |
| 5 | 0.32 | 0.50 |
| 10 | 0.16 | 0.30 |
| 20 | 0.09 | 0.22 |

No separate total-clearing curve is specified. In this model, fuse clearing time is the tabulated melting time plus the configured 0.03 s delay. Fuse B is deliberately slower than fuses A and C: for the B10 fault, the recloser's fast operation can interrupt the current before the fuse clears. This arrangement illustrates the principle of **fuse saving**; its use in a real network would require an assessment of the complete protection scheme.

### Organizing a protection study in the database

The schematic shows where protection is connected; the database holds the objects and their study settings. In VeraGrid, open **Model → Database**. The object tree on the left lists device types, and selecting a type displays its objects in the table on the right. The search box above the tree can be used to find a type by name. If a property is not visible, check the property filter above the table and select **All**.

The following organization is used in the example:

| Database location | Object | Role in the B10 example |
|---|---|---|
| **Branches → Switch** | Mid recloser switch; Lateral B fuse switch | Network branches whose electrical and switching states are represented in the model |
| **Protection → Recloser** | Mid recloser | Monitors the recloser switch and operates it according to the recloser settings |
| **Protection → Fuse** | Lateral B fuse | Monitors and operates the B lateral fuse switch |
| **Contingencies → Short circuit event** | B10 phase A-ground | Specifies the faulted bus, fault type, phases and impedance |
| **Protection → Protection sequence case** | B10 phase A-ground permanent; B10 temporary, clears at 0.30 s | Two cases referring to the same fault, with different assumptions about its duration |

These are separate objects with separate purposes. The switch is part of the electrical network; the protection device monitors a branch and identifies the switch it operates. A fault event describes the disturbance. A sequence case refers to a fault and describes the assumptions for a switching simulation. Coordination pairs are separate objects used by the coordination study. Changing one object can therefore affect several studies that refer to it.

#### Entering the B10 study data

The B10 case provides a complete example of how the objects in the preceding table are connected. The supplied project already contains these entries. To follow the procedure without changing the reference case, open a working copy and inspect or edit the existing rows. The **Add new object** instructions below explain how the same data is entered when the objects do not yet exist; do not add a second copy of an object that is already present merely to follow the chapter. A new object has its own settings and may add another comparison or operation to the study.

In the database, select an object type in the tree and edit its values in the table. The **Add new object** button is the plus button at the lower right of the database view. The interface displays spaces in property labels where this chapter sometimes uses underscores, such as **phase pickup** for `phase_pickup`. For fields that refer to another object, edit the field and choose the referenced object in the selector. Check the **active** box for entries that should participate in the studies. The editor opened from a schematic tag also provides the device properties and, for protection devices, the characteristic curves.

##### Step 1: establish the network connections

Before entering protection settings, locate `Mid recloser switch` between `T08` and `T09` and `Lateral B fuse switch` between `T13` and `B01`. The network and both switches are already present in the supplied grid. In **Model → Database → Branches → Switch**, their `bus from` and `bus to` references identify their positions in the feeder. Both are initially active and closed. Their resistance is 0.0001 p.u., reactance is 0.0002 p.u., and the reducible option is disabled, as described in the switch-connection table above.

The position matters electrically. Fault current to `B10` passes through the mid recloser switch and then the B fuse switch. If a switch opens in the operation-sequence study, the network connections change and VeraGrid recalculates the resulting electrical state. A protection device therefore needs both a branch to **monitor** and a switch to **operate**. They happen to be the same switch for each device in this example, but the two references have different purposes.

##### Step 2: enter the mid recloser

1. In the database tree, select **Protection → Recloser**. If the device is not present, press **Add new object**, choose `Mid recloser switch` as its monitored branch, and accept the selector. In the supplied project, select the existing `Mid recloser` instead.
2. Set or check its name and make sure it is active. Set the monitored `device` to `Mid recloser switch` and the controlled `breaker` to that same switch. Leave `terminal_to` unchecked, so the monitored end is the from terminal.
3. Enable the phase and ground elements. Set `phase_pickup` to **100 A** and `ground_pickup` to **45 A**. Set both timing modes to **Inverse time** and their time multipliers to **1**. Set `breaker_time` to **0.05 s**.
4. Set `fast_shots` to **1**, `reclose_count` to **2**, `interval_1` to **0.5 s**, `interval_2` to **1.5 s** and `reset_time` to **15 s**. Leave voltage reclosing supervision disabled.

The phase pickup scales the phase-current characteristic; the ground pickup scales the residual-current characteristic. A curve point at a multiple of 5 therefore represents 500 A for the phase element and 225 A for the ground element. The breaker time is added after a trip command when the sequence determines the opening time. The reclose intervals govern later closing actions; they do not change the initial static time-current comparison.

To enter the time-current curves, open the `Mid recloser` device editor and select its **Protection curves** tab. The dropdown chooses the characteristic being edited. In **Phase fast**, enter the five current/pickup and time pairs shown below; select **Ground fast** and enter the same pairs there. Use the **Add point** and **Remove selected** buttons as needed, then use **Apply curves** to store the changes.

| Current / pickup | Fast time (s) | Delayed time (s) |
|---:|---:|---:|
| 1 | 6 | 10 |
| 2 | 2 | 4 |
| 5 | 0.5 | 1.2 |
| 10 | 0.2 | 0.55 |
| 20 | 0.1 | 0.3 |

Then select **Phase delayed** and enter the delayed-time column; repeat for **Ground delayed** and apply the curves. The left-hand plot previews the selected table. Each row is a point on a time-current characteristic, with a current expressed as a multiple of the relevant pickup and an operating time in seconds. The first fast shot can interrupt a fault quickly; delayed operation provides a different characteristic for later shots.

![VeraGrid recloser editor showing the phase fast curve and its table](figures/protection/zero_to_hero_60/recloser_curve_editor.png)

##### Step 3: enter the lateral B fuse

1. Select **Protection → Fuse**. If required, use **Add new object** and select `Lateral B fuse switch` as the monitored branch; otherwise select the existing `Lateral B fuse`.
2. Check that its monitored `device` and controlled `breaker` both refer to `Lateral B fuse switch`, that `terminal_to` is unchecked and that the fuse is active. Set `rated_current` to **35 A** and `delay` to **0.03 s**.
3. Open the fuse device editor from its schematic tag or object editor. In the protection-curve page, enter the **minimum melting** points from the B-fuse column in the fuse-curve table above: 1/3, 2/1, 5/0.50, 10/0.30 and 20/0.22, where each pair is current multiple/time in seconds. Apply the curve. Leave the separate total-clearing curve empty for this example.

The rated current converts each horizontal curve value to amperes: for example, a multiple of 5 represents 175 A. With no separate total-clearing curve, the modeled fuse clearing time is its melting time plus the 0.03 s delay. For the B10 fault studied in the results below, this produces a clearing time of approximately 0.25 s.

##### Step 4: define the fault

1. Select **Contingencies → Short circuit event**. If the B10 event does not exist, press **Add new object**, select bus `B10` in the device selector, and accept it. Otherwise select the existing `B10 phase A-ground` row.
2. Enter or verify the following values in the event row:

| Field | B10 value | Purpose |
|---|---|---|
| `name` | B10 phase A-ground | Identifies the event in the studies and results |
| `device` | B10 | The bus at which the fault is applied |
| `fault_type` | `LG` | A phase-to-ground fault |
| `method` | `phases` | Solves the fault with the phase-domain method |
| `phases` | `a` | Applies the fault to phase A |
| `r_fault` | 0.005 p.u. | Fault resistance on the circuit base |
| `x_fault` | 0 p.u. | Fault reactance |
| `constz` | checked | Linearizes constant-power and constant-current load components for the fault calculation; in this example those components are zero |
| `active` | checked | Includes the event in the studies that use active faults |

The phase-domain method preserves the phase distinction needed to follow the individual fuse poles. The fault impedance is part of the electrical model: changing it can change fault currents and, in turn, the protection operating times. The fault event specifies the disturbance; it does not by itself specify whether a sequence assumes the fault is temporary.

![VeraGrid database showing the example short-circuit events](figures/protection/zero_to_hero_60/database_fault_events.png)

##### Step 5: create permanent and temporary sequence cases

1. Select **Protection → Protection sequence case**. Add or select the row named `B10 phase A-ground permanent`. Set its `fault` reference to `B10 phase A-ground`, leave `group` empty, leave `temporary_fault` unchecked and check `active`.
2. Add or select the row named `B10 temporary, clears at 0.30 s`. Refer to the **same** B10 fault event and leave `group` empty. Check `temporary_fault`, enter **0.30 s** in `clearing_time` and check `active`.
3. Save the project. The remaining permanent cases in the sequence-case table below refer to the other fault events in the same way. All five sequence cases in the supplied project are active.

Leaving the group empty includes all active protection devices in each sequence case. The permanent case retains the fault even if a switch interrupts the current. The temporary case explicitly assumes that the fault disappears at 0.30 s. Two separate cases can therefore describe different assumptions about the same fault without duplicating the fault definition.

With the network, devices, fault and cases connected as above, the operation-sequence study is ready to run. The following worked results show how to launch it and interpret the event trace.

A **fault definition** describes the location and type of a fault. A **sequence case** uses that fault and adds assumptions about what happens to it. For example, the same B10 fault is used in two cases: one where it remains present and another where it disappears after 0.30 s.

The project contains four active bus faults. Inspect the short-circuit event definitions in the database: each uses the phase method, a fault resistance of 0.005 p.u. and zero fault reactance:

| Name | Faulted bus | Fault type | Phases |
|---|---|---|---|
| A10 three-phase | `A10` | Three-phase to ground (`LLLG`) | `abc` |
| B10 phase A-ground | `B10` | Phase to ground (`LG`) | `a` |
| C10 phase A-ground | `C10` | Phase to ground (`LG`) | `a` |
| T29 three-phase | `T29` | Three-phase to ground (`LLLG`) | `abc` |

The phase-domain method represents the three phases separately, allowing the study to follow an individual fuse pole. In each definition, the faulted device is a bus. The phase-to-ground cases use phase A; the three-phase cases involve A, B and C.

#### Operation-sequence cases

In the **Protection sequence cases** table, find one permanent case for each fault and an additional case referring to the same B10 fault. The group is empty, so all active devices participate:

| Case | Fault | Temporary? | Clearing time |
|---|---|---|---:|
| A10 three-phase permanent | A10 three-phase | No | — |
| B10 phase A-ground permanent | B10 phase A-ground | No | — |
| C10 phase A-ground permanent | C10 phase A-ground | No | — |
| T29 three-phase permanent | T29 three-phase | No | — |
| B10 temporary, clears at 0.30 s | B10 phase A-ground | Yes | 0.30 s |

![VeraGrid database showing the 60-bus example's sequence cases](figures/protection/zero_to_hero_60/database_sequence_cases.png)

In the temporary case, the fault is specified to disappear at 0.30 s. The study does not predict whether a real fault would clear by itself. In the permanent case, the fault remains present even if a switch isolates it.

### Protection operation sequence

#### Principle of the calculation

Each sequence case starts from the original circuit. VeraGrid follows the next protection action, opens or closes the relevant switch or pole, and recalculates the electrical state when needed. It continues until there are no more actions or the case ends. The next case starts fresh; it does not inherit the switch positions left by the previous one.

This is a **discrete-event** study: its results describe actions and their times, rather than continuous current or voltage waveforms. The timeline places elapsed time on the horizontal axis and uses separate rows for the fault, protection devices and switches.

#### Running the study in VeraGrid

1. Select **Protection operation sequence** from the Short Circuit toolbar dropdown.
2. Open the resulting study in Results and choose the **Protections** tab.
3. Expand **B10 phase A-ground permanent**. The event timeline appears above the table. Select **Events** for the event table, **Event targets** for separate phase/ground targets, or **Switches** for final pole states.
4. The full timeline includes a reset near 16 s, so the first second can appear compressed. Drag a rectangle around the first second to zoom. The screenshot below is deliberately zoomed to **0–1.1 s**; the later reset is outside the picture.

![VeraGrid event timeline for the B10 permanent case, zoomed to the first 1.1 seconds](figures/protection/zero_to_hero_60/sequence_timeline_zoom.png)

Hover over a marker to see its action, time and targets. `trip` is the decision to operate; `open` is the later physical breaker opening after the configured 0.05 s breaker time. A fuse-pole opening is a separate event.

#### Comparison of permanent and temporary faults at B10

Both cases start with the same fault and the same initial circuit. The supplied study gives approximately:

| Time (s) | Permanent B10 fault | Temporary B10 fault |
|---:|---|---|
| 0.00 | Fault begins | Fault begins |
| 0.10 | Mid recloser issues a trip | Mid recloser issues a trip |
| 0.15 | Mid recloser switch opens | Mid recloser switch opens |
| 0.30 | Fault remains present | Fault clears by the case assumption |
| 0.65 | Mid recloser closes | Mid recloser closes |
| 0.90 | B fuse phase A opens after the fault returns | No B fuse opening |
| 15.90 / 15.65 | Recloser resets at 15.90 s | Recloser resets at 15.65 s |

The first recloser opening interrupts the fault current before fuse B completes its operation. When the recloser closes in the permanent case, the fault remains and the fuse subsequently opens phase A. In the temporary case, the fault has disappeared before reclosing, so the fuse remains closed. The [static coordination comparison](protection_coordination.md) describes the initial timing relationship; the sequence shows the consequences of the subsequent switching actions.

The **Switches** result provides the final pole states for each case:

| Final state | Permanent B10 | Temporary B10 |
|---|---|---|
| Mid recloser A/B/C | closed / closed / closed | closed / closed / closed |
| B fuse A/B/C | **open / closed / closed** | closed / closed / closed |
| Fault present | 1 | 0 |
| Fault network may be energized | 1 | 0 |

In the permanent case, the network-level **may be energized** flag remains `1` after the B fuse A pole opens; healthy poles and connected portions of the network remain. This flag does not establish whether the faulted conductor is live or dead and must not be used as a safety-isolation indication. Examine the phase and topology results for the modeled state. In the temporary case, the modeled fault is no longer present.

For another example, inspect `T29 three-phase permanent`. The mid recloser trips at approximately 0.10 s and the downstream relay at 0.15 s; their switches open at approximately 0.15 s and 0.20 s, respectively. The downstream trip has already been issued when the upstream switch opens. This sequence provides further context for the negative static margin calculated for the downstream relay and recloser.

### Worked comparison: changing the reclosing interval

The preceding results used a first reclosing interval of 0.5 s. This section continues the same VeraGrid example with a second setting, 0.1 s. The device curves, pickup currents, fault definitions and other settings remain unchanged. The comparison shows how the switching sequence changes.

#### Setting up the comparison in VeraGrid

1. Open the supplied project and run **Protection operation sequence**, as described in the preceding worked example. The original run is the reference case.
2. Use **File → Save As** to create a separate working copy. Keep the original project and its results for comparison.
3. In the working copy, double-click the **Mid recloser** tag on the schematic to open its editor. In its properties, change the first reclosing interval, `interval_1`, from **0.5 s** to **0.1 s**. Leave the fast and delayed curves, pickup settings and second interval unchanged. Save the project.
4. Run **Protection operation sequence** again. The study runs all its active cases. Select the completed study in the Results tree and use the **Protections** tab to inspect the cases described below.

The interval is measured from the switch opening, whereas the event timeline is measured from the beginning of the fault. In both runs, the initial trip and opening occur at approximately 0.10 s and 0.15 s. The expected first reclose is therefore at 0.15 + 0.50 = **0.65 s** in the reference run and at 0.15 + 0.10 = **0.25 s** in the second run.

#### Operation-sequence results

In the **Protections** tab, expand each B10 sequence case and select **Events** to read the event table. The case timeline remains visible above the table; select **Switches** for the final pole states. The following values are from runs of the supplied example; times are measured from fault inception.

| Event or outcome | Temporary fault, 0.5 s interval | Temporary fault, 0.1 s interval | Permanent fault, 0.5 s interval | Permanent fault, 0.1 s interval |
|---|---:|---:|---:|---:|
| Recloser trip | 0.10 s | 0.10 s | 0.10 s | 0.10 s |
| Recloser opens | 0.15 s | 0.15 s | 0.15 s | 0.15 s |
| First reclose | 0.65 s | 0.25 s | 0.65 s | 0.25 s |
| Assumed fault clearing | 0.30 s | 0.30 s | Does not clear by assumption | Does not clear by assumption |
| B fuse phase A opens | Does not open | Does not open | 0.90 s | 0.50 s |
| Final B fuse A/B/C | closed / closed / closed | closed / closed / closed | open / closed / closed | open / closed / closed |

With the 0.5 s interval, the temporary fault disappears while the recloser is open. With the 0.1 s interval, the recloser closes at 0.25 s, before the specified fault clearing at 0.30 s. In the calculated sequence the temporary fault then clears without a B fuse opening. In the permanent cases, the fault remains after reclosing and the A pole of the B fuse opens; the shorter interval brings that operation forward from approximately 0.90 s to 0.50 s.

This comparison depends on the modeled fault-clearing assumption and the device settings. It should not be interpreted as a prediction that all temporary faults clear in 0.30 s or that a particular reclosing interval is suitable for equipment in service. Other fault locations, source conditions, equipment ratings and protection requirements would need to be examined in a practical study.

#### Reading and preserving the results

In the **Protections** tab, sequence results are grouped by case. Selecting a case displays its timeline above the table; its event, target, fault-state and switch reports are available in the case tree.

Saved study results represent the settings used when they were calculated. To retain the two runs for later comparison, enable **Settings → File → Save results in .veragrid files** before saving the reference and changed projects separately. When reopening a project, use **Results → Saved results in this file**, expand the saved session, right-click the desired study and select **Load results from disk**. If a setting changes, run the study again before interpreting its effect.


## When to use the study

- Check which relay, recloser or fuse operates first for a defined fault.
- Follow breaker opening, successive recloser shots, lockout and fault clearing.
- Compare permanent and temporary faults at the same location without duplicating the electrical fault definition.
- Inspect final switch-pole states and whether the fault remains present and potentially energized.
- Compare different sets of participating protection devices through reusable groups.

A sequence shows only the scenarios you have declared. It does not automatically discover all possible faults,
dispatches, topology states or protection settings.

## The data model

A project contains electrical devices, short-circuit events and protection sequence cases. The device configuration
belongs to the relay, recloser or fuse. A case supplies the assumptions for one run:

| Database property | Meaning |
|---|---|
| Name and active | Identify and enable the case. Inactive cases are not run. |
| Fault | Reference to an existing short-circuit event. The bus, method, phases and impedance remain on that event. |
| Temporary fault | If false, the fault stays present until switching isolates it. If true, it disappears at the clearing time. |
| Clearing time | Nonnegative finite seconds from fault inception; used only for a temporary fault. Zero is permitted. |
| Group | Optional protection device group. If empty, all active relays, reclosers and fuses participate. |

![VeraGrid database showing the example sequence cases](figures/protection/sequence_cases.png)

A case must reference a short-circuit event belonging to the circuit. An inactive fault is reported as skipped.
If a case has an invalid or missing fault, missing devices or incompatible switch settings, it is reported as failed;
other cases still run. Use a unique, descriptive case name, although the persisted case ID distinguishes cases even
when names are duplicated.

### Reusing a device group

Add a **Protection device group** and one or more **Protection group members** in the database. Each active member
references its group and one relay, recloser or fuse. Assign that group to any number of cases. Inactive members and
inactive devices do not participate. A group with no active devices, an invalid reference or duplicate active
membership of the same device causes that case to fail; no device is silently substituted.

Leave the group empty on the **case**, not on the member, to use all active protections. Selecting a group is useful
for explicitly limiting the modeled protection; it is not normally necessary to enumerate every device. The database
blocks deletion of referenced faults, groups and protection devices until their case or membership references are
removed.

The monitored branch and terminal of a protection device identify the electrical quantities it measures. Its
controlled switch identifies what it opens. These can be different branches. A sequence case is not a
primary/backup coordination pair: every participating device may act during the sequence.

## How a batch runs

1. VeraGrid reads all active sequence cases from the project. Each case uses its referenced fault and device group,
   or all active protection devices when no group is selected.
2. A matching, successful short-circuit study is reused. If the needed study is missing or its electrical snapshot is
   stale, the driver calculates the required prefault power flow and short-circuit study with its configured options.
   A mixture of sequence-domain and phase-domain events requires both corresponding prefault power flows.
3. Each case starts from the original circuit and original solved fault. Case settings, switches, relay timers and
   recloser shots do not carry over from one case to another.
4. The driver advances time to the next protection or fault event. When a switch changes, it recalculates the copied
   circuit's prefault state and, if needed, its fault currents and voltages. The next decisions use those values.
5. VeraGrid records the trace and final state for each case in one results object. A failed case has its own status
   and diagnostic. Progress is reported through the normal driver interface; cancellation is checked between cases.

A temporary fault's clearing time is independent of device trips. A permanent fault can become electrically isolated
when switches open: **fault present** and **fault network may be energized** are distinct final-state indicators.
The original project's switch states are not changed by the study.

A case status of **success** means that the sequence was calculated; it does not mean that the protection scheme
is coordinated or that the fault was cleared. Inspect the events and final states.

The short-circuit and power-flow calculations can fail independently of protection settings. The case report and log
must be checked: an absent event or an unavailable state is not evidence that a case passed. When the batch fault study
contains an error, the relevant fault is recalculated separately so another fault's error does not automatically
invalidate a successfully solved case.

## Timing and equipment behavior

### Relays

Each enabled element evaluates the measured current, voltage, direction, power or impedance against its settings.
Time-current curves can be tabulated or use supported analytical modes. The relay accumulates operation according to
the configured timing and reset behavior as electrical conditions change. When a trip occurs, the configured
breaker time contributes to the switch-opening time. The trace identifies the protection targets that issued trips.

Phase and ground elements can both participate; negative-sequence, voltage, reverse-power, directional and distance
functions depend on their respective settings and available measured quantities. Refer to the
[coordination guide](protection_coordination.md) for units, curves and modeled elements.

### Fuses

A fuse has minimum-melting and optional total-clearing curves. In a phase-domain sequence, each pole accumulates
melting independently. Once a pole melts, its clearing interval is determined from the configured melting and clearing
curves at the melting current. The sequence reports the individual A/B/C pole openings. Fuses require suitable,
separate, initially closed, non-reduced switches with finite nonzero impedance. Sequence-domain faults do not support
individual fuse-pole operation.

### Reclosers

A recloser uses configured fast and delayed characteristics across its shots, breaker opening time, reclosing
intervals and shot/reset settings. It can wait for voltage supervision where configured. The recloser requires a
dedicated controlled switch. Inspect the event trace rather than assuming a successful reclose or lockout from a
static coordination margin.

## Using the interface

1. Create the network, fault events, protection devices and controlled switches. Set each device's monitored branch,
   terminal, pickup, timing and enabled state. The schematic and database both provide access to device settings.
2. In **Database → Protection**, add one **Protection sequence case** per scenario. Select its existing short-circuit
   event. For a temporary fault enable `temporary_fault` and enter `clearing_time` in seconds.
3. Leave `group` empty to use all active protection devices. To restrict devices, create a **Protection device group**,
   add its **Protection group members**, then select the group on each relevant case.
4. Run **Protection operation sequence** from the Simulations menu or Short Circuit toolbar dropdown. No fault or
   device selection dialog is needed at run time. Every enabled case runs.
5. Inspect **Protection sequence cases** for case status and diagnostics, **Protection operation sequence** for
   event times, **Protection sequence final fault state**, and **Protection sequence final switch states**.
6. Select **Protection operation sequence** in the diagram result selector, then select a case in the combinations
   tree. The event, final-state and switch tables filter to the selected case; select **All cases** to restore the
   complete tables. The schematic displays the selected case's final switch states: green/solid for all poles closed, red/dotted for all
   open, and orange/dashed for partial opening. Hover over a switch for the A/B/C state. Selecting results does not
   change the project switches.

![VeraGrid Short Circuit toolbar dropdown with protection studies](figures/protection/short_circuit_menu.png)

Protection tags on the schematic are draggable and saved per diagram. Double-click a tag to edit the device. The
blue dotted line identifies its monitored terminal; the orange dashed line identifies the controlled switch when it
is present in the schematic.

## Worked example: permanent and temporary fault

Open {download}`Fuse and recloser feeder <../../examples/protection/fuse_recloser.veragrid>`. It has a recloser on
its own switch, a downstream fuse on another non-reduced switch, and phase-domain fault events. It includes three
active cases: a permanent phase-A-to-ground fault, a permanent three-phase fault and the same phase-A fault with an
independent clearing time of 0.30 s.

Run the sequence once and inspect the case report. For the supplied phase-A permanent case, the recloser trips at
approximately 0.08 s, opens at 0.11 s, recloses at 0.61 s and the A fuse pole opens at approximately 0.85 s. In the
0.30 s temporary case, the fault disappears before reclosing and the fuse poles remain closed. The exact trace depends
on the circuit and solver settings. The phase-domain three-phase case is a separate result, not a continuation of the
phase-A case.

The companion {download}`Relay coordination feeder <../../examples/protection/relay_coordination.veragrid>` contains
three sequence-domain fault cases. The supplied projects are examples and their device curves are not equipment
recommendations. `examples/protection/build_examples.py` builds both projects.

## Results and persistence

| Result type | Contents |
|---|---|
| `ProtectionSequenceCasesReport` | Every enabled case, its fault, success/skipped/failed/cancelled status, diagnostic, clearing assumption and final fault state. Permanent clearing time is zero and the temporary-fault flag is false. |
| `ProtectionSequenceReport` | Ordered event labels and times in seconds, identified by case and fault. |
| `ProtectionSequenceFinalState` | Fault presence and possible energization per case; Unavailable states are zero and the final-state-known flag is false. |
| `ProtectionSequenceSwitchStates` | Final A/B/C switch states for each case; `1` is closed and `0` is open. |

`ProtectionSequenceResults` additionally stores `case_idtags`, `case_fault_idtags`, `case_names`,
`case_fault_names`, `case_group_idtags`, `case_status`, `case_errors`, `case_clearing_times`, `case_temporary_fault`, `case_fault_states` and `case_state_valid`.
`participant_case_indices` and `participant_device_idtags` retain the resolved device set for each case. The arrays
`event_case_indices` and `switch_case_indices` associate flattened trace and switch rows with the case index;
`event_device_idtags`, `event_switch_idtags` and `switch_idtags` retain equipment identity. Names are for display;
use the full IDs and case indices for reliable programmatic joins. Display labels abbreviate IDs to eight characters.

Save the project together with study results through the normal VeraGrid session mechanism to reopen both definitions
and reports. Older saved single-sequence reports are displayed as a **Legacy sequence** case when loaded; their
original unsaved case parameters and device IDs cannot be reconstructed. Legacy in-memory single-fault driver calls
remain supported for existing scripts, but new applications should declare database cases and run a batch.

## Python API

The example below opens the native feeder, replaces its default sequence cases with two cases for the same fault,
and runs both using a configured short-circuit driver shell. It is safe to change this loaded circuit: it is only
saved if you explicitly call a save function.

```python
from pathlib import Path
from VeraGridEngine.api import (
    FileOpen, DeviceType, PowerFlowOptions, ShortCircuitOptions, ShortCircuitDriver,
    ProtectionSequenceCase, ResultTypes,
)
from VeraGridEngine.Simulations.ProtectionCoordination.protection_sequence_driver import ProtectionSequenceDriver

path = Path("examples/protection/fuse_recloser.veragrid")
grid = FileOpen(str(path)).open()
for case in grid.get_elements_by_type(DeviceType.ProtectionSequenceCaseDevice):
    case.active = False

fault = grid.short_circuit_event[0]  # Phase A to ground, already configured in the example.
grid.add_element(ProtectionSequenceCase(name="Permanent", fault=fault))
grid.add_element(ProtectionSequenceCase(name="Temporary 0.30 s", fault=fault,
                                        temporary_fault=True, clearing_time=0.30))

fault_study = ShortCircuitDriver(grid=grid, options=ShortCircuitOptions(),
                                 pf_options=PowerFlowOptions(), pf_results=None, pf_results3ph=None)
study = ProtectionSequenceDriver(fault_study)
study.run()
print(study.results.mdl(ResultTypes.ProtectionSequenceCasesReport).to_df())
print(study.results.mdl(ResultTypes.ProtectionSequenceReport).to_df())
print(study.results.mdl(ResultTypes.ProtectionSequenceSwitchStates).to_df())
if study.logger.has_errors():
    print(study.logger)  # Other cases can still have succeeded.
```

To restrict a case to a reusable group, create membership records before assigning the group:

```python
from VeraGridEngine.api import ProtectionDeviceGroup, ProtectionGroupMember

group = ProtectionDeviceGroup(name="Feeder protections")
grid.add_element(group)
for device in grid.get_elements_by_type(DeviceType.RecloserDevice):
    grid.add_element(ProtectionGroupMember(group=group, device=device))
for device in grid.get_elements_by_type(DeviceType.FuseDevice):
    grid.add_element(ProtectionGroupMember(group=group, device=device))

grid.add_element(ProtectionSequenceCase(name="Grouped permanent fault", fault=fault, group=group))
```

`ProtectionSequenceDriver(fault_study)` reads the active cases from the grid when run. Passing explicit `relays` and
`fault_index` invokes the legacy single-case interface; that interface does not automatically read case declarations.
The reusable `simulate_relay_trips` and `simulate_phase_trips` functions are lower-level study helpers, not persistent
devices.

## Limits and troubleshooting

- **No cases:** add and enable cases in the database before launching the GUI action. A fault definition by itself is
  not a sequence case, because the same fault may have multiple clearing and device-group assumptions.
- **Failed prerequisite:** inspect the case report and log. Use converged prefault solutions, valid fault definitions,
  finite circuit values and appropriate source impedances. The supported switching path uses bus faults.
- **Fuse/phase mismatch:** fuse-pole sequences require phase-domain faults and suitable finite-impedance switches.
  Grouping the relevant devices explicitly can prevent an unrelated fuse from being included in a sequence-domain case.
- **Fault methods:** sequence and phase cases can coexist in a batch; each switching recalculation solves the selected
  case's method. Unsupported fault methods or invalid phase/type combinations are reported for that case.
- **Approximations:** the model does not fully simulate waveform transients, CT saturation, communication, breaker
  failure, detailed arcs or vendor-specific logic. Fuse arc duration is set from the current at melting. Verify all
  results and settings against the actual equipment and study requirements.


### Inspecting protection results

Select the completed protection study in the results tree to open the **Protections** tab. Its left-hand tree organizes the study by case; coordination cases are grouped by fault and protection pair. Select a case to see its status and details below its plot. Expand the case and choose a report to change the table while retaining the plot. Drag the separators to resize the tree, plot and table. The plot toolbar saves PNG or SVG images, controls zoom and restores the full view.

For an operation sequence, the case contains its event log, event targets, final fault state, final switch pole states and participating devices. Each target has its own row and references the event number. Event times are relative to the selected case. New studies retain the event action and targets separately; older saved studies show their original event label when those fields were not stored.


### Event timeline

In the **Protections** results tab, select a sequence case. Its event timeline appears above the table and remains visible while its reports are selected. The horizontal axis is elapsed time from that case's fault inception. Lanes identify protection devices, operated switches and the fault; marker colours distinguish fault inception and event actions. Hover over a marker to inspect its action, time and targets. Cases are independent, and their times do not share a global clock. This is a discrete-event plot, not a current or voltage waveform.

![Selected protection case with its discrete event timeline](figures/protection/zero_to_hero_60/sequence_timeline_zoom.png)
