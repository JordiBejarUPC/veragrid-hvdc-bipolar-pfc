# data/epri/EPRITestCircuits/ckt7/Substation_ckt7.dss

[DSS entry file](../Substation_ckt7.dss) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 46; imported buses: 6; lines: 1; loads: 39.

Import warnings: 84; errors: 0. Compared phases: 15/15.

Maximum absolute voltage error: 1.0496713282259593 pu. Summary fault bus: 318414.

Time (seconds): reference 0.011, import 0.032, power flow 1.651, short circuit 0.261.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 84 import warnings; 84 unsupported/skipped findings. 13:29:12 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sub1 | 13:29:12 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sub2 | 13:29:12 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sub3 318405 LLLG abc: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0102 
 318405 LG a: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0099 
 318405 LG b: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0097 
 318405 LG c: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 
 318405 LL ab: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0100 
 318405 LL bc: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0099 
 318405 LL ca: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 
 318414 LLLG abc: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0100 
 318414 LG a: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0099 
 318414 LG b: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 
 318414 LG c: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 
 318414 LL ab: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 
 318414 LL bc: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 
 318414 LL ca: 13:29:14 Information: Elapsed total (s)   
13:29:14 Information: Elapsed total (s)  0.0098 

