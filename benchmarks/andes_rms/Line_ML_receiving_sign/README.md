# Multilinear receiving-end line equations

Run `.venv/bin/python benchmarks/andes_rms/Line_ML_receiving_sign/check_line.py` from the repository root. The script evaluates the actual multilinear and polar residuals with `g=5`, `b=-12`, zero shunts, unit voltages and unity virtual taps. At equal angle the multilinear `Qt` is 24 pu while the polar `Qt` is zero. The receiving-end P and Q differ over an angle sweep; the from-end results agree for these settings. The CSV and plot preserve the actual evaluated outputs.

These are isolated line equations at prescribed voltages, not coupled network or ANDES simulations. A zero-shunt passive line with equal terminal phasors has zero current under the standard pi-line model; the ANDES line is a source-level reference under the mapping described in the audit. No `.veragrid` fixture applies.
