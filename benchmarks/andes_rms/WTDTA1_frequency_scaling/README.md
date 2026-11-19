# WTDTA1 shaft-frequency mapping

Run `.venv/bin/python benchmarks/andes_rms/WTDTA1_frequency_scaling/check_stiffness.py` from the repository root. It initializes the archived ANDES IEEE14 wind case, evaluates the actual ANDES stiffness service and shaft-torque derivative, and derives VeraGrid's stiffness from its generated generator-speed equation by perturbing shaft twist. The script compares equal numerical frequency values and the `2π` mapping, with common H=4 and Htfrac=0.6, and saves a CSV and figure.

Parameters and internal states are prescribed after initialization. This checks local equations and coordinate scaling, not imported data conventions or a coupled drivetrain trajectory; no `.veragrid` case was used.

`check_two_mass_states.py` evaluates actual turbine-speed, generator-speed and shaft-torque derivatives under the same mapped frequency and shaft coordinate at 101 prescribed points. It saves a separate CSV and plot. VeraGrid's additional rotor-angle deviation is not compared, and this is not an integrated trajectory.

`check_one_mass.py` evaluates the actual ANDES equations with Htfrac represented by zero turbine inertia and zero stiffness, prescribing a shaft torque that satisfies the zero-mass residual at each point. It compares the generator derivative with VeraGrid's one-mass branch. The points vary shaft torque independently, even though the ANDES zero-stiffness shaft state is frozen; they are not an integrated trajectory or a test of how ANDES's DAE solver handles zero mass.

`check_initial_values.py` compares the actual ANDES initialization calls with VeraGrid's initialization expressions at 101 prescribed speeds from 0.9 to 1.1 pu, with equal mechanical and electrical power of 0.8 pu and the mapped frequency and shaft coordinate. Both speed values and shaft torque agree within 1e-12; the ANDES local differential residuals are also below 1e-12. VeraGrid initializes its additional rotor-angle deviation to zero. This isolates the drivetrain initialization and does not establish the initial values of a connected turbine and controller assembly; no `.veragrid` case was used.
