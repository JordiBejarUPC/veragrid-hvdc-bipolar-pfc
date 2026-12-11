# data/epri/EPRITestCircuits/epri_dpv/J1/Substation.dss

[DSS entry file](../Substation.dss) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 5; imported buses: 4; lines: 1; loads: 1.

Import warnings: 5; errors: 0. Compared phases: 9/9.

Maximum absolute voltage error: 0.974495609298424 pu. Summary fault bus: feederhead.

Time (seconds): reference 0.008, import 0.019, power flow 1.556, short circuit 0.176.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 5 import warnings; 5 unsupported/skipped findings. 11:34:29 Warning: Transformer subxfmr: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:29 Warning: Unsupported OpenDSS object regcontrol.subxfmr | 11:34:29 Warning: Line temp_sub skipped: missing bus or voltage, or unsupported properties ['emergamps'] feederhead LLLG abc: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0052 
 feederhead LG a: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0052 
 feederhead LG b: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0052 
 feederhead LG c: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0052 
 feederhead LL ab: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0053 
 feederhead LL bc: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0053 
 feederhead LL ca: 11:34:30 Information: Elapsed total (s)   
11:34:30 Information: Elapsed total (s)  0.0053 

