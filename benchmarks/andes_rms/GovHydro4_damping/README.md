# GovHydro4 and ANDES HYGOV4 damping expression

Run `.venv/bin/python benchmarks/andes_rms/GovHydro4_damping/check_damping.py` from the repository root. The script evaluates the actual CGMES `gov_hydro4.py` output residual, holding the hydraulic-power term at zero, `Dturb=0.1` and speed deviation 0.01. Its damping contribution is -0.001 pu independently of gate opening. The analytical ANDES HYGOV4 output term is `-Dturb*speed_deviation*gate`, which is -0.0005 pu at gate 0.5 under an equal-numeric parameter mapping. The CSV and plot show the gate sweep.

This is an isolated expression comparison, not an ANDES run or a physically consistent coupled operating-point trajectory: head and flow are prescribed separately. Model naming, damping parameter bases and signs must be mapped before deciding which implementation is appropriate. No `.veragrid` network fixture applies.
