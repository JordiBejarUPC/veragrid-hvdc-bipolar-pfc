# ElmTr3 PowerFactory comparison

The [baseline](elmtr3_baseline_overlay.png) and [MV-fault](elmtr3_fault_overlay.png) plots compare PowerFactory and VeraGrid at all three terminals of a fixed-tap three-winding transformer. The [fault residual plot](elmtr3_fault_residual.png) shows VeraGrid minus PowerFactory for each of the nine signals.

The source is `src/tests/data/grids/DGS/native_elmtr3_pf2024_20261120/elmtr3.dgs`. PowerFactory imported that DGS and produced 0.5 s RMS traces with a 100-ohm inductive fault at the 33-kV MV bus from 0.1 to 0.3 s. VeraGrid used a 1 ms Backward Euler step. Maximum absolute differences across the fault trace were 9.81e-5 pu in voltage, 9.57e-4 MW in active power, and 2.42e-3 MVAr in reactive power. The baseline matches within 1.96e-6 pu and 2.15e-8 MW.

`src/tests/FileFormats/PowerFactory/test_dgs_transformer3w_native.py` compares all nine native time series and checks saved-grid replay. It also validates fixed +1 taps on each of the HV, MV, and LV windings against separate PowerFactory DGS exports and fault runs. These comparisons do not exercise automatic tap control.
