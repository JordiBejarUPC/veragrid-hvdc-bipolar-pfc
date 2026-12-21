# ExcELIN2 zero-time field reduction

Run `.venv/bin/python benchmarks/andes_rms/ExcELIN2_zero_time/check_reduction.py` from the repository root. It builds the actual ExcELIN2 graph with TE2=0 and TE2=0.1, holding all other settings and prescribed inputs equal. Across the field-voltage sweep, the zero-time algebraic residual equals the field value minus 0.1 times the positive-time derivative. The residual that sets the positive-time derivative to zero is only negative 0.1 times that derivative. Their difference is therefore the field value: at 0.5 pu it is 0.5. CSV and plot are saved.

This establishes an equation-level inconsistency between the two branches under equal inputs, not an independent claim that either matches the CGMES source. No network simulation or ANDES equivalent was run.
