# AC9C bounded outputs and integral memories

Run `.venv/bin/python benchmarks/andes_rms/AC9C_integrator_limits/check_integrators.py` from the repository root. The script evaluates the actual AC9C voltage PID and field-current PI state and algebraic equations with proportional and integral gains 1, output bounds ±1, held error +0.5 and integral memories from 0 to 2. Both outputs clip at +1 once memory reaches 0.5, while both integral derivatives remain +0.5 at every sample. CSV and plot are saved here.

This is a prescribed-state component check, not a full AC9C or ANDES simulation. It shows the possibility of continued accumulation under sustained input; it does not demonstrate that this state is reached in a connected case or settle the correct source-model anti-windup semantics. No `.veragrid` network fixture applies.
