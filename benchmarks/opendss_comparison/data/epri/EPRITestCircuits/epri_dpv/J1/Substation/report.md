# data/epri/EPRITestCircuits/epri_dpv/J1/Substation.dss

[DSS entry file](../Substation.dss) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 5; imported buses: 4; lines: 1; loads: 1.

Import warnings: 5; errors: 0. Compared phases: 9/9.

Maximum absolute voltage error: 0.974495609298424 pu. Summary fault bus: feederhead.

Time (seconds): reference 0.009, import 0.022, power flow 1.582, short circuit 0.186.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 5 import warnings; 5 unsupported/skipped findings. 13:29:21 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS subxfmr | 13:29:21 Warning: Unsupported OpenDSS object regcontrol.subxfmr | 13:29:21 Warning: Line skipped: missing bus or voltage, or unsupported properties temp_sub ['emergamps'] feederhead LLLG abc: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0055 
 feederhead LG a: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0054 
 feederhead LG b: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0054 
 feederhead LG c: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0055 
 feederhead LL ab: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0055 
 feederhead LL bc: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0054 
 feederhead LL ca: 13:29:23 Information: Elapsed total (s)   
13:29:23 Information: Elapsed total (s)  0.0054 

