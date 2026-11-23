# ElmTr3 tap convention from a two-bus equivalent

An ElmTr3 has three physical terminals, so the probe keeps the HV source and MV load energized while disconnecting the LV load. The LV bus remains attached to the transformer; its terminal flow is below 3e-6 MVA in the tap cases. The copied PowerFactory project was deleted after the run. The source project is `VeraGrid Native ElmTr3 20261120`, imported from `src/tests/data/grids/three_winding_transformer_powers.dgs`.

`tr3_two_bus_probe.py` ran on VM100 PowerFactory 2024 as job `0b1c3befbf334136ae3b67520af78f75`. `probe.json` records two MV load levels (5 + j2 and 10 + j4 MVA) for each neutral, HV +1, and MV +1 tap. All six load flows and DGS exports returned code zero. Each exported DGS is included here.

For the MV terminal, define complex per-unit voltage `V` from `m:u` and `m:phiu`, and injected current `I = conjugate(S / V)` from `m:P:busmv` and `m:Q:busmv` on 100 MVA. The two load points determine the affine equivalent `V = A + Z I`: `Z = (V_high - V_low)/(I_high - I_low)` and `A = V_low - Z I_low`. The LV flow is negligible, so this identifies the energized HV–MV path. PowerFactory's fitted values are:

| Tap case | Fitted A | Fitted X (pu) | Expected from 0.3 + 0.3 pu star legs |
| --- | ---: | ---: | --- |
| Neutral | 0.999999884 | 0.599999826 | `A = 1`, `X = 0.3 + 0.3` |
| HV +1 | 0.990098909 | 0.594088609 | `A = 1/1.01`, `X = 0.3/1.01² + 0.3` |
| MV +1 | 1.009999888 | 0.606029781 | `A = 1.01`, `X = 0.3 + 0.3*1.01²` |

This is direct evidence of PowerFactory's **two-terminal equivalent** for this transformer and tap setup. It does not assert PowerFactory's internal three-terminal admittance matrix. VeraGrid now retains nominal winding reactance 0.3 pu and stores `1/tap²` as an impedance factor at each position. Its branch compiler applies that factor to the admittance, and its RMS static mapper uses the same effective impedance. The neutral and tapped imports converged at both loads; their MV voltage magnitudes were within 2e-6 pu of the native values. Using nominal 0.3 pu with no impedance factor increased the MV voltage error to 1.3e-4 pu at low load and about 2.9e-4 pu at high load. Moving an imported tap from +1 to neutral and recompiling power flow also matched the native neutral case within 2e-6 pu.
