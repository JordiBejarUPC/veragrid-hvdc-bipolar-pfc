# Classical generator RMS comparison

A balanced 5 MVA generator feeds a source through an impedance. A 5 ohm three-phase fault is applied at 0.1 s and cleared at 0.2 s. OpenDSS uses predictor-corrector steps; VeraGrid uses implicit trapezoidal steps, both 5 ms. The benchmark constructs the fault events explicitly because OpenDSS scripting events are not imported. The source is approximated by a fixed-rotor classical machine behind 1e-6 pu.

Maximum absolute differences: voltage 0.00028727 pu, power 0.221884 MW, rotor angle 0.57384 degrees, frequency 0.0281591 Hz.

[Input](master.dss) · [Comparison](rms_comparison.csv) · [Plot](rms_comparison.png)
