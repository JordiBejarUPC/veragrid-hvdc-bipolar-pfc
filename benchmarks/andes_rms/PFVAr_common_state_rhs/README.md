# PFVAr Type2 Common1 state equation

Run from the VeraGrid repository root with `.venv/bin/python benchmarks/andes_rms/PFVAr_common_state_rhs/check_rhs.py`.

The script constructs the actual component and sweeps its own derivative symbol with Q mode selected, integral gain 1 and Q error 0.1. The stored state right-hand side is `derivative - 0.1`, rather than an explicit `0.1`. Under the usual residual `derivative - RHS`, this algebraically leaves 0.1 for every derivative value. The script saves the expression sweep and plot and checks that the built equation actually contains its derivative symbol.

This is an isolated symbolic check, not a coupled solver run or an ANDES simulation. The runtime's treatment of this specific derivative reference and initialization must be tested in a connected case before asserting a solver failure. There is no network `.veragrid` fixture for this check.
