# data/ieee/IEEETestCases/4Bus-OYOD-UnBal/4bus-OYOD-UnBal.dss

[DSS entry file](../4bus-OYOD-UnBal.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 10; imported buses: 5; lines: 3; loads: 3.

Import warnings: 11; errors: 0. Compared phases: 12/12.

Maximum absolute voltage error: 0.19476634861878928 pu. Summary fault bus: sd_unbal_oy_od_4.

Time (seconds): reference 0.009, import 0.033, power flow 1.677, short circuit 0.210.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 11 import warnings; 8 unsupported/skipped findings. 13:30:24 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sd_unbal_oy_od_xfma | 13:30:24 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sd_unbal_oy_od_xfmb | 13:30:24 Warning: OpenDSS voltage-limit fallback is not modeled sd_unbal_d_gy_load1
