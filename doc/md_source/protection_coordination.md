# 🛡️ Protection Coordination

Protection coordination studies how protective devices respond to faults and whether the device closest to a fault
clears it before its backup operates. VeraGrid provides two complementary studies:

- **Protection coordination** compares explicitly selected primary and backup devices for every declared
  short-circuit event, using the currents and voltages from a completed short-circuit study.
- **Protection operation sequence** simulates the timed operation of selected devices for one fault. It changes switch
  states on a copy of the circuit and recalculates the electrical conditions after switching.

The two studies answer different questions. The first is useful for screening settings across many faults. The second
shows how a specific fault, breaker openings, fuse pole operations and reclose attempts interact over time.

## Example Projects

Two native VeraGrid projects accompany this guide. Download a project and open the `.veragrid` file in VeraGrid:

- {download}`Relay coordination feeder <../../examples/protection/relay_coordination.veragrid>` — two relays, a
  stored primary/backup pair, a schematic and three sequence-domain faults.
- {download}`Fuse and recloser feeder <../../examples/protection/fuse_recloser.veragrid>` — a fast/slow recloser, a
  downstream fuse, a schematic and two phase-domain faults.

The projects contain the **settings and fault definitions**. Run power flow and short circuit after opening them to
create the study results. Their settings are illustrative and are not intended for a real installation. The examples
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
2. A completed power flow for the relevant short-circuit method.
3. One or more short-circuit events and a successful short-circuit calculation for them.
4. At least one primary/backup pair.

The short-circuit calculations themselves are described in [Short-Circuit](short_circuit.md). Coordination supports
solved sequence-domain and phase-domain **bus faults**. The operation sequence uses a single chosen bus fault and
requires all events in that short-circuit study to use the same method. The phase-domain method is required to
simulate individual fuse poles opening.

VeraGrid verifies that the fault results correspond to the current electrical snapshot and declared fault events.
After changing electrical data, topology or fault definitions, rerun power flow and short circuit before running
protection. A failed or unsolved fault is not a valid coordination result; errors are recorded in the study log.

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

For every selected pair and every declared short-circuit event, the driver evaluates both devices from the existing
fault result and calculates their operating and clearing times. It then compares the primary clearing time with the
backup operating or melting time. A successful case contributes one row labelled with its fault and pair. With $P$
pairs and $F$ valid solved events there can be $P\times F$ rows. A case that cannot be evaluated is recorded as an
error; check the study log instead of assuming that an absent row passed.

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

A missing or `NaN` operating time or margin is not a pass. It can mean that an element did not pick up, a
corresponding fuse phase did not operate, or a result was unavailable. The pickup assessment and element-specific
reports help explain the result.

## Operation Sequence Study

The sequence starts from a solved fault and a set of active devices. Each event advances the operating fractions of
all relevant stages. Relay trips schedule breaker openings; fuse melting schedules pole clearing; recloser openings
schedule reclose attempts when allowed. When a switch changes, VeraGrid recalculates the power flow and, if the fault
is still active and supplied, the short circuit on a **copied circuit**. Subsequent decisions use that new state.
The base project is not switched by the study.

The optional `fault_clear_time` specifies when a temporary fault disappears. With `None` the fault remains present.
A present fault can nevertheless be electrically isolated: the final-state report distinguishes fault presence from
whether its network may still be energized. The event trace can include trip targets, opening, individual fuse pole
opening, closing, reset, lockout, fault clearing and voltage-supervision events.

A sequence is currently run for **one selected fault at a time**. This differs from coordination, which loops over
all events and pairs. Use a sequence to examine a specific operating scenario, and repeat it for other important
faults and clearing assumptions.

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

The Short Circuit toolbar dropdown contains both protection studies:

![VeraGrid Short Circuit toolbar dropdown with protection studies](figures/protection/short_circuit_menu.png)

1. Run the appropriate power flow and **Short Circuit** for the current circuit and its events.
2. Open **Protection coordination** from the Simulations menu or the Short Circuit toolbar dropdown.
3. Select the primary, backup and minimum margin; choose **Add pair** (the plus icon). Add as many pairs as needed. Stored active
   pairs are loaded into the dialog, where they can be changed or removed.
4. Hover over the icon buttons to see their functions. Use **Plot current**, **Plot voltage**, **Plot directional** or **Plot distance** to inspect the relevant
   characteristics. The plots use available solved-fault markers and provide a fault filter. Each plot requires a
   compatible enabled element.
5. Run the study and inspect the coordination and element-specific results. Check the log for rejected cases.

The relay example already contains the pair, so it appears when the dialog opens:

![VeraGrid coordination dialog with the stored primary and backup pair](figures/protection/coordination_dialog.png)

The current-curve plot below uses the example's solved faults. The view is zoomed to make the two characteristics and
fault markers easier to distinguish. The primary clearing curve is below the backup trip curve over the displayed
fault-current range.

![VeraGrid time-current plot with primary, backup and fault markers](figures/protection/time_current_curves.png)

The result table has one row per example fault. The two feeder-end faults meet the 0.30 s margin. For the junction
fault, the primary does not pick up; its clearing time and the margin are blank, so that row must not be read as a
passing coordination result.

![VeraGrid coordination report for the three example faults](figures/protection/coordination_results.png)

The current plot refers the pair's currents to a common nominal-voltage reference. Voltage and distance plots use the
respective device terminal bases. Fault markers represent the first recloser shot in the static comparison.

### Run and inspect a sequence

1. From the Short Circuit toolbar dropdown, choose **Protection operation sequence** after solving the fault study.
2. Select one fault and the participating relays, reclosers or fuses. Select **Fault disappears at** and a time for a
   temporary fault; leave it unchecked for a permanent fault.
3. Run the study. Inspect the ordered event report, final fault state and final switch pole states.
4. Choose **Protection operation sequence** in the diagram result selector. Controlled switches are green and solid
   when all poles are closed, red and dotted when all are open, or orange and dashed when partially open. Hover over
   a switch to see its A, B and C state. This is a result visualization and does not alter the project switches.

Here the fuse and recloser example is set up for a phase-A-to-ground fault that disappears at 0.30 s. Both devices are
selected:

![VeraGrid sequence dialog for a temporary phase-to-ground fault](figures/protection/sequence_dialog.png)

The following report instead uses the same fault **without** a clearing time. The recloser trips and opens first,
recloses after its first interval, and the downstream fuse's A pole clears the permanent fault:

![VeraGrid operation sequence for the permanent phase-to-ground fault](figures/protection/sequence_results.png)

## Worked GUI Examples

### Example 1: Compare two relays at three fault locations

1. Open `relay_coordination.veragrid` and view its **Relay coordination feeder** schematic. The source, backup
   breaker, primary breaker and feeder end are ordered from left to right.
2. Run the normal power flow, then Short Circuit. The project defines **End three-phase**, **End phase-ground** and
   **Junction phase-ground** events using the sequence method.
3. Open **Protection coordination**. The stored **Primary relay → Backup relay** pair has a required margin of
   0.30 s. Choose **Plot current** to see the tabulated curves and the solved-fault markers, then run the study.
4. Inspect **Protection coordination report**. In the supplied snapshot, the feeder-end three-phase fault gives a
   primary clearing time of about 0.290 s, a backup trip time of about 0.705 s and a margin of about 0.415 s. The
   feeder-end phase-to-ground margin is about 0.458 s. Both meet 0.30 s.
5. The junction fault is upstream of the primary breaker. The primary phase current is below its configured curve's
   first point, so the comparison has no primary clearing time or margin. Inspect that row and the backup pickup
   rather than treating an empty result as a pass.
6. Run **Protection operation sequence** for **End three-phase** with both relays selected. The primary trips at
   approximately 0.240 s and opens at approximately 0.290 s. Its opening isolates the fault before the backup trips.

The reported numbers are for the saved circuit and solver settings. Changing impedances, fault resistance, pickup,
curve points or power-flow conditions changes the results.

### Example 2: Fuse saving and a permanent fault

1. Open `fuse_recloser.veragrid` and view its **Fuse and recloser feeder** schematic. The recloser switch is upstream
   of the separate downstream fuse switch. The project contains phase-A-to-ground and three-phase **phase-domain**
   fault events.
2. Enable the three-phase power flow option and run power flow, then Short Circuit. Select **Protection operation
   sequence**, choose **Phase A to ground**, and select both **Feeder recloser** and **Lateral fuse**.
3. Leave **Fault disappears at** unchecked and run the permanent-fault case. The example recloser trips at 0.08 s,
   opens at 0.11 s and recloses at 0.61 s. The A fuse pole then opens at about 0.85 s; the B and C poles stay closed.
   The sequence report also shows the later shot-counter reset.
4. Run the sequence again, this time checking **Fault disappears at** and entering `0.300 s`. The recloser still
   opens at 0.11 s, the fault clears at 0.30 s and the recloser closes at 0.61 s. The final switch-state table shows
   the fuse poles still closed.
5. Optionally run static coordination for the stored **Lateral fuse → Feeder recloser** pair. The fast recloser trip
   precedes fuse clearing, so the unchanged-fault grading report shows a negative margin. This is intentional for
   this teaching example: the static comparison alone does not describe the subsequent fuse-saving and delayed-shot
   behavior shown by the sequence.

## Results

### Coordination result tables

`ProtectionCoordinationResults.mdl()` exposes these `ResultTypes`:

| Result type | Contents |
|-------------|----------|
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

Each row is associated with a fault and device or pair. `NaN` represents an unavailable or non-operating quantity,
not a numerical zero. Tables can be displayed in the GUI or converted with `mdl(result_type).to_df()`.

### Sequence result tables

| Result type | Contents |
|-------------|----------|
| `ProtectionSequenceReport` | Ordered event labels and event times in seconds |
| `ProtectionSequenceFinalState` | Whether the fault remains present and whether its network may be energized |
| `ProtectionSequenceSwitchStates` | Final A/B/C closed states of controlled switches; `1` means closed and `0` open |

The in-memory `ProtectionSequenceDriver.sequence` also provides `events`, `final_grid`, `fault_active`,
`fault_energized`, and the applicable `final_fault` or `final_power_flow`. These are scenario objects, not changes to
the original circuit. Saved study tables retain their labels, times, fault state, switch identifiers and pole states.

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

The registered sequence properties are `labels` and `times` for the event trace, `fault_state` for the two final
fault indicators, and `switch_names`, `switch_idtags` and `switch_states` for the controlled switches. Older saved
coordination reports may be labelled as legacy grading; rerun the study to obtain results under the current
fuse-pole grading rules.

## Python API

The device classes are exposed through `VeraGridEngine.api`; the coordination and sequence drivers are in
`VeraGridEngine.Simulations.ProtectionCoordination`. The following complete example builds a small radial feeder,
solves a three-phase fault and runs both studies. It is also available as
`examples/protection_coordination.py` in the repository.

```python
from VeraGridEngine.api import (
    Bus, FaultType, Generator, Line, MultiCircuit, OvercurrentRelayDevice,
    PowerFlowDriver, PowerFlowOptions, ResultTypes, ShortCircuitDriver,
    ShortCircuitEvent, ShortCircuitOptions, Switch,
)
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination_driver import (
    CoordinationPair, ProtectionCoordinationDriver,
)
from VeraGridEngine.Simulations.ProtectionCoordination.protection_sequence_driver import ProtectionSequenceDriver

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

pair = CoordinationPair(primary, backup, minimum_margin=0.3)
coordination = ProtectionCoordinationDriver(fault, [pair])
coordination.run()
if coordination.logger.has_errors():
    raise RuntimeError(str(coordination.logger))
print(coordination.results.mdl(ResultTypes.ProtectionCoordinationReport).to_df())

sequence = ProtectionSequenceDriver(fault, [primary, backup], fault_index=0)
sequence.run()
print(sequence.results.mdl(ResultTypes.ProtectionSequenceReport).to_df())
print(sequence.results.mdl(ResultTypes.ProtectionSequenceSwitchStates).to_df())
```

For this example the primary trips at 0.20 s and opens at 0.25 s. The unchanged-fault backup trip time is 0.60 s,
so the comparison gives a 0.35 s margin. In the switching sequence, the primary opening isolates the fault before
the backup trip. These values illustrate the configured definite-time settings; they are not recommended settings for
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

Use a dedicated switch for the recloser in an operation sequence. To study a temporary fault, pass its clearing time
in seconds, for example `ProtectionSequenceDriver(fault, [recloser], fault_index=0, fault_clear_time=0.5)`. The
sequence uses the configured fast/delayed settings and recalculates after switching; this snippet does not prescribe
an equipment-specific recloser scheme.

To persist a primary/backup relationship in the circuit instead of only creating a transient `CoordinationPair` for a
driver, use `ProtectionCoordinationPair` and add it to the grid. The GUI coordination dialog uses these stored pairs.
The driver's `CoordinationPair` is a study input; adding one to a driver does not itself save a device pair in the
project.

```python
from VeraGridEngine.api import ProtectionCoordinationPair

stored_pair = ProtectionCoordinationPair(
    name="Feeder primary and backup", primary=primary, backup=backup, minimum_margin=0.3,
)
grid.add_element(stored_pair)
```

### Phase-domain fault and fuse sequence

Individual fuse-pole operations require a phase-domain fault and three-phase prefault power flow. The following
continues the feeder example and the fuse settings above. It changes the one fault event to a phase-A-to-ground fault,
runs a new three-phase power flow and fault study, and evaluates only the fuse. A different selected fuse needs its
own switch.

```python
from VeraGridEngine.enumerations import MethodShortCircuit, PhasesShortCircuit
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_driver_3ph import PowerFlowDriver3Ph

event = grid.short_circuit_event[0]
event.method = MethodShortCircuit.phases
event.fault_type = FaultType.LG
event.phases = PhasesShortCircuit.a
flow3 = PowerFlowDriver3Ph(grid, options)
flow3.run()
if not flow3.results.converged or flow3.logger.has_errors():
    raise RuntimeError(str(flow3.logger))

phase_fault = ShortCircuitDriver(grid, ShortCircuitOptions(), options, None, flow3.results)
phase_fault.run()
if phase_fault.logger.has_errors():
    raise RuntimeError(str(phase_fault.logger))

fuse_sequence = ProtectionSequenceDriver(phase_fault, [fuse], fault_index=0)
fuse_sequence.run()
print(fuse_sequence.results.mdl(ResultTypes.ProtectionSequenceReport).to_df())
print(fuse_sequence.results.mdl(ResultTypes.ProtectionSequenceSwitchStates).to_df())
```

Only the A pole is exposed to the phase-A-to-ground fault in this example's balanced feeder. Other networks, sources,
loads and coupled phases can produce different phase currents, so inspect the calculated pole results.

### Inspect individual devices programmatically

The driver is useful for batches. For an individual result, the study helpers accept the completed phase-domain
fault driver from the preceding example and a zero-based fault index:

```python
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination import (
    evaluate_device_fault, evaluate_fuse_fault,
)

relay_result = evaluate_device_fault(phase_fault, primary, fault_index=0)
print(relay_result.phase_current_a, relay_result.ground_current_a)
print(relay_result.phase_time, relay_result.ground_time, relay_result.clearing_time)

fuse_result = evaluate_fuse_fault(phase_fault, fuse, fault_index=0)
print(fuse_result.phase_currents_a, fuse_result.melting_times, fuse_result.clearing_times)
```

For a sequence-domain event, pass its corresponding solved fault driver instead. The helpers validate that fault and
prefault results match the circuit snapshot; they do not calculate a missing short circuit on demand.

`ProtectionCoordinationDriver.coordination_results` contains the evaluated rows in memory, including each row's
`fault_index`, device results, margin and `coordinated` state. `ProtectionSequenceDriver.sequence.events` contains
event objects with `time`, `relay`, `breaker`, `action` and `targets`. For portable saved reports, use the registered
result tables rather than relying on an in-memory driver retaining its scenario object after reload.

## Limitations and Troubleshooting

- **Static versus switching:** a passing static margin assumes the original fault current remains unchanged. The
  sequence is required to examine network changes after an opening or reclose.
- **Study scope:** coordination evaluates every declared solved event for every selected pair. The sequence evaluates
  one selected fault. Neither automatically creates all possible fault locations or operating configurations.
- **Fault and prefault data:** a successful, current bus-fault study and compatible power-flow results are required.
  Rerun both after electrical or event changes. Check the log when a pair/fault case is absent.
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
