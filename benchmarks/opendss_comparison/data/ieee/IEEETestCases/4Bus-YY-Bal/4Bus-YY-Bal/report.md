# data/ieee/IEEETestCases/4Bus-YY-Bal/4Bus-YY-Bal.DSS

[DSS entry file](../4Bus-YY-Bal.DSS) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 8; imported buses: 5; lines: 3; loads: 1.

Import warnings: 7; errors: 0. Compared phases: 12/12.

Maximum absolute voltage error: 0.00010208413932777383 pu. Summary fault bus: n4.

Time (seconds): reference 0.010, import 0.253, power flow 1.713, short circuit 0.201.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Phase currents and power](short_circuit_phases.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation; the phase solver bounds impedances below 1e-8 pu.

Phase currents and complex power are VeraGrid results; power uses prefault voltage. The OpenDSS fault-study export supplies current magnitudes only, so it does not independently verify phase power.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 7 import warnings; 3 unsupported/skipped findings. 14:53:59 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS t1 | 14:53:59 Warning: OpenDSS voltage-limit fallback is not modeled load1 | 14:53:59 Warning: Load properties not mapped load1 ['vminpu']
