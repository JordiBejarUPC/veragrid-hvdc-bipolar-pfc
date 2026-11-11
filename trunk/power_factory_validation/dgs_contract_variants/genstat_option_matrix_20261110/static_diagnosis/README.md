# Static origin of the initial-reference discrepancy

Native snapshot job: `5808c1d2fffe40b0b70a49c739d8c58d`. It reads load flow
from the copied PPC-matrix fixture project. No source parameters are changed.
`native_snapshot.json` and `veragrid_snapshot.json` retain the results.

## Observed operating-point errors

| Quantity | Native | Imported VeraGrid |
|---|---:|---:|
| Generator bus voltage (pu) | 1.016329598 | 1.015308073 |
| POI voltage (pu) | 1.004778221 | 1.004743721 |
| Grid-side POI Q (Mvar) | 0.990002648 | 0.965531316 |
| Generator bus angle (deg) | 31.548171 | 1.476014 |

The 0.0244713 Mvar POI Q difference is 0.00268916 pu on the native meter's
9.1 MVA base. It accounts for the Q-reference initialization difference.

Three static discrepancies are directly visible:

1. `LS_AMD` is a typeless native cable. Its exported ElmLne row contains length
   and connectivity but no electrical parameters, and no TypLne reference.
   The importer leaves an almost ideal line: R≈0, X=1e-5 pu, B≈0. Native
   terminal data show finite series impedance and capacitive charging.
   Recovering the symmetric pi equivalent from terminal phasors and powers
   gives approximately R=0.00352760, X=0.00394533, B=0.000299792 pu.
   This is evidence of incomplete export plus an inappropriate default, not
   authorization to invent the missing values in ordinary DGS imports.
2. `LA_AMD` points to a tower type. Imported R=0.11894188 and X=0.10724686 pu
   differ from the operating-point equivalent recovered from native terminals:
   R=0.12859847 and X=0.13359305 pu. Charging agrees closely. A 35 kV conductor
   rating versus 34.5 kV buses is a candidate in the conversion path; it does
   not alone explain the complete difference. The exact allocation among base,
   matrix/geometry, temperature and effective line settings remains to be
   verified from richer native attributes before a production repair.
3. The transformer exports vector-group clock 11. The balanced imported model
   has zero tap phase, while native LV voltage has the expected approximately
   +30 degree displacement. The clock is stored as metadata but is not reflected
   in the observed balanced load-flow angle. This is separate from the dominant
   magnitude/POI-Q discrepancy in this radial network.

## Diagnostic reconstruction

`check_static_hypothesis.py` reconstructs the two line pi equivalents from
independent native terminal voltages and powers:

    If = conjugate(Sf / Vf), It = conjugate(St / Vt)
    Yhalf = (If + It) / (Vf + Vt)
    Zseries = (Vf - Vt) / (If - Yhalf * Vf)

All quantities above are on the same system per-unit base. The diagnostic then
sets these local line parameters and applies the transformer's -30 degree
from-to phase shift. It reruns VeraGrid load flow with its original imported
injections. It does not alter any raw export or production importer.

Results: POI voltage magnitude error is approximately 5e-10 pu. MV junction
errors fall to about 7e-8 pu; the generator-side voltage error falls from
0.0010215 to 0.0000224 pu. A smaller discrepancy remains around transformer/
collector modelling; the diagnostic does not establish full static equivalence.
The native snapshot was rerun after the original export; its solved generator
P differs by approximately 1.3e-6 MW from the stored input.

This calculation identifies where the major errors enter, but it is a
parameter-recovery experiment. It is not an independent validation of an
implemented static-import fix. Before fixing ordinary imports, export the
missing line fields and resolve the tower conversion against native effective
parameters. The source transformer phase handling also needs a targeted fix.

## Why valid initialization did not detect this

RMS initialization finds a state consistent with VeraGrid's own load flow.
It does not require that load flow to equal PowerFactory's. Different native
meter values seed different PPC references. Applying the same absolute final
reference then applies different increments. In Q-V mode, the native increment
is 0.002 pu, versus approximately 0.00419690 pu in VeraGrid. A roughly doubled
response is therefore not evidence, by itself, of a doubled controller gain.

The existing comparison reports retain the unscaled results and separately
normalize by input increment only as a gain/shape diagnostic. They should not
be labelled full native trajectory parity until the static discrepancies are
resolved.
