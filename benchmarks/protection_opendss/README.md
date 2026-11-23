# OpenDSS protection benchmark

This benchmark runs the local OpenDSS-C console as an independent process and compares its exported fault currents and control events with VeraGrid. It exercises the protection functions implemented by both programs, including native VeraGrid switching drivers. It does not require OpenDSS integration in VeraGrid.

The checked-in run is in [results/summary.md](results/summary.md). It contains **150 cases and 332 comparisons**: 330 pass the stated tolerances, two differ and none fail to execute. The differences concern instantaneous overcurrent with nonzero breaker time; see below. These results are evidence for the tested cases, not a claim of complete equivalence or protection-system certification.

## Run it

From the repository root, using an environment with VeraGrid's existing dependencies:

```bash
.venv/bin/python -m benchmarks.protection_opendss.run \
  --opendss /home/santi/Git/GitHub/OpenDSS-C/OpenDSSC
```

The executable path above is the supplied local build; use `--opendss` to select another OpenDSS-C console. The runner creates a clean temporary directory for each case, executes OpenDSS separately and writes its artifacts to `benchmarks/protection_opendss/results` by default. Use `--output /path/to/results` to keep another run separate, and `--case fuse_sequence` (for example) to select a subset. `--strict` exits with status 1 for any difference or execution error. Without `--strict`, differences are still reported, but the run returns zero so the complete report can be inspected.

- [summary.md](results/summary.md) groups the results by function and lists every difference and execution error.
- [comparisons.csv](results/comparisons.csv) contains every metric, actual value, tolerance, outcome and interpretation. An empty value denotes **no operation**, not zero seconds.
- [opendss_observations.jsonl](results/opendss_observations.jsonl) retains the commands, exported feeder current and bus-voltage phasors, and timestamped event log for each case. Coordination cases also retain the separately run backup commands and events.
- [environment.json](results/environment.json) records the executable SHA-256, console version, source and VeraGrid revisions where available, dirty-worktree indicators, Python, NumPy and platform. A source revision does not by itself prove how the executable was built; the executable hash identifies the actual binary tested.

The runner requires an executable that understands OpenDSS-C command-line commands and supports `export currents`, `export voltages` and `export eventlog`. It uses no new Python dependency. A missing executable is reported as an error; a case that cannot be solved is recorded as **ERROR**, not counted as a no-trip pass. Relay cases enable OpenDSS debug logging and verify that the requested relay initialized.

## Network and method

Each network has a 12.47 kV, 1.0 p.u. three-phase source, a feeder and a fault at its remote end. The source sequence impedances are `Z1 = Z2 = 0.02 + j0.1 Ω` and `Z0 = 0.04 + j0.2 Ω`; the feeder has `Z1 = Z2 = 0.1 + j0.2 Ω` and `Z0 = 0.3 + j0.6 Ω`. The fault resistance is specified in ohms in OpenDSS and converted to p.u. on the 100 MVA VeraGrid base. There is no load or feeder shunt in this test network. The combined fuse–recloser cases add a second line with the same impedance and place the recloser upstream of the lateral fuse; VeraGrid adds a low-impedance switch for each protection device.

OpenDSS solves the fault with controls disabled, exports the electrical measurements, then enables event-driven controls and exports its event log. There are two complementary comparisons:

1. **Independent electrical and end-to-end studies.** VeraGrid independently runs its power flow and short circuit on the equivalent network. Fault-current cases compare all three feeder phase magnitudes. Voltage, reverse-power and fuse cases evaluate native VeraGrid devices on that solution. Relay and recloser sequence cases execute the actual VeraGrid switching driver; fuse sequence cases run the phase-domain fault and pole-by-pole switching driver. For switching cases, VeraGrid represents the OpenDSS switched feeder with a separate low-impedance switch (`1e-7 + j1e-7` p.u.) downstream of the feeder. The resulting small electrical difference is included in the comparison.
2. **Isolated protection algorithms.** Phase and ground overcurrent, negative-sequence current and directional/distance elements use the measurements exported from OpenDSS as common inputs. This separates differences in protection logic from differences in fault-current calculation. The isolated recloser calculation uses that current on every closed shot of a persistent fault. Its independently solved, full switching counterpart is also tested separately.

Coordination cases run primary and backup in **separate OpenDSS executions**, on the same unchanged fault. The difference between backup trip time and primary clearing time is compared to the native VeraGrid coordination result; backup breaker delay is subtracted from its OpenDSS opening time because grading uses the backup's trip time. A device that does not operate makes the margin indeterminate in both models. This is a static grading comparison, not a simultaneous protection sequence.

OpenDSS exports current magnitudes and angles with limited decimal precision, voltage angles to 0.1 degree and event times to five significant digits. The benchmark reconstructs phasors from those exports. Each comparison records its own absolute and relative tolerance; no-operation is compared separately from a numerical time. The tolerances cover export rounding and, for full switching cases, the additional low-impedance switch. They do not make a different operation or a missing event pass.

## Coverage

| Function | Cases exercised | Scope of comparison |
|---|---|---|
| Fault currents | Three-phase, A–ground and B–C faults at three resistances | Independent phase current magnitudes, including near-zero unfaulted phases |
| Primary/backup coordination | Graded, incorrectly ordered and non-operating pairs; three-phase and ground faults | Native grading margin and decision against separately run OpenDSS controls |
| 50/51 and 50N/51N | Definite, tabulated inverse and instantaneous phase/ground elements; pickup above and below fault current; varying time dials, delays and breaker times | First opening time; inverse-curve cases also sample either side of the first, second and third curve points |
| 46 and 47 | Balanced and ground faults, multiple 46 pickups and fixed/I²t timing | 46 from common measured current; 47 from independently solved negative-sequence voltage and native device timing |
| 27 and 59 | Balanced and ground faults, stepped curves, operation and non-operation | Native device and independent network solution |
| 32 | Both monitored terminals, operating and non-operating pickup levels | Independent terminal power and native device opening time |
| 67 | Four tilted directional boundaries on balanced and ground faults | Native directional phase function on exported source-terminal phasors, with power blocking disabled |
| 21 | Three rectangular zone-one reach settings on balanced and ground faults | Native distance-loop function on exported source-terminal phasors |
| Fuse | Phase and ground faults, several ratings and clearing delays | First-pole time using native fuse evaluation; separate phase-domain full sequence compares each pole independently |
| Recloser | Two, three and four shots; fast and delayed curves; persistent fault | Event count, order, time and lockout; tests both the constant-current helper and full native switching driver |
| Fuse–recloser coordination | Three-phase and A–ground faults; fuse first or after a fast recloser shot | Both devices in the same independently solved phase-domain scenario; compares recloser open/close events and each fuse pole |

The full sequence compares OPEN and CLOSE events and explicitly compares terminal lockout. OpenDSS logs a lockout as part of the last open; VeraGrid also exposes a separate lockout event, which is not counted as another switch opening. The benchmark sets the number of OpenDSS reclose intervals to match the requested shot count: specifying extra intervals changes OpenDSS's effective shot count.

## Observed instantaneous-trip difference

The phase and ground cases with a picked-up instantaneous element and a `0.05 s` breaker time open at **0.11 s in the tested OpenDSS-C build** and **0.06 s in VeraGrid**. With zero breaker time they agree at `0.01 s`.

The local OpenDSS-C source's `TRelayObj::OvercurrentLogic` in `Controls/Relay.cpp` adds `Breaker_time` when it forms the instantaneous phase/ground time and adds `Breaker_time` again when it queues the opening. VeraGrid adds its breaker time once. The benchmark records this behavior; it does not silently change a setting or declare one interpretation correct. Verify the intended relay and breaker model before relying on either timing in a protection design.

## Limits and next extensions

This is a broad, reproducible proof-of-concept comparison, not an exhaustive cross-product of every setting. In particular, it does **not** yet cover inverter current limiting and fault contributions, motors, transformer connections and CTs, multi-feeder/meshed networks, changing generation dispatch, finite-impedance recloser transitions, temporary-fault extinction and reset/re-energization, reverse directional power blocking, directional inner-region timing, distance reverse direction or zones 2/3, manufacturer-specific/analytical curves against a separate authoritative implementation, or broader multi-device and multi-feeder coordination beyond the simple fuse–recloser scenarios included here. OpenDSS temporary faults use a current-based extinction condition; VeraGrid's configured temporary fault clears at a specified time, so those behaviors must not be compared as identical without an explicit mapping. Generic, TD21 and other OpenDSS-only controls are outside the current common-feature matrix.

The benchmark uses an explicitly controlled two-bus feeder and a small two-line fuse–recloser feeder rather than the supplied large OpenDSS example networks. Extending it with matched multi-branch networks and transient scenarios is needed before making broad claims about real systems.
