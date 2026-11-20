# SCL1C PI hysteresis signal chain

Run `.venv/bin/python benchmarks/andes_rms/SCL1C_hysteresis/check_hysteresis.py` from the VeraGrid root. The script evaluates the actual built overexcitation PI threshold, switch and state equations for a prescribed PI sum and switch input. It saves a CSV and plot and asserts selected values. It is an isolated component check, with no ANDES counterpart or `.veragrid` network case; it does not establish assembled event behavior.
