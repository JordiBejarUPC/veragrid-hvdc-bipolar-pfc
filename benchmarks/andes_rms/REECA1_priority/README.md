# REECA1 reactive-priority capability

Run `.venv/bin/python benchmarks/andes_rms/REECA1_priority/check_priority.py` from the repository root. It initializes the archived `../WTARA1_initial_pitch/ieee14_wt3.xlsx` ANDES case and evaluates the actual ANDES reactive limiter and active-capability equation alongside the generated VeraGrid current-limit component. It prescribes reactive priority, `Imax=1`, reactive bound 0.5, no active recovery hold, and a VeraGrid active request of 1. A CSV and figure are saved.

The ANDES reactive bound and internal requests are explicitly prescribed after initialization. This is an isolated component check, not a common voltage-fault trajectory or a full controller comparison; no `.veragrid` case was used.

`check_active_priority.py` performs the complementary active-priority check with a prescribed active limit of 0.5 and a VeraGrid reactive request of 1. It evaluates the ANDES active limiter and reactive ceiling against the VeraGrid reactive output and saves its own CSV and plot. Its signals and bounds are likewise prescribed after initialization.
