# data/ieee/IEEETestCases/37Bus/ieee37_fixed_taps.dss

[DSS entry file](../ieee37_fixed_taps.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 102; imported buses: 40; lines: 37; loads: 30.

Import warnings: 32; errors: 0. Compared phases: 117/117.

Maximum absolute voltage error: 0.015474592773400908 pu. Summary fault bus: 799r.

Time (seconds): reference 0.018, import 0.096, power flow 2.195, short circuit 0.762.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Phase currents and power](short_circuit_phases.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation; the phase solver bounds impedances below 1e-8 pu.

Phase currents and complex power are VeraGrid results; power uses prefault voltage. The OpenDSS fault-study export supplies current magnitudes only, so it does not independently verify phase power.

Reference controls are disabled; imported taps remain fixed. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 32 import warnings; 29 unsupported/skipped findings. 14:54:04 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS subxf | 14:54:04 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS xfm1 | 14:54:04 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS reg1a
