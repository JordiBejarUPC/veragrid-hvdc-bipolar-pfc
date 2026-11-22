# 🛡️ Protection Coordination

Protection coordination studies how protective devices respond to faults and whether the device closest to a fault
clears it before its backup operates. VeraGrid provides two complementary studies:

- **Protection coordination** compares the active database primary/backup pairs for all declared short-circuit
  events, using their calculated currents and voltages.
- [Protection operation sequence](protection_sequence.md) runs every active database sequence case. Each case
  simulates one fault independently, changing switches on a copied circuit and recalculating after switching.

The two studies answer different questions. The first is useful for screening settings across many faults. The second
shows how a specific fault, breaker openings, fuse pole operations and reclose attempts interact over time.

## From zero to hero: coordination on a 60-bus feeder

This worked chapter starts with the network and device data, enters the B10 fault and coordination pair in VeraGrid, and interprets the calculated grading margins and time-current plot. The supplied project contains all entries; no prior protection-study experience is required. Its settings are illustrative, and several comparisons deliberately fail their grading criterion.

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

Between the tabulated points, VeraGrid interpolates the curves logarithmically. Above the final point, it retains the final tabulated time. A curve must be interpreted together with its pickup, time multiplier, enabled elements, controlled switch and breaker time. Further details are given in the protection-model sections later in this document.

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
| **Protection → Protection coordination pair** | B fuse / recloser | Refers to the fuse as primary and the recloser as backup, with a 0.30 s minimum margin |
| **Protection → Protection sequence case** | B10 phase A-ground permanent; B10 temporary, clears at 0.30 s | Two cases referring to the same fault, with different assumptions about its duration |

These are separate objects with separate purposes. The switch is part of the electrical network; the protection device monitors a branch and identifies the switch it operates. A fault event describes the disturbance. A coordination pair identifies two protection devices to compare, while a sequence case refers to a fault and describes the assumptions for a switching simulation. Changing one object can therefore affect several studies that refer to it.

![VeraGrid database showing the five protection coordination pairs](figures/protection/zero_to_hero_60/database_coordination_pairs.png)

The figure shows **Protection → Protection coordination pair** selected. Each row is one pair, with separate columns for its primary device, backup device, minimum margin and active state. The object identifier identifies a stored object; the names and references are more useful for following this example.

#### Entering the B10 coordination data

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

##### Step 5: create the coordination pair

1. Select **Protection → Protection coordination pair**. If the pair is absent, use **Add new object**; otherwise select the existing `B fuse / recloser` row.
2. Set the `name` to `B fuse / recloser`. Select `Lateral B fuse` for `primary` and `Mid recloser` for `backup`. Enter **0.30 s** for `minimum_margin` and check `active`.
3. Save the project. The coordination-pair table below gives the equivalent primary and backup references for the other four pairs.

The primary and backup fields assign roles **for this comparison**. For a fault on lateral B, the fuse is the local device and the upstream recloser is the device being compared as backup. The 0.30 s value is a grading criterion used to judge the calculated difference in times. Changing it changes the decision threshold; it does not alter either device's curve or switching behaviour.

A **fault definition** describes the location and type of a fault. A **sequence case** uses that fault and adds assumptions about what happens to it. For example, the same B10 fault is used in two cases: one where it remains present and another where it disappears after 0.30 s.

The project contains four active bus faults. Inspect the short-circuit event definitions in the database: each uses the phase method, a fault resistance of 0.005 p.u. and zero fault reactance:

| Name | Faulted bus | Fault type | Phases |
|---|---|---|---|
| A10 three-phase | `A10` | Three-phase to ground (`LLLG`) | `abc` |
| B10 phase A-ground | `B10` | Phase to ground (`LG`) | `a` |
| C10 phase A-ground | `C10` | Phase to ground (`LG`) | `a` |
| T29 three-phase | `T29` | Three-phase to ground (`LLLG`) | `abc` |

The phase-domain method represents the three phases separately, allowing the study to follow an individual fuse pole. In each definition, the faulted device is a bus. The phase-to-ground cases use phase A; the three-phase cases involve A, B and C.

#### Coordination pairs

In **Database → Protection**, open the **Protection coordination pairs** table. It contains these active pairs, each with a required minimum margin of 0.30 s:

| Pair name | Primary | Backup |
|---|---|---|
| A fuse / head | Lateral A fuse | Head relay |
| B fuse / recloser | Lateral B fuse | Mid recloser |
| C fuse / downstream | Lateral C fuse | Downstream relay |
| Downstream / recloser | Downstream relay | Mid recloser |
| Recloser / head | Mid recloser | Head relay |

These pairs specify which devices VeraGrid compares. The study evaluates every pair against every fault; the network topology must therefore be considered when judging whether a particular comparison is meaningful.

### Protection coordination

#### Principle of the calculation

For each fault, VeraGrid calculates how the devices in each pair respond. For the comparisons in this example, it uses:

$$
\text{margin} = t_{\rm backup\ operation} - t_{\rm primary\ clearing}.
$$

For a relay used as the primary device, clearing time includes its operating time and breaker time. For a fuse, it is the modeled fuse clearing time. The backup term is the device's operating time; its breaker opening time is not added to this particular margin. A positive margin means the calculated backup operation occurs after primary clearing. The pair meets the specified criterion when the margin is at least **0.30 s**. Other reports provide fuse-pair and phase-specific comparisons; see the protection-model reference later in this document for their definitions.

The comparison is called **static** because no breaker opens while the two times are compared. For example, the recloser’s first fast operation can be compared with the fuse’s response to the original fault. The sequence study is needed to examine subsequent opening and reclosing operations.

#### Running the study in VeraGrid

1. Open your working copy of the example project.
2. On the **Short Circuit** toolbar dropdown, select **Protection coordination**. The same action is also in the simulation menu. There is no run-time fault selection: active database definitions are used.
3. Wait for the study to finish and inspect its log and case statuses. Four faults × five pairs give **20 attempted comparisons**. In the supplied model all 20 have execution status `success`.
4. In the Results tree select **Protection coordination**. In the **Protections** tab, expand a fault, then a pair. The time-current diagram appears above the table for the selected pair. Select **Coordination** for the numerical comparison. Use the individual result's **Availability** child when a value is uncertain.

A `success` status means VeraGrid completed the calculation; it does not mean the pair passed the coordination check. Also look at the availability information in the result tree. An unavailable time is displayed as zero, but that zero does not mean the device tripped instantly or that the pair passed.

#### Example: a positive coordination margin

Select `A10 three-phase → A fuse / head`. For the supplied model, approximately:

| Quantity | Result |
|---|---:|
| A fuse phase current | 10,634 A |
| Head relay phase current | 10,692 A |
| A fuse clearing time | 0.12 s |
| Head relay operating time | 0.60 s |
| Margin | $0.60 - 0.12 = 0.48$ s |
| Required margin | 0.30 s |
| Decision | Coordinated for this fault and these settings |

For this fault, the backup relay operates 0.48 s after the fuse clears in the static comparison. Since 0.48 s exceeds the required 0.30 s, the pair meets the specified criterion. The devices measure slightly different currents because they are at different locations in the network. The result applies to this fault and these operating conditions; other faults and source conditions must also be examined.

#### Example: a negative coordination margin

Select `B10 phase A-ground → B fuse / recloser`. The B fuse sees approximately **4,670 A** and its modeled clearing time is **0.25 s**. The recloser's fast backup operation is **0.10 s**:

$$
0.10-0.25=-0.15\ \mathrm{s}<0.30\ \mathrm{s}.
$$

The pair therefore fails the 0.30 s grading check for the first shot. Here that is deliberate: the recloser is set to act before the fuse. Whether this fuse-saving arrangement is acceptable depends on what happens during the rest of the sequence, as well as on equipment limits and the design objectives. The [operation-sequence study](protection_sequence.md) examines the subsequent switching.

![VeraGrid B10 time-current coordination plot](figures/protection/zero_to_hero_60/coordination_curve.png)

The diagram uses logarithmic scales: current increases from left to right and operating time from bottom to top. Blue represents the B fuse clearing characteristic; orange represents the recloser's phase and ground characteristics. Solid and dashed lines distinguish the displayed curves. The markers identify the calculated operating points for the selected fault; hover over a marker to read its value. At this operating point, the fast recloser is below the fuse curve, consistent with its shorter operating time.

The title reports the calculated and required margins. Curves are saved with the study results, so editing a device later does not change the saved plot. For older results that do not contain curves, a labelled fallback uses the current settings.

#### Additional comparisons

| Selected fault and pair | Primary clear (s) | Backup operate (s) | Margin (s) | Interpretation |
|---|---:|---:|---:|---|
| `C10` / C fuse–downstream | 0.12 | 0.15 | 0.03 | Both operate, but 0.03 s is less than 0.30 s |
| `T29` / downstream–recloser | 0.20 | 0.10 | -0.10 | The fast upstream recloser acts before the downstream relay clears |
| `B10` / recloser–head | 0.15 | 0.60 | 0.45 | The head provides the specified margin for this fault |
| `B10` / A fuse–head | unavailable | 0.60 | unavailable | A is on a different lateral; this is not a meaningful pass |

The study also evaluates the downstream relay against the B10 fault, although B10 is upstream of that relay. This illustrates why the current path and intended protection zone must be checked before interpreting a numerical comparison. A calculated response to current outside the intended zone does not establish that a device provides suitable backup. A practical study would also consider source-strength limits, fault resistances and network operating states beyond the four examples here.

#### Effect of the reclosing interval on the static result

The initial coordination result can also be compared with a run in which the mid recloser's first interval is reduced from 0.5 s to 0.1 s. In a working copy of the project, open the recloser editor from its schematic tag, change `interval_1` in the properties and rerun **Protection coordination**. Leave the fault, pickups and device curves unchanged. In the **Protections** results tab, open `B10 phase A-ground → B fuse / recloser → Coordination` for both runs:

| Result | First interval 0.5 s | First interval 0.1 s |
|---|---:|---:|
| B fuse clearing time | 0.25 s | 0.25 s |
| Recloser fast operating time | 0.10 s | 0.10 s |
| Margin | −0.15 s | −0.15 s |
| Required margin | 0.30 s | 0.30 s |

The interval governs an action after the first opening. It does not change the initial fault current or the curves used in this comparison, so the calculated static margin is unchanged. The [operation-sequence chapter](protection_sequence.md) follows the subsequent switching for both intervals.


## Example Projects

Two native VeraGrid projects accompany this guide. Download a project and open the `.veragrid` file in VeraGrid:

- {download}`Relay coordination feeder <../../examples/protection/relay_coordination.veragrid>` — two relays, a
  stored primary/backup pair, a schematic and three sequence-domain faults.
- {download}`Fuse and recloser feeder <../../examples/protection/fuse_recloser.veragrid>` — a fast/slow recloser, a
  downstream fuse, a schematic and two phase-domain faults.

The projects contain **settings, fault definitions and sequence cases**. Running a protection study prepares the
required power-flow and short-circuit results when necessary. Their settings are illustrative and are not intended for a real installation. The examples
can be regenerated with `examples/protection/build_examples.py` in the VeraGrid repository.

This implementation is a **steady-state proof of concept**. Its devices, settings, drivers and user interface are
native to VeraGrid. Some characteristics follow OpenDSS models and reference curves, but no OpenDSS installation or
file import is involved. It is not an electromagnetic transient simulation or a complete model of any particular
manufacturer's relay.

## Protection and selectivity

A fault produces currents and voltages different from the normal operating condition. A protective relay measures
these quantities and, if its settings are met, issues a trip. A breaker then takes a further time to open. A fuse
instead melts and interrupts current in the affected pole. A recloser can open a circuit and close it again after a
configured interval to see whether the fault has disappeared.

Consider a radial feeder with an upstream breaker and a downstream breaker:

```text
Source ── Backup breaker ── feeder ── Primary breaker ── Fault
              │                            │
         Backup relay                 Primary relay
```

For a fault beyond the primary breaker, both relays may detect the fault. **Selectivity** means that the primary
clears it first, leaving the upstream part of the feeder in service. The backup should operate if the primary fails to
clear the fault. This is assessed over a range of fault locations and currents, not just at one selected operating
point.

For a comparison in VeraGrid, the grading margin is

$$
\Delta t = t_{\mathrm{backup,operate}} - t_{\mathrm{primary,clear}}.
$$

The primary clearing time includes its breaker opening time for a relay, or total clearing time for a fuse. The
backup time is its trip time for a relay, or melting time for a fuse. The pair passes the configured minimum margin
when $\Delta t$ is at least that margin. A negative margin means that, under the unchanged-fault comparison, the backup
starts operating before the primary has cleared.

For example, if the primary trips at $0.20$ s and its breaker opens $0.05$ s later, its clearing time is $0.25$ s.
If the backup trips at $0.60$ s, the margin is $0.60 - 0.25 = 0.35$ s. It passes a minimum requirement of $0.30$ s.
The appropriate margin in an actual protection scheme depends on equipment and engineering requirements; VeraGrid
compares against the value supplied by the user.

## The Protection Model

### Persistent objects

| Object | Purpose | Important references |
|--------|---------|---------------------|
| `OvercurrentRelayDevice` | Relay with current, voltage, power, directional and distance elements | Monitored branch and optional controlled switch |
| `FuseDevice` | Per-phase minimum-melting and total-clearing characteristics | Monitored branch and optional controlled switch |
| `RecloserDevice` | Relay with fast and delayed shots, reclosing and lockout | Monitored branch, controlled switch and optional voltage-supervision bus |
| `ProtectionCoordinationPair` | Stored primary/backup relationship and required margin | Two distinct protection devices |

The relay class name reflects its original overcurrent role. Its optional ANSI elements include 46, 27, 59, 32R, 47,
67 and 21. A recloser inherits those relay settings and adds shot and reclose settings. Each device has an `active`
setting; inactive devices are not offered as active participants in a study.

### Monitored branch and controlled switch

The `device` reference identifies the branch whose terminal quantities are measured. `terminal_to=False` selects the
from terminal and `terminal_to=True` selects the to terminal. The `breaker` reference identifies the switch operated
by the device. These can be different branches. For example, a relay can measure a line and trip a switch connected
to it.

A static coordination comparison can evaluate a device without a controlled switch, but a switching sequence needs
one for each selected device. Several ordinary relays may share a controlled breaker. A recloser or a fuse used in a
sequence needs its own controlled switch. Choose the monitored terminal and current direction carefully, especially
for reverse-power, directional and distance elements.

Protection devices and stored pairs are saved with a native VeraGrid project. The application protects referenced
objects from deletion: remove or reassign the protection reference before deleting a monitored branch, breaker or
voltage-supervision bus. A coordination pair also prevents deletion of its primary or backup device until the pair is
removed or changed.

### Curves are part of the device settings

Time-current and time-voltage curves are embedded data in the owning device. They are edited in the device editor
and saved with it. The curve points are not separate network devices or live measurements. Study calculations use
those settings together with solved electrical quantities; they do not require state-estimation measurement devices.

## Inputs and Electrical Quantities

A coordination study requires:

1. A circuit with source impedances, branch parameters, nominal voltages and the protection devices to be evaluated.
2. Suitable power-flow and short-circuit settings for the declared events.
3. One or more short-circuit events.
4. At least one primary/backup pair.

The short-circuit calculations themselves are described in [Short-Circuit](short_circuit.md). Coordination supports
solved sequence-domain and phase-domain **bus faults**. The phase-domain method is required to simulate individual
fuse poles opening in an operation sequence.

VeraGrid verifies that the fault results correspond to the current electrical snapshot and declared fault events.
The batch reuses a matching short-circuit study or prepares the necessary power-flow and short-circuit studies when
missing or stale. A failed or unsolved fault is not a valid coordination result; each case status and the study log
record failures.

### Current and voltage bases

Current settings are primary amperes. For a three-phase system with base power $S_{\mathrm{base}}$ in MVA and terminal
nominal line-to-line voltage $V_{\mathrm{nom}}$ in kV, the current base is

$$
I_{\mathrm{base}} = \frac{1000 S_{\mathrm{base}}}{\sqrt{3}\,V_{\mathrm{nom}}}\quad\text{A}.
$$

At the monitored terminal, the reported phase current is the largest phase-current magnitude. The ground element
uses the magnitude of the **phasor sum**, not the sum of magnitudes:

$$
I_{\mathrm{phase}} = \max(|I_a|, |I_b|, |I_c|), \qquad
I_{\mathrm{residual}} = |I_a + I_b + I_c| = |3I_0|.
$$

Negative-sequence current is $|I_2|$. A balanced three-phase fault can have high phase current and nearly zero
residual and negative-sequence current. Therefore, a ground or negative-sequence element should not be expected to
operate simply because a phase element does.

Voltage thresholds are per unit on the monitored terminal's voltage base. Distance reach impedances are in primary
ohms; reverse active power is in kW. Time settings and reported operation times are in seconds.

## Overcurrent Characteristics

The relay has independently enabled phase and ground elements. Each has a pickup, a timing mode and its own
settings. The trip decision is the earliest operating enabled element; breaker opening adds `breaker_time` to the
relay trip time. The results retain the individual element times so that the cause of operation can be examined.

### Definite time and instantaneous elements

For definite time, the corresponding element operates at its configured delay when its measured current is at or
above pickup. Below pickup it does not operate. Phase and ground instantaneous pickups are optional: a zero setting
disables the corresponding instantaneous element. The implementation uses a fixed $0.01$ s instantaneous element
time and selects it if it is faster than the timed element. For a recloser, the instantaneous stage is used on the
first shot.

### Tabulated inverse-time curves

For a tabulated curve, the horizontal coordinate is the current multiple

$$
M = \frac{I}{I_{\mathrm{pickup}}}.
$$

The points must have strictly increasing positive current multiples and positive times. Between two points
$(M_1,t_1)$ and $(M_2,t_2)$, VeraGrid interpolates on logarithmic axes:

$$
\log t = \log t_1 + \frac{\log M - \log M_1}{\log M_2 - \log M_1}
             (\log t_2 - \log t_1).
$$

The resulting time is multiplied by the element's time multiplier. Below the first point the curve does not operate;
above its last point the last time is held. For example, the curve `[(1, 100), (10, 1)]` gives 10 s at
$M=\sqrt{10}$. Presets can provide starting points, but they remain editable device settings and must be checked
against the actual equipment curve.

### Analytical IEC and IEEE curves

The analytical modes implement the form

$$
t = T\left(\frac{A}{M^p - 1} + B\right), \qquad M > 1,
$$

where $T$ is the time multiplier or time dial. At or below pickup the analytical inverse element does not operate.
The implemented coefficients are:

| Mode | $A$ | $p$ | $B$ |
|------|----:|----:|----:|
| IEC standard inverse | 0.14 | 0.02 | 0 |
| IEC very inverse | 13.5 | 1 | 0 |
| IEC extremely inverse | 80 | 2 | 0 |
| IEC long-time inverse | 120 | 1 | 0 |
| IEC short-time inverse | 0.05 | 0.04 | 0 |
| IEEE moderately inverse | 0.0515 | 0.02 | 0.114 |
| IEEE very inverse | 19.61 | 2 | 0.491 |
| IEEE extremely inverse | 28.2 | 2 | 0.1217 |

### Reset and accumulated operation

An operation sequence carries independent phase and ground operating fractions between changes in current. During
an interval with a constant operating time $t_{\mathrm{op}}$, the fraction advances by
$\Delta t/t_{\mathrm{op}}$. The stage trips when its fraction reaches one. If current changes after another breaker
opens, the remaining fraction is evaluated using the new current and operating time.

The phase and ground inverse stages can reset instantaneously or use an electromechanical reset model. The latter can
use a user-supplied full-travel reset curve below pickup, a configured zero-current reset time, or the implemented
IEC/IEEE reset value for an analytical curve. A tabulated inverse-time element needs a positive reset time or a reset
curve; a definite-time element does not support electromechanical reset. The reset curve holds its nearest endpoint
outside its tabulated range until pickup. This is a simplified integral timing model; it is not a detailed simulation
of a physical relay mechanism.

## Other Relay Elements

Each element must be enabled and configured on the relay. Its operating time competes with other enabled elements.
The table identifies the principal settings; the device editor exposes the full list.

| Function | Settings and operating principle |
|----------|----------------------------------|
| **46: negative-sequence current** | `negative_pickup`, `negative_base_current`, `negative_i2t`, `negative_delay`. At or above pickup, a positive delay gives definite-time operation. A zero delay uses the $I_2^2t$ characteristic below. |
| **27: undervoltage** | `undervoltage_pickup`, `undervoltage_delay` or `undervoltage_curve`. Uses the lowest monitored phase-voltage magnitude. |
| **59: overvoltage** | `overvoltage_pickup`, `overvoltage_delay` or `overvoltage_curve`. Uses the highest monitored phase-voltage magnitude. |
| **47: negative-sequence voltage** | `negative_voltage_pickup` and `negative_voltage_delay`. Operates at or above the $|V_2|$ pickup. |
| **32R: reverse power** | `reverse_power_pickup` in kW and `reverse_power_delay`. Uses terminal active power with the implementation's entering-the-branch sign convention. |
| **67: directional phase overcurrent** | Low and optional high current boundaries, angles, magnitude boundary, outer and inner timing settings, and optional forward-power blocking. |
| **21: distance** | Positive- and zero-sequence impedance, phase and ground reach multipliers, direction, characteristic and delay; zones 2 and 3 are independently configurable. |

### Negative-sequence current

When the fixed delay is zero, the 46 element uses the configured base current $I_{\mathrm{base,46}}$ and limit $K$:

$$
t_{46} = K\left(\frac{I_{\mathrm{base,46}}}{|I_2|}\right)^2.
$$

It operates only at or above `negative_pickup`. $K$ is the configured per-unit-squared-seconds limit. This model
assumes the measured negative-sequence current is constant over each interval between sequence events.

### Voltage and reverse power

With an empty voltage curve, undervoltage operates strictly below its pickup and overvoltage strictly above its pickup.
With a populated curve, the table supplies **stepped** thresholds and delays and overrides the corresponding definite
pickup and delay. For undervoltage, the first threshold strictly greater than the measured voltage is used; for
overvoltage, the last threshold strictly less than it is used. The voltage plot displays the configured steps and,
when available, markers from solved fault events.

The 32R element sums the phase active powers at the monitored terminal and operates when the resulting power is less
than the negative of its configured pickup. Its direction depends on which terminal is monitored. Verify the sign
using the reported terminal power before relying on the setting.

### Directional overcurrent

The directional element evaluates each phase current relative to its phase voltage. The low boundary defines
pickup; optional high-current and magnitude boundaries distinguish outer and inner operating regions. The regions
can use fixed delays or configured time-current curves. The inner delay can disable the inner region. If enabled,
positive-sequence forward-power blocking prevents operation when the calculated forward-power criterion is met. A
phase with collapsed voltage is not directionally polarized by this model.

Use **Plot directional** to inspect the boundaries and solved-fault markers. Boundary angle, sign convention, pickup
and blocking must be checked together; a magnitude-only time-current plot does not describe this element.

### Distance protection

Distance elements calculate apparent impedance from voltage and current at the monitored terminal. The six loops
are AG, BG, CG, AB, BC and CA. With $Z_1$ and $Z_0$ the configured positive- and zero-sequence impedances, the
implemented ground compensation is

$$
k_0 = \frac{Z_0-Z_1}{3Z_1}, \qquad
Z_{AG} = \frac{V_a}{I_a + k_0(I_a+I_b+I_c)}, \qquad
Z_{AB} = \frac{V_a-V_b}{I_a-I_b}.
$$

The other loops follow the same pattern. Impedances are referred to primary ohms using the monitored terminal base.
Very small loop currents are rejected to avoid numerical division noise. A configured zone trips after its delay if
the loop falls within its characteristic:

- **Rectangular:** the implemented resistance/reactance rectangle extends from zero to the configured complex reach.
- **Mho:** the circle has diameter from zero to the configured complex reach.

Zone 1 is enabled by `distance_enabled`. Zones 2 and 3 can be enabled separately, with their own phase and ground
reach multipliers, direction, delay and characteristic. **Plot distance** shows reaches and fault impedances; plotted
trip times are element times, before breaker delay.

## Fuses

A fuse monitors phase currents individually. Its `rated_current` scales the horizontal axis of its melting and
clearing curves. A minimum-melting curve is required for inverse fuse operation; an optional total-clearing curve
must cover the melting pickup and must not be faster than the melting curve. If the total-clearing curve is empty,
clearing uses the melting time plus the fuse's additional `delay`.

For example, with `rated_current = 100 A`, a curve point at a multiple of 4 is evaluated at 400 A. With a melting
time of 0.20 s, total-clearing time of 0.28 s and extra delay of 0.02 s, the predicted pole clearing time is 0.30 s.
A fuse-pair comparison uses primary total clearing against backup minimum melting, leaving room for the primary fuse
to extinguish the fault before the backup starts melting.

In a phase-domain operation sequence, each pole accumulates melting independently. Once a pole melts, its clearing
interval is latched using the current at melting; the corresponding pole of the controlled switch opens at clearing.
The other poles can remain closed. A fuse-controlled switch must be active, initially closed on all poles,
non-reduced and have finite nonzero impedance. Each fuse in the sequence needs a distinct switch.

## Reclosers

A recloser has the relay elements above plus a sequence of shots. `fast_shots` chooses how many initial shots use
fast phase and ground settings; subsequent shots use delayed curves and multipliers where applicable. The first shot
can also use the instantaneous elements. `reclose_count` permits up to four reclose attempts, with a separate open
interval for each attempt. After an opening with no remaining attempt, the recloser reports **lockout** and remains
open. `reset_time` is the uninterrupted closed time below pickup needed to reset the shot counter.

A simplified sequence for a temporary fault might be:

```text
0.20 s  Relay trips
0.25 s  Breaker opens
0.50 s  Fault disappears
0.75 s  Breaker recloses
```

The configured open interval is measured from opening in this example. With a permanent fault the recloser can trip
again after reclosing. With a temporary fault, the subsequent operation depends on the actual configured fault-clear
time, the recalculated circuit and the remaining element state.

### Voltage-supervised reclosing

When `voltage_reclose_enabled` is enabled, the open recloser waits until the selected bus meets
`voltage_reclose_threshold` before starting the open interval. An empty `voltage_reclose_bus` uses the relay's
monitored branch terminal. `RecloseVoltageMode.AnyPhase` requires any phase to meet the threshold;
`RecloseVoltageMode.AllPhases` requires all three. If the condition is lost while the interval is running, the
pending reclose is cancelled and the interval starts again after restoration. The event trace reports waiting and
restoration.

This supervision is evaluated from the recalculated steady-state scenario. It is not a synchronism-check, live-line /
dead-bus scheme, or a simulation of relay voltage transformer transients.

## Coordination Study

### What is calculated

For every active stored pair and every active declared short-circuit event, the driver evaluates both devices from the
fault result and calculates their operating and clearing times. It then compares the primary clearing time with the
backup operating or melting time. A successful case contributes one row labelled with its fault and pair. With $P$
pairs and $F$ valid solved events there can be $P\times F$ rows. A case that cannot be evaluated is recorded in the case report and the study log; do not assume an absent numeric
row passed.

For two fuses monitoring the same branch terminal, the driver compares corresponding poles. If the two fuses do not
pick up on corresponding phases, an aggregate coordination result is indeterminate. The phase-by-phase fuse-pair
report gives the underlying operation and margins. For other pairs the reported comparison uses conservative
device-level clearing and operating times.

The coordination report assumes the **original fault conditions remain unchanged**. It does not open a primary
breaker and then recalculate what the backup sees. It also cannot establish coordination for scenarios that were not
modelled, such as a missing fault location or a different generation dispatch. Use an operation sequence for the
time-ordered switching interaction and include representative network configurations in the study.

### Interpreting the report

| Column | Meaning |
|--------|---------|
| Primary and backup phase / ground | Maximum phase and residual current at each device, A |
| Primary grading clear | Relay breaker clearing time or, for the conservative fuse fallback, the last operating fuse-pole clearing time, s |
| Backup grading trip or fuse melt | Backup trip time or minimum melting time, s |
| Margin | Backup operating time minus primary clearing time, s |
| Required margin | User-specified minimum margin, s |
| Coordinated | `1` when the calculated margin meets the requirement, `0` when it does not |

An unavailable operating time or margin is stored as zero and is not a pass. It can mean that an element did not pick up, a corresponding fuse phase did not operate, or a result was unavailable. Check the availability flags, pickup assessment and element-specific reports.

## Related study: operation sequence

[Protection operation sequence](protection_sequence.md) evaluates declared event scenarios, switches protection
on copied networks and recalculates after switching. It answers different questions from the static margins here.

## Using the Interface

### Create and edit protection devices

1. Open or create the circuit and its schematic. Model the switches that devices should operate.
2. Right-click a supported branch and select **Add overcurrent relay**, **Add fuse** or **Add recloser**. Alternatively,
   use the **Protection** entries in the object database.
3. Set the monitored branch and terminal, controlled switch and active state. Configure the required elements and
   breaker time. For a recloser, configure the shots, intervals and any voltage-supervision settings.
4. In the relay curve editor, choose a characteristic from the dropdown and enter its points. The plot previews
   the table, including unapplied edits. Current curves use logarithmic current-multiple and time axes; voltage curves
   show stepped voltage-time characteristics. Drag the separator to resize the plot and table. Optionally load a
   preset, then apply the curves. Analytical timing modes are configured in the properties and are not previewed here.
   Fuse melting and total clearing curves are separate tables.
5. Save the circuit. Each protection device has its own labelled schematic symbol. Double-click it to edit the
   device, or right-click it to edit or delete it. Drag a symbol to reposition it; the placement is saved per diagram
   and follows its monitored terminal. The database also exposes the device properties.

The blue dotted connection points to the monitored branch terminal; the orange dashed connection points to the
controlled switch when it is present in the diagram. These are functional links, not electrical conductors or
explicit current-transformer wiring. Hover over a symbol for its monitored branch, terminal and controlled switch.
Inactive devices are shown in grey. Function numbers use IEEE C37.2 conventions; the boxes are VeraGrid symbols,
not a claim of IEC 60617 compliance.

The following screenshot is the schematic saved in the relay coordination example. The two switch symbols carry the
primary and backup relays. The fault events are defined separately in the project.

![VeraGrid schematic of the relay coordination feeder](figures/protection/schematic.png)

The relay editor below shows the primary relay's tabulated phase curve. The first column contains multiples of the
relay pickup, not amperes; the second contains the corresponding operating times.

![VeraGrid relay editor showing the example phase curve](figures/protection/relay_editor.png)

For phase-domain fuse operation, make the fuse switch non-reduced and set a finite nonzero impedance. An ideal or
reduced switch cannot represent the individual-pole switching model used by that sequence.

### Run and inspect coordination

1. In the database, define short-circuit events, protection devices and **Protection coordination pairs**. Each
   active pair specifies a primary, backup and minimum margin. The supplied relay example already contains a pair.
2. Run **Protection coordination** from the Simulations menu or the Short Circuit toolbar dropdown. There is no
   run-time case selection. The driver reuses a matching fault study or computes the necessary prerequisites.
3. Inspect **Protection coordination cases** for success, skipped or failed cases, then inspect the coordination
   and element-specific reports. The run evaluates every active pair against every declared fault; inactive faults are
   recorded as skipped. Check the log and case report for errors.
4. To edit pairs or inspect their curves, select the coordination-pair database table and choose **Edit coordination
   pairs and plots** from its context menu. Use the plot buttons to inspect current, voltage, directional or distance
   characteristics. Solved-fault markers are available when a matching short-circuit result exists.

![VeraGrid Short Circuit toolbar dropdown with protection studies](figures/protection/short_circuit_menu.png)

The current-curve plot refers the pair's currents to a common nominal-voltage reference. Fault markers represent the
first recloser shot in the static comparison.

![VeraGrid time-current plot with primary, backup and fault markers](figures/protection/time_current_curves.png)

![VeraGrid coordination report for the example faults](figures/protection/coordination_results.png)

## Worked GUI Examples

### Compare two relays at three fault locations

1. Open `relay_coordination.veragrid`. It declares **End three-phase**, **End phase-ground** and **Junction
   phase-ground** faults and the active **Primary relay → Backup relay** pair with a 0.30 s minimum margin.
2. Run **Protection coordination**. All three cases are included automatically.
3. Inspect **Protection coordination cases**, then **Protection coordination report**. With the supplied settings,
   the feeder-end three-phase fault gives approximately 0.290 s primary clearing, 0.705 s backup operation and a
   0.415 s margin. The feeder-end phase-to-ground margin is approximately 0.458 s.
4. The junction fault is upstream of the primary breaker. The primary does not pick up, so a blank margin is not a
   pass. Inspect the pickup and element-specific results.

The numerical results depend on circuit data and solver settings. The [sequence example](protection_sequence.md)
examines what happens after a switch actually opens.

## Results

### Coordination result tables

`ProtectionCoordinationResults.mdl()` exposes these `ResultTypes`:

| Result type | Contents |
|-------------|----------|
| `ProtectionCoordinationCasesReport` | Status and diagnostic for every active pair/fault combination |
| `ProtectionCoordinationReport` | Pair/fault currents, primary clearing, backup operation, margin and pass state |
| `ProtectionFusePhaseReport` | Per-fuse A/B/C currents, melting and clearing times |
| `ProtectionFusePairReport` | Per-phase primary clearing, backup melting and margin for comparable fuse pairs |
| `ProtectionNegativeSequenceReport` | Primary and backup $I_2$ and 46 times |
| `ProtectionVoltageReport` | Minimum and maximum phase voltages and 27/59 times |
| `ProtectionPowerReport` | Terminal active power and 32R times |
| `ProtectionNegativeVoltageReport` | $V_2$ and 47 times |
| `ProtectionDirectionalReport` | Per-phase current and 67 operation times |
| `ProtectionDistanceReport` | Zone 1 loop impedances and times for both devices |
| `ProtectionDistanceZonesReport` | Per-loop operation times for zones 1, 2 and 3 |
| `ProtectionSensitivityReport` | Whether the primary and backup grading times are available |

Each row is associated with a fault and device or pair. A case status of **success** means the calculation
completed; it does not mean that coordination passed. Inspect the margin and **Coordinated** field separately.
Unavailable quantities contain zero and their matching `*_valid` flag is false. A valid zero has its flag set to true. The coordination report also has a **Coordination determined** column; inspect it before interpreting the outcome. In the Protections tab, expand a report and select **Availability (1 = available)** to see its flags. Tables can be displayed in the GUI or converted with `mdl(result_type).to_df()`.

### Registered result properties

The following arrays are registered for saved coordination results. `labels` align with the pair/fault rows; the fuse
and phase-pair tables have their own labels. The `mdl()` result tables above provide named columns for these arrays.

| Property | Contents |
|----------|----------|
| `labels`, `values` | Pair/fault labels and main coordination values |
| `fuse_labels`, `fuse_values` | Fuse/fault labels and per-phase current, melting and clearing values |
| `phase_pair_labels`, `phase_pair_values` | Fuse-pair/fault/phase labels and coordination values |
| `negative_values` | Negative-sequence current and 46 times |
| `voltage_values` | Phase voltage extrema and 27/59 times |
| `power_values` | Terminal active power and 32R times |
| `negative_voltage_values` | Negative-sequence voltage and 47 times |
| `directional_values` | Phase currents and 67 times |
| `distance_values`, `distance_zone_values` | Loop impedances and zone operation times |
| `grading_version` | Version of the grading interpretation used for the saved report |

`fault_idtags` and `pair_idtags` identify successful report rows; display labels abbreviate these IDs to eight characters. The `case_*` arrays retain every attempted pair and
fault, its status and error. Older saved coordination reports may be labelled as legacy grading; rerun the study to
obtain results under the current fuse-pole grading rules.

## Python API

The device classes are exposed through `VeraGridEngine.api`. The following example builds a feeder, declares a
stored coordination pair and evaluates it. The driver also supports the lower-level explicit-pair API for existing
callers. For sequence cases see the [sequence API](protection_sequence.md).

```python
from VeraGridEngine.api import (
    Bus, FaultType, Generator, Line, MultiCircuit, OvercurrentRelayDevice,
    PowerFlowDriver, PowerFlowOptions, ResultTypes, ShortCircuitDriver,
    ShortCircuitEvent, ShortCircuitOptions, Switch, ProtectionCoordinationPair,
)
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination_driver import (
    CoordinationPair, ProtectionCoordinationDriver,
)

grid = MultiCircuit(name="Protected feeder", Sbase=100.0)
source = grid.add_bus(Bus(name="Source", Vnom=10.0, is_slack=True))
upstream = grid.add_bus(Bus(name="Upstream", Vnom=10.0))
junction = grid.add_bus(Bus(name="Junction", Vnom=10.0))
downstream = grid.add_bus(Bus(name="Downstream", Vnom=10.0))
fault_bus = grid.add_bus(Bus(name="Fault", Vnom=10.0))

grid.add_generator(source, Generator(r0=0.01, x0=0.2, r1=0.01, x1=0.2, r2=0.01, x2=0.2))
backup_breaker = Switch(name="Backup breaker", bus_from=source, bus_to=upstream, r=0.001, x=0.01)
primary_breaker = Switch(name="Primary breaker", bus_from=junction, bus_to=downstream, r=0.001, x=0.01)
backup_breaker.reducible = False
primary_breaker.reducible = False
grid.add_switch(backup_breaker)
grid.add_switch(primary_breaker)
grid.add_line(Line(bus_from=upstream, bus_to=junction, r=0.01, x=0.1, r0=0.02, x0=0.2))
grid.add_line(Line(bus_from=downstream, bus_to=fault_bus, r=0.01, x=0.1, r0=0.02, x0=0.2))

primary = OvercurrentRelayDevice(
    name="Primary", device=primary_breaker, breaker=primary_breaker,
    phase_pickup=100.0, phase_delay=0.2, breaker_time=0.05,
)
backup = OvercurrentRelayDevice(
    name="Backup", device=backup_breaker, breaker=backup_breaker,
    phase_pickup=100.0, phase_delay=0.6, breaker_time=0.05,
)
grid.add_element(primary)
grid.add_element(backup)
grid.add_short_circuit_event(ShortCircuitEvent(name="Feeder fault", device=fault_bus, fault_type=FaultType.LLLG))

options = PowerFlowOptions(control_q=False)
power_flow = PowerFlowDriver(grid, options)
power_flow.run()
if not power_flow.results.converged or power_flow.logger.has_errors():
    raise RuntimeError(str(power_flow.logger))

fault = ShortCircuitDriver(grid, ShortCircuitOptions(), options, power_flow.results, None)
fault.run()
if fault.logger.has_errors():
    raise RuntimeError(str(fault.logger))

grid.add_element(ProtectionCoordinationPair(name="Primary and backup", primary=primary, backup=backup,
                                             minimum_margin=0.3))
coordination = ProtectionCoordinationDriver(fault)
coordination.run()
if coordination.logger.has_errors():
    raise RuntimeError(str(coordination.logger))
print(coordination.results.mdl(ResultTypes.ProtectionCoordinationReport).to_df())

```

For this example the primary trips at 0.20 s and opens at 0.25 s. The unchanged-fault backup trip time is 0.60 s,
so the comparison gives a 0.35 s margin. These values illustrate the configured definite-time settings; they are not recommended settings for
an actual feeder.

### Device configuration examples

A tabulated phase curve uses multiples of the primary phase pickup. Set the timing mode before running the study:

```python
from VeraGridEngine.enumerations import ProtectionTimeMode

primary.phase_mode = ProtectionTimeMode.Inverse
primary.phase_pickup = 200.0                 # A
primary.phase_time_multiplier = 0.5
primary.phase_curve.parse([[1.0, 10.0], [2.0, 2.0], [10.0, 0.2]])
```

For an analytical curve, select a mode such as `ProtectionTimeMode.IECStandard` or `ProtectionTimeMode.IEEEVery`
instead of `Inverse`. Phase and ground modes, pickup values, multipliers and curves are configured separately.

A fuse can use the same kind of table, scaled by its rated current:

```python
from VeraGridEngine.api import FuseDevice

fuse = FuseDevice(name="Feeder fuse", device=primary_breaker, breaker=primary_breaker, rated_current=100.0)
fuse.curve.parse([[1.0, 10.0], [2.0, 1.0], [10.0, 0.1]])
fuse.clearing_curve.parse([[1.0, 12.0], [2.0, 1.2], [10.0, 0.15]])
grid.add_element(fuse)
```

This creates settings only. A sequence including the fuse must use a solved phase-domain fault study and a
non-reduced finite-impedance controlled switch. Do not select both this fuse and the example's primary relay with the
same controlled switch in a sequence: fuse switches must be dedicated.

A voltage-supervised recloser can be configured as follows:

```python
from VeraGridEngine.api import RecloserDevice
from VeraGridEngine.enumerations import RecloseVoltageMode

recloser = RecloserDevice(name="Feeder recloser", device=primary_breaker)
recloser.breaker = primary_breaker
recloser.phase_pickup = 150.0
recloser.reclose_count = 2
recloser.interval_1 = 0.5
recloser.interval_2 = 2.0
recloser.voltage_reclose_enabled = True
recloser.voltage_reclose_bus = junction
recloser.voltage_reclose_threshold = 0.9
recloser.voltage_reclose_mode = RecloseVoltageMode.AllPhases
grid.add_element(recloser)
```

Use a dedicated switch for the recloser in an operation sequence. Configure temporary faults in persistent
sequence cases as described in the [sequence guide](protection_sequence.md).

To persist a primary/backup relationship, use `ProtectionCoordinationPair` and add it to the grid. The batch driver
and GUI use these stored active pairs.
The driver's `CoordinationPair` is a study input; adding one to a driver does not itself save a device pair in the
project.

```python
from VeraGridEngine.api import ProtectionCoordinationPair

stored_pair = ProtectionCoordinationPair(
    name="Feeder primary and backup", primary=primary, backup=backup, minimum_margin=0.3,
)
grid.add_element(stored_pair)
```

### Inspect individual devices programmatically

The evaluation helpers accept a completed fault study and a zero-based fault index:

```python
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination import evaluate_device_fault

relay_result = evaluate_device_fault(fault, primary, fault_index=0)
print(relay_result.phase_current_a, relay_result.ground_current_a, relay_result.clearing_time)
```

`ProtectionCoordinationDriver.coordination_results` contains evaluated rows in memory. For portable saved reports,
use the registered result tables. Sequence APIs and per-case event traces are documented in the
[operation sequence guide](protection_sequence.md).

## Limitations and Troubleshooting

- **Static versus switching:** a passing static margin assumes the original fault current remains unchanged. The
  sequence is required to examine network changes after an opening or reclose.
- **Study scope:** coordination evaluates each declared fault for every active pair. The sequence evaluates every active sequence
  case, each referring to one fault. Neither automatically creates all possible fault locations or operating configurations.
- **Fault and prefault data:** a successful, current bus-fault study and compatible power-flow results are required.
  The batch prepares them when absent or stale. Check the case report and log when a pair/fault case fails.
- **Switch modelling:** sequence devices require active controlled switches. Fuses require distinct, initially closed,
  non-reduced finite-impedance switches; reclosers also require dedicated switches. Individual-pole fuse operation
  requires the phase-domain method.
- **Measurements:** currents are measured at the chosen terminal, on that terminal's primary base. Reduced branches
  can make an individual branch current indeterminate; use a represented measurable branch or switch.
- **Models:** the sequence is a succession of steady states with simplified element timing and reset. It does not
  model waveform transients, breaker arcs in detail, communications, breaker failure, CT saturation, manufacturer
  logic or all possible reclose supervision functions. Fuse arc duration is fixed from the current at melting.
- **Voltage and power direction:** voltage thresholds are per unit; 32R is in kW and depends on terminal orientation.
  Directional elements need usable polarizing voltage. Distance settings are primary ohms.
- **Engineering review:** the preset curves and example settings illustrate the models. Verify inputs, curves, source
  impedances, clearing times and results against the equipment and study requirements before using them for decisions.


### Inspecting protection results

Select the completed protection study in the results tree to open the **Protections** tab. Its left-hand tree organizes the study by case; coordination cases are grouped by fault and protection pair. Select a case to see its status and details below its plot. Expand the case and choose a report to change the table while retaining the plot. Drag the separators to resize the tree, plot and table. The plot toolbar saves PNG or SVG images, controls zoom and restores the full view.

For coordination, expand a fault/pair case to inspect its grading result and electrical protection measurements. Failed and skipped cases remain visible with their diagnostics, but have no numerical comparison row. Fuse operation and fuse-phase coordination are available beneath each applicable fault and pair.


### Time-current diagram in results

In the **Protections** results tab, expand a fault and select its protection pair. The time-current diagram appears above the table. The logarithmic plot shows the primary and backup current characteristics, the selected fault's saved operating points, and the calculated and required grading margins when known. Primary relay points include breaker clearing time; backup relay points show operating time. Fuse points show the saved phase melting and clearing times. Currents are referred to the nominal voltage shown on the horizontal axis. Only positive, available values can appear on logarithmic axes.

The study saves the sampled characteristics, reference voltages and fault operating points. Editing a device later therefore does not change a saved study plot. For historical studies that lack saved curves, the plot explicitly identifies its fallback to the current device settings; rerun the study to obtain a self-contained plot. Historical studies without saved stage times need a rerun to show relay fault points.

![Selected fault and protection pair with a time-current result plot](figures/protection/zero_to_hero_60/coordination_curve.png)
