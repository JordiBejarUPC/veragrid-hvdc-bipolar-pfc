# Generated BESSCB SOC current limits

Run `.venv/bin/python benchmarks/andes_rms/BESS_generated_soc_limits/check_limits.py` from the repository root. The script evaluates the actual generated BESSCB `ipMaxPu` residual, substitutes that result into the actual `ipMinPu` residual, and sweeps SOC with `SOCmin=0.2`, `SOCmax=0.8`, `Imax=1`, voltage-dependent active cap 1 and reactive command 0. At SOC 0.1 both built limits are zero; at SOC 0.5 they are -1 and +1. At SOC 0.9 the lower limit is zero and the upper is +1.

The dashed comparison is the analytical ANDES ESD1 form under the explicit convention positive current discharges and negative current charges, with the same nominal current capability and no other active constraints. It keeps the charging limit at -1 below minimum SOC. Boundary equality and numerical deadbands can differ and are not established by this plot. This is a prescribed-input residual check, not a coupled battery or ANDES simulation; no `.veragrid` fixture applies.
