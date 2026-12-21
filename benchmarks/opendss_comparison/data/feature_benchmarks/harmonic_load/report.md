# Harmonic comparison

Three-phase load-bus harmonic voltages and line terminal currents are compared by magnitude and angle. The OpenDSS case uses neglectloady=yes; see the input script.

For the third harmonic, phase A voltage is 1.776 V in OpenDSS and 1.776 V in VeraGrid; the magnitude difference is -7.7466e-07 V and the angle difference is 6.087e-06 degrees. The imported line includes the OpenDSS frequency-dependent earth-return correction.

[Input](master.dss) · [Comparison](harmonics.csv) · [Plot](harmonics.png)
