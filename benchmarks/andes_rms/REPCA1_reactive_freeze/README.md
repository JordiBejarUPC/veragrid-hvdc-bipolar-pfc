# REPCA1 reactive freeze

Run `.venv/bin/python benchmarks/andes_rms/REPCA1_reactive_freeze/check_freeze.py` from the repository root. The check initializes the archived `../REECB_limit/ieee14_reecb1.json` ANDES case, captures a 0.1 input using ANDES VarHold, then prescribes its hold and a changing live error. It evaluates actual ANDES PI residuals and the generated VeraGrid equations with unit gains and an interior integral state. A CSV and plot are saved.

The check prescribes internal signals and the ANDES freeze flag; it is not an event-driven or coupled plant simulation. No `.veragrid` case was used.
