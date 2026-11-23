# IEC pitch-power ramp derivative

Run from the VeraGrid repository root with `.venv/bin/python benchmarks/andes_rms/IEC_pitch_power_ramp/check_ramp.py`.

The script evaluates the built `WindPitchContPowerIEC` state derivative with an active qualifying fault, a 0.2 pu target and ±0.2 pu/s rate parameters. The resulting curve is `clip(0.2 - state, -0.2, 0.2)`: at state 0.3 pu its derivative is -0.1 pu/s. Near the target this is a one-second exponential approach, rather than a constant-rate descent to the target. The CSV and plot show the actual symbolic equation; the script checks the full sweep.

This is a prescribed-input equation check, not a coupled trajectory, ANDES comparison or assertion of what the IEC standard requires. No `.veragrid` network fixture applies to this isolated check. The relay, delay and downstream lag are held outside this evaluation and need connected tests.
