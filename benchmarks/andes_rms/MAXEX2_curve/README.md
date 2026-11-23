# MAXEX2 and OverexcLimX1 inverse-time curves

Run `.venv/bin/python benchmarks/andes_rms/MAXEX2_curve/check_curve.py` from the repository root. The script evaluates MAXEX2's actual procedural delay expression and the actual OverexcLimX1 algebraic time output with matched points (1.1, 60 s), (1.2, 30 s), (1.5, 15 s). At a measurement of 2.0 pu rated, MAXEX2 extrapolates the last segment down to 0 s; OverexcLimX1 holds 15 s. Both match between the first and third points. The CSV and plot preserve the sweep.

The MAXEX2 expression feeds a history-delay contact, whereas OverexcLimX1 exposes a curve and active flag without a trip/reset contact. This prescribed-input check does not compare equivalent complete limiter behavior, simulate changing inputs, establish the applicable standard, or run ANDES. No network `.veragrid` fixture applies.

`check_interrupted_contact.py` binds the built MAXEX2 `TimeDelayLogic` to a minimal interpreted runtime mapping and feeds accepted samples every 0.1 s. With matched times 2, 1.5 and 1 s at the three curve points, measurement is 1.5 pu from 1.0 to 1.5 s and 0.9 pu otherwise. The actual history contact becomes high from 4.1 through 4.5 s, after the overload has ended, because the post-recovery evaluated delay is 3 s. A separately constructed sustained-on timer using the same source and delay stays low for this short pulse. CSV and plot are `interrupted_contact.*`.

This is a procedural-logic replay, not a coupled DAE or a full limiter-output simulation. The output integrator receives the current measurement as well as the delayed contact; a high delayed contact alone does not establish a negative correction or protection operation. The sustained timer is a counterfactual, not an ANDES result.
