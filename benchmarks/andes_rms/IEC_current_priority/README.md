# IEC current-priority prescribed-input sweep

Run from the VeraGrid repository root with `.venv/bin/python benchmarks/andes_rms/IEC_current_priority/check_priority.py`.

The script evaluates the actual built VeraGrid `WindContCurrLimIEC` algebraic residuals with a 1 pu fault current limit, fault and reactive priority enabled, 1 pu terminal voltage, and a separate 0.5 pu reactive-current ceiling. It sweeps the reactive current command and saves the results and figure. At a 1 pu reactive command, the built active ceiling is 0 pu and the reactive ceiling is 0.5 pu. A purely analytical circle using the capped reactive command instead gives 0.866 pu; this alternative is included to expose the placement of the cap, not as an ANDES result or an assertion of the standard's required behavior.

This is an isolated prescribed-input equation check, not a coupled simulation. The effect in a network depends on how the host connects and limits the command. No `.veragrid` network fixture applies to this isolated check. Mapping ANDES REECA1 flags and limit placement remains necessary before claiming cross-software equivalence.
