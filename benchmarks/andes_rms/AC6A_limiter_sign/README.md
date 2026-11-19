# CGMES AC6A limiter filter: symbolic comparison

Run from the repository root:

```sh
.venv/bin/python benchmarks/andes_rms/AC6A_limiter_sign/check_sign.py
```

The script builds both actual VeraGrid CGMES templates and evaluates their field-limiter filter-state derivatives over 181 exciter-voltage values. It sets both filter memories to zero and uses matching values of KE=1.6, KD=1.91, Ifd=1, TH=0.08, VFELIM=19 and the common default exponential-saturation samples. The derivatives are equal and opposite throughout this sweep; assertions verify this and both signs. At Ve=10 they are approximately +233.424 and -233.424 pu/s. The CSV and figure contain all samples.

This evaluates an internal filter derivative at prescribed inputs; it does not solve either full dynamic model, compare ANDES, or decide which source diagram is correct. The large derivative reflects the chosen fixed filter memory and is not a predicted trajectory. There is no network or `.veragrid` file for this isolated component check.
