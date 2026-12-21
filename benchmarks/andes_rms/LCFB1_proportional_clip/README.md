# LCFB1 proportional clipping

Run `.venv/bin/python benchmarks/andes_rms/LCFB1_proportional_clip/check_clip.py` from the repository root. The script evaluates the actual built algebraic equations with a limited error of +0.1, proportional gain 1, reference limit ±0.05, enabled TurbLCFB1 and zero base reference. It sweeps integral memory from -0.05 to +0.05. At -0.05, LCFB1 gives +0.05 while TurbLCFB1 gives approximately zero, because the latter clips the proportional term before adding the integral state.

The CSV and plot are prescribed-input equation results, not a coupled simulation or an ANDES result. A connected time-domain test is needed to establish reachability of a particular combination and compare initialization, selectors, anti-windup and host wiring. No `.veragrid` network fixture applies to this isolated check.
