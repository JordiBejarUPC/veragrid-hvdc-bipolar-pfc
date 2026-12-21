# Generated wind and battery current-priority flags

Run `.venv/bin/python benchmarks/andes_rms/Generated_REEC_priority_flags/check_flags.py` from the repository root. The script constructs WT4A, WT4B, WTG4A, WTG4B and BESSCB generated assemblies. Each registers three event variables containing `PQFlag`; none occurs directly in its state equations, algebraic equations or event-expression values. The CSV records all fifteen flag names and counts; the figure summarizes the result.

This is a graph dependency check and does not identify the priority hard-coded in the existing equations. Host or importer substitutions, other versions of these models and active current-limit behavior require separate checks. ANDES REECA1/REECB1 priority switches are related control components, not direct full-assembly equivalents. No `.veragrid` network fixture applies to this isolated inspection.
