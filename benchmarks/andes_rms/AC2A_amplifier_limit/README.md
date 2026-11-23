# AC2A amplifier limit placement

Run `.venv/bin/python benchmarks/andes_rms/AC2A_amplifier_limit/check_amplifier.py` from the repository root. The script evaluates the actual ExcAC2A amplifier state equation and ExcIEEEAC2A amplifier-input residual and regulator-state equation. With equal `KA=20`, `TA=1`, `VAMIN=-1`, `VAMAX=1`, zero state and a lead-lag output of 2, the derivatives are 40 and 20 respectively. The former applies the VA bounds to the amplifier state; the latter clips the amplifier input and separately bounds the regulator state. The sweep is saved as CSV and figure.

This is an isolated prescribed-input comparison of two VeraGrid CGMES variants, not an ANDES run, complete model equivalence test or standards verdict. The respective regulator state bounds and model parameters have different roles and must be mapped from the applicable source. No `.veragrid` network fixture applies.
