# DEC3A relay parameter bindings

Run `.venv/bin/python benchmarks/andes_rms/DEC3A_parameter_binding/check_binding.py` from the repository root. The script builds DEC3A with `vtmin=0.8` pu and `tdr=0.2` s and inspects its actual pickup/dropoff procedural expressions. The pickup threshold and drop delay are `Const` expressions created from those construction values. It changes the separately registered canonical `vtmin` and `tdr` event entries over 0.6–1.0 and evaluates the built comparison at terminal voltage 0.75: pickup remains true and the relay delay expression remains 0.2 s. CSV and plot are saved.

This directly tests the built expressions and changed event entries, not a running compiled solver or host update/rebuild mechanism. Initial CGMES conversion passes parsed settings to the constructor. No ANDES DEC3A counterpart or paired `.veragrid` case is used.
