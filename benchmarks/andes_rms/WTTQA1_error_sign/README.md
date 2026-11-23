# WTTQA1 PI error signs

Run `.venv/bin/python benchmarks/andes_rms/WTTQA1_error_sign/check_sign.py` from the repository root. It initializes the archived ANDES IEEE14 wind case and evaluates the actual ANDES selector residual against the generated VeraGrid torque-integrator derivative for prescribed speed or power deviations, KIP=1 and interior bounds. A CSV and figure are saved.

The power-mode comparison prescribes the ANDES instantaneous power and VeraGrid filtered power to the same value. It does not test the filter dynamics, voltage-fault behavior or a coupled wind-plant trajectory, and uses no `.veragrid` case.

`check_fault_freeze.py` prescribes an equal PI input error separately in each model and toggles the voltage-dip signal. With unit integral gain and an interior state, ANDES retains the same integral rate while VeraGrid freezes it. This isolates freeze behavior from the separately documented opposite physical error conventions; it is not a coupled fault simulation.

`check_power_filter_step.py` applies a prescribed 0.8-to-1.0 power step and advances a shared 0.1 s lag with 0.01 s backward-Euler steps. It evaluates and asserts the actual ANDES and VeraGrid filter derivatives at each prescribed point, and compares their PI paths after negating VeraGrid's rate to account for the separately checked sign difference. It saves a CSV and plot; this is an offline input/filter experiment rather than a coupled wind-plant simulation.
