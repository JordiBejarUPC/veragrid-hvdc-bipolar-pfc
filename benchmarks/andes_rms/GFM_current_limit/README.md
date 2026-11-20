# Grid-forming current-reference limiter sweep

`check_limit.py` builds the actual `VscGfmBuild` symbolic block and evaluates its two current-reference saturation residuals. It fixes `I_max=1`, measured `iq_c=0`, and the d-axis request at 1 pu, then sweeps the q-axis request from -1.2 to 1.2 pu. The CSV contains the calculated reference components and magnitude; the PNG compares that magnitude with the unit-current circle. At a q request of -1 pu, the reference is `(1, -1)` and its magnitude is `sqrt(2)`.

This is an isolated algebraic evaluation, not an ANDES simulation, a connected converter run, or a claim that the selected inputs are dynamically reachable. The unit circle is a mathematical bound, not an ANDES result. No `.veragrid` case applies to this isolated check.
