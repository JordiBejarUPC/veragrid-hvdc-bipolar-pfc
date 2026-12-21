# ExcST4B field-feedback limit placement

Run `.venv/bin/python benchmarks/andes_rms/ExcST4B_feedback_limit/check_feedback.py` from the repository root. The script evaluates the actual built `FieldIntegralPu` derivative with PI stops inactive, `KG=2`, `VGMAX=5`, `KIM=1`, zero proportional gain and a prescribed regulator output of 10. ExcST4B subtracts `KG*min(Efd, VGMAX)`; ANDES ESST4B's VG block uses `min(KG*Efd, VGMAX)`. At Efd=3 their corresponding PI drives are 4 and 5. The CSV and plot show the sweep.

The ANDES line is an analytical evaluation of its VG expression, not an ANDES run or proof that these complete models share all parameters. Signals are prescribed independently and may not represent a connected equilibrium. No network `.veragrid` fixture applies.
