# Generated REPCA local structure

Run `.venv/bin/python benchmarks/andes_rms/Generated_REPCA_structure/check_structure.py` from the VeraGrid root. The script treats the block's declared inputs and state variables as known, builds a structural incidence matrix between its algebraic equations and non-input algebraic variables, and saves the incidence, input usage and figure.

The matching is structural, not a numerical Jacobian rank or a complete assembled-system analysis. Some unmatched variables are initialization or display auxiliaries, and a host may supply constraints. No ANDES simulation or `.veragrid` case was used.

`check_power_measurement.py` initializes the archived `../REECB_limit/ieee14_reecb1.json` ANDES case and evaluates the actual ANDES REPCA1 plant-power lag and generated VeraGrid REPCA lag over prescribed measured powers. It saves a CSV and figure. These are related filter paths with prescribed internal values, not a coupled plant trajectory.
