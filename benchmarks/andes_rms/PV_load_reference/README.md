# PV-load voltage-reference initialization

Run from the VeraGrid repository root with `.venv/bin/python benchmarks/andes_rms/PV_load_reference/check_reference.py`.

The script constructs 41 `PVLoadBuild` graphs with `Vg0_val` between 0.9 and 1.1 pu. In each, the `Vg0` event initialization expression depends on `Vm` and does not use the supplied value. Evaluating that expression at `Vm=1` gives 1 pu throughout the sweep. The CSV and plot preserve both the requested and evaluated values.

This checks the built initialization expression, not a connected power-flow or time-domain simulation. Runtime event handling and the Q-limit transitions remain to be tested. There is no `.veragrid` network fixture for this isolated check.
