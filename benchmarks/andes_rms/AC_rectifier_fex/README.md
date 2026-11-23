# AC rectifier FEX characteristic

`check_fex.py` evaluates VeraGrid's actual symbolic `_esst3a_fex` expression and compares it with the ordered piecewise branch formulas in ANDES ESAC1A. The CSV includes the sweep, exact boundaries and nearby points; the PNG plots both factors and their difference.

At normalized loading 0.75, VeraGrid selects the last linear branch and returns `0.433`, while ANDES's ordered `<=` branches select the middle square-root branch and return approximately `0.433012702`. The sampled maximum absolute difference is `1.27019e-5`. This is an isolated characteristic comparison using an analytical transcription of the ANDES branches, not an ANDES simulation or a connected exciter benchmark. No `.veragrid` case applies to this sweep.
