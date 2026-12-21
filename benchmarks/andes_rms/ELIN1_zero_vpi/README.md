# ExcELIN1 zero-VPI construction

Run `.venv/bin/python benchmarks/andes_rms/ELIN1_zero_vpi/check_build.py` from the repository root. The script constructs the actual CGMES ELIN1 builder at five VPI values and saves `construction_results.csv`. At `vpi=0`, validation succeeds but construction raises `UnboundLocalError` because `required_limited_output` is assigned only in the nonzero branch and is later used unconditionally. The sampled nonzero values construct successfully; this says nothing about their physical validity or simulation behavior.

This is a construction check, not an ANDES or network simulation; no `.veragrid` fixture applies. Resolving the intended zero-gain physics or rejecting that setting needs a separate implementation decision.
