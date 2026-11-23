# Coupled ElmVscmono internal current control probe

PowerFactory 2024 job `5afb4e3fd3f2485aba64786e55a4df68` used an isolated copy of `VeraGrid DGS Fixtures bess 20261109` and selected `iVIsource=0`, `i_ctrl=1`. `coupled_internal_current_control.dgs` is the resulting native export. Load flow, RMS initialization, and export returned code 0.

The native simulation returned code 1 and reported interruption at 3 ms, even though the configured voltage step was at 100 ms and the requested stop time was 90 ms. No valid time series exists for this case. The complete PowerFactory messages are retained in `manifest.json`, and `export_native.py` contains the procedure. This is a failure reference for future model work, not a trajectory validation case.
