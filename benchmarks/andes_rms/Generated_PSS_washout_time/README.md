# Generated stabilizer washout parameters

Run `.venv/bin/python benchmarks/andes_rms/Generated_PSS_washout_time/check_washout.py` from the repository root. The script constructs PssKundur, Pss1aOmega and Pss1aPgen, varies their registered `tW` or `t5`, and evaluates the actual washout memory derivative with unit input-memory difference. All remain 0.1 pu/s because their internal derivative time is a separate constant 10 s. It also records zero direct runtime-equation and event-expression references for the registered washout parameters and, in the two PSS1A graphs, registered `A1` and `A2` parameters. CSVs and plot are saved here.

The `1/requested time` curve is an analytical memory-equation reference, not an ANDES simulation. A host or importer could update separate internal variables; that wiring, initialization and complete stabilizer dynamics require connected tests. No `.veragrid` fixture applies to the isolated check.
