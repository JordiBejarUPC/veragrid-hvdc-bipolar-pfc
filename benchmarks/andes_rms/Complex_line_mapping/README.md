# Complex line external mappings

Run `.venv/bin/python benchmarks/andes_rms/Complex_line_mapping/check_mapping.py` from the repository root. The script constructs the actual complex line and records its external mapping targets, their declaration and residual membership. `Vf_complex` and `Vt_complex` map to `If_complex` and `It_complex`, neither of which occurs in the built residuals; `Sf_complex` and `St_complex` map to the scalar `Pf` and `Pt`. The rectangular voltage and active/reactive power mappings are separate and present.

This is a graph inspection, not a network simulation. Whether the complex mappings are used or replaced by the host must be checked before asserting a runtime failure. No network fixture applies to this isolated inspection.
