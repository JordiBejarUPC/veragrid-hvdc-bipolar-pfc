# Transformer and converter consistency audit

Audit transformer terminal admittances and ideal VSC PF consistency.

Transformer scope: balanced positive sequence, unit ratio/tap, linear cores.
VSC scope: ideal averaged bridges in active/reactive power control, not the
small-signal admittance of PLL/current-loop/GFM controllers.


Transformer mismatch: relative Frobenius terminal-admittance error. Positive sequence, 50 Hz, unit tap.

| Case | EMT model | Step (us) | Mismatch (%) | Match |
| --- | --- | ---: | ---: | --- |
| series_only | coupled_winding | continuous | 0.00995063 | False |
| series_only | coupled_winding | 10 | 0.0100325 | False |
| series_only | coupled_winding | 5 | 0.00997108 | False |
| series_only | xfmr_default_capacitance | continuous | 0.00223252 | False |
| series_only | xfmr_default_capacitance | 10 | 0.00229001 | False |
| series_only | xfmr_default_capacitance | 5 | 0.00224675 | False |
| series_only | xfmr_zero_capacitance | continuous | 0 | True |
| series_only | xfmr_zero_capacitance | 10 | 8.18385e-05 | True |
| series_only | xfmr_zero_capacitance | 5 | 2.04596e-05 | True |
| core_loss | coupled_winding | continuous | 0.00995058 | False |
| core_loss | coupled_winding | 10 | 0.0100324 | False |
| core_loss | coupled_winding | 5 | 0.00997103 | False |
| core_loss | xfmr_default_capacitance | continuous | 0.00744873 | False |
| core_loss | xfmr_default_capacitance | 10 | 0.00746616 | False |
| core_loss | xfmr_default_capacitance | 5 | 0.00745301 | False |
| core_loss | xfmr_zero_capacitance | continuous | 0.0071063 | False |
| core_loss | xfmr_zero_capacitance | 10 | 0.00710677 | False |
| core_loss | xfmr_zero_capacitance | 5 | 0.00710633 | False |
| magnetizing | coupled_winding | continuous | 0.0502262 | False |
| magnetizing | coupled_winding | 10 | 0.0503064 | False |
| magnetizing | coupled_winding | 5 | 0.0502463 | False |
| magnetizing | xfmr_default_capacitance | continuous | 0.0710629 | False |
| magnetizing | xfmr_default_capacitance | 10 | 0.0710646 | False |
| magnetizing | xfmr_default_capacitance | 5 | 0.0710633 | False |
| magnetizing | xfmr_zero_capacitance | continuous | 0.0710278 | False |
| magnetizing | xfmr_zero_capacitance | 10 | 0.0710278 | False |
| magnetizing | xfmr_zero_capacitance | 5 | 0.0710278 | False |
| core_loss_and_magnetizing | coupled_winding | continuous | 0.050226 | False |
| core_loss_and_magnetizing | coupled_winding | 10 | 0.0503062 | False |
| core_loss_and_magnetizing | coupled_winding | 5 | 0.050246 | False |
| core_loss_and_magnetizing | xfmr_default_capacitance | continuous | 0.0714166 | False |
| core_loss_and_magnetizing | xfmr_default_capacitance | 10 | 0.0714184 | False |
| core_loss_and_magnetizing | xfmr_default_capacitance | 5 | 0.071417 | False |
| core_loss_and_magnetizing | xfmr_zero_capacitance | continuous | 0.0713817 | False |
| core_loss_and_magnetizing | xfmr_zero_capacitance | 10 | 0.0713817 | False |
| core_loss_and_magnetizing | xfmr_zero_capacitance | 5 | 0.0713817 | False |

Ideal VSC checks: 16/16 passed.
Both P directions, both Q signs, 1 and 100 MVA bases, 0.01 pu losses; 65 samples over one cycle.
Evaluate the actual symbolic algebraic, differential and initialization equations on PF-derived currents.
These are operating-point consistency checks, not a fixed admittance or converter control-loop stability test.
Transformer results use the linear equivalent circuits of the current templates. They do not validate saturation, vector groups, nonunit taps or unbalanced operation.
