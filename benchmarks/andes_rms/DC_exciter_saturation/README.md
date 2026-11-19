# DC exciter saturation sweep

`check_saturation.py` builds the actual VeraGrid ExcIEEEDC1A symbolic block and isolates its field saturation loss by setting regulator forcing and KE to zero and disabling the lower stop. It compares the resulting expression with the analytical quadratic saturation equation used by ANDES ESDC1A/2A, using the same two samples: `(E1, SE1)=(3.1, 0.33)` and `(E2, SE2)=(2.3, 0.1)`.

The CSV records the full sweep, and the PNG displays both curves and their common sample points. At field state 2.7 pu the losses are approximately 0.49048 and 0.55578 pu. This is an isolated equation comparison, not an ANDES software run, a connected exciter simulation or proof that the source models require the same saturation convention. No `.veragrid` case applies to this isolated sweep.
