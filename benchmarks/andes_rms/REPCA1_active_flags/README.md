# REPCA1 active-path flags

Run `.venv/bin/python benchmarks/andes_rms/REPCA1_active_flags/check_flags.py` from the repository root. The script initializes the archived ANDES case `../REECB_limit/ieee14_reecb1.json`, prescribes internal flag outputs and power errors, and evaluates the generated ANDES residuals and VeraGrid integrator equation. It saves CSVs and a figure.

This is an isolated, prescribed-signal comparison. The ANDES PLflag and Fflag switch outputs are set directly, not changed through a running event; the VeraGrid component has a different interface. No `.veragrid` case or coupled plant trajectory was used.
