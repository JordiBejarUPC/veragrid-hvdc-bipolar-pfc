# OEL3C input and directional stop

Run `.venv/bin/python benchmarks/andes_rms/OEL3C_input_and_stop/check_oel3c.py` from the repository root. The script inspects the built VeraGrid graph and evaluates its actual integrator derivative for prescribed signals, producing a CSV and figure. This is an isolated component check, without an ANDES reference or `.veragrid` network case.
