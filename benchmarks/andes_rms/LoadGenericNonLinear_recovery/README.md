# Generic nonlinear load recovery equilibrium

Run from the VeraGrid repository root with `.venv/bin/python benchmarks/andes_rms/LoadGenericNonLinear_recovery/check_recovery.py`.

The script evaluates the actual generated VeraGrid active-state derivatives with equal prescribed static and target powers and a one-second recovery time. It saves a CSV and plot and asserts the two slopes. This is a local equation check, not an ANDES simulation, a network trajectory, or an independent interpretation of the CGMES specification. No `.veragrid` case was used in this isolated check.
