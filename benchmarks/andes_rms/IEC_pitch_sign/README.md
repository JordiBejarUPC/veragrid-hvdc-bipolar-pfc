# IEC pitch power-error sign: symbolic component check

Run from the repository root:

```sh
.venv/bin/python benchmarks/andes_rms/IEC_pitch_sign/check_sign.py
```

The script constructs the actual VeraGrid IEC pitch block with unit power-integral gain, instantaneous actuator and wide pitch bounds. At nominal speed and reference power 0.5 pu, it evaluates the power-integral derivative while sweeping the prescribed power order. The analytical reference is ANDES WTPTA1's `Pord-Pref` power-PI input, with `PwtRef` mapped to `Pref`; the unit gain and inactive limits make the signs directly comparable. At power order 0.8 pu, the VeraGrid derivative is -0.3 and the ANDES input is +0.3. Assertions verify the opposite values across the sweep; the CSV and plot contain all samples.

This is a prescribed-input component check, not an ANDES execution or coupled simulation. Reference semantics, source conventions, pitch units, initialization and active actuator/PI limits require independent verification. No network or `.veragrid` case applies to this isolated test.
