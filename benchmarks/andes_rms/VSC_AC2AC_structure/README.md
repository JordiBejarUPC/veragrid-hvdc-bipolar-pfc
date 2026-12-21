# VSC AC2AC equation structure

Run `.venv/bin/python benchmarks/andes_rms/VSC_AC2AC_structure/check_structure.py` from the repository root. The actual built block declares four algebraic residuals and five algebraic unknowns; its residual Jacobian at one prescribed numerical point is 4×5 with rank 4. It also lists `iac` and `phi_ac` as outputs although neither is an input or declared algebraic unknown in that block. The incidence table, numerical Jacobian, summary and plot are saved here.

This checks the isolated graph, not a solved converter network. A host could supply an additional control equation or other connections; its assembly must be inspected before claiming a system-level singularity. The selected point is not asserted to be a physical equilibrium. No `.veragrid` fixture or ANDES run is involved.
