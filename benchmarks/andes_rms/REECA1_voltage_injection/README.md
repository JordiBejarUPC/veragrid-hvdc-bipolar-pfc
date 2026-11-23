# REECA1 voltage-support injection

Run `.venv/bin/python benchmarks/andes_rms/REECA1_voltage_injection/check_injection.py` from the repository root. It initializes the archived `../WTARA1_initial_pitch/ieee14_wt3.xlsx` ANDES case, prescribes an active voltage dip and the post-deadband error, and compares actual generated ANDES and VeraGrid injection expressions before final current limiting. It saves a CSV and plot.

This prescribes internal signals and does not exercise event pickup, deadband transitions, recovery hold, the total-current limit, or a coupled fault. No `.veragrid` case was used.

`check_fault_thresholds.py` separately evaluates ANDES's actual voltage limiter and VeraGrid's generated fault flag at and around Vdip=0.9 and Vup=1.1. It saves `fault_thresholds.csv` and a plot. This is an instantaneous boundary check, not an event-driven trajectory.
