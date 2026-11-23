# Generated PV current-priority flag dependencies

Run `.venv/bin/python benchmarks/andes_rms/Generated_PV_priority_flags/check_flags.py` from the repository root. The script constructs `PVCurrentSourceBNoPlantControl`, `PVVoltageSourceANoPlantControl` and `PVVoltageSourceBNoPlantControl`. Each graph registers three event variables containing `PQFlag`; none occurs directly in any built state equation, algebraic equation or event-expression value. The CSV records all nine names and counts; the figure summarizes the result.

This is a graph dependency check. It does not run a disturbance, prove how importer/host code handles flags, or establish full equivalence with ANDES. ANDES REECA1/REECB1 explicitly use their own PQFLAG selectors; those controls are related components, not exact complete counterparts for the three assemblies. No network `.veragrid` fixture applies.
