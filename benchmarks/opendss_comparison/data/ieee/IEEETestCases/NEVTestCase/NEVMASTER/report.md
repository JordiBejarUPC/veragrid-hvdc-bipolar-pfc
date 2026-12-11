# data/ieee/IEEETestCases/NEVTestCase/NEVMASTER.DSS

[DSS entry file](../NEVMASTER.DSS) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 236; imported buses: 95; lines: 5; loads: 24.

Import warnings: 216; errors: 0. Compared phases: 189/192.

Maximum absolute voltage error: 1.3726 pu. Summary fault bus: ckt4-load.

Time (seconds): reference 0.088, import 0.086, power flow 0.178, short circuit 2.008.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 216 import warnings; 203 unsupported/skipped findings. 13:31:37 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS substation | 13:31:37 Warning: Unsupported OpenDSS object reactor.neutral | 13:31:37 Warning: Unsupported OpenDSS object reactor.subground ckt3-12 LLLG abc: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0747 
 ckt3-12 LG a: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0741 
 ckt3-12 LG b: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0738 
 ckt3-12 LG c: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0727 
 ckt3-12 LL ab: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0727 
 ckt3-12 LL bc: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0724 
 ckt3-12 LL ca: 13:31:38 Information: Elapsed total (s)   
13:31:38 Information: Elapsed total (s)  0.0715 
 ckt4-load LLLG abc: complex division by zero ckt4-load LG a: complex division by zero ckt4-load LG b: complex division by zero ckt4-load LG c: complex division by zero ckt4-load LL ab: complex division by zero ckt4-load LL bc: complex division by zero ckt4-load LL ca: complex division by zero
