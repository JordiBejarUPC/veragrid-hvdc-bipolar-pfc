# CGMES ST6B output-supply paths

Run `.venv/bin/python benchmarks/andes_rms/CGMES_ST6B_supply/check_supply.py` from the repository root. The script evaluates the actual field-output residuals of the built ExcIEEEST6B and ExcST6B graphs at a prescribed regulator output 2 pu. It holds the IEEE variant's `VbPu` input at 1 pu and varies the non-IEEE variant's terminal voltage, with non-IEEE output lag zero, terminal multiplication enabled, its current-limit gate disabled and its additive XC term zero. At terminal voltage 0.8 pu the computed field outputs are 2 and 1.6 pu, respectively. CSV and plot are saved.

The two models have different interfaces and options; this is a prescribed internal-signal comparison, not evidence of a defect or an ANDES simulation. A host may connect Vb to a voltage-dependent supply, so the fixed-Vb example does not predict all connected responses. No `.veragrid` network case was run.
