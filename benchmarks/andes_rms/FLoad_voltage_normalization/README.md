# Frequency-dependent load voltage normalization

Run `.venv/bin/python benchmarks/andes_rms/FLoad_voltage_normalization/check_voltage.py` from the VeraGrid root. It loads the archived IEEE14 wind workbook in `../WTARA1_initial_pitch/`, adds an ANDES FLoad, saves the added-device case to JSON, and initializes the system. It then prescribes identical voltage samples, nominal frequency, exponent 1.2, initial voltage 0.95 and initial power 1 in the actual ANDES and VeraGrid power equations. It saves CSV and plot results.

This is an isolated equation sweep after system initialization, not a coupled network trajectory. The ANDES power coefficient is explicitly overridden to match the prescribed initial point. No `.veragrid` network case was simulated.
