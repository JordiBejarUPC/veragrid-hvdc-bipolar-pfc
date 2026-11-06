# Two-stage brushless excitation

The supplied 35.2 Model Library sections 6.7–6.8 define AC6C and AC6C2 on
printed pages 144–147. Both have 25 CONs in the order
`TR KA TA TK TB TC VAMAX VAMIN VRMAX VRMIN TE VFELIM KH VHmax TH TJ KC KD KE E1 SE1 E2 SE2 VFEMAX VEMIN`.
AC6C has OEL/UEL ICONs; AC6C2 adds a 0/1 VR-limit voltage-dependency ICON.
The source parser uses `VHMAX` as a stable internal spelling of `VHmax`.
The supplied 33.10/34 profiles do not establish these direct records, so their
schemas remain unreviewed. Version 36 currently inherits the 35 layout
provisionally.

The physical equations follow the archived PowerWorld AC6C diagrams and the
independent EMTP reference in `SOURCES.md`. Sensed terminal voltage passes through
TR. KA and unbounded `(1+s TK)/(1+s TA)` regulation feed a
`(1+s TC)/(1+s TB)` stage whose memory tracks its VAMIN/VAMAX bounded output.
The UEL high gate and OEL low gate follow in that order. OEL summation subtracts
from voltage error; UEL summation adds. A generator-current-equivalent feedback
`clip(KH*(VFE-VFELIM), 0, VHMAX)` feeds `(1+s TJ)/(1+s TH)` and subtracts
after the gates, so the lead output can briefly exceed VHMAX.

Forcing is clipped at VRMIN/VRMAX times live terminal magnitude in AC6C and
AC6C2 flag 1. AC6C2 flag 0 keeps fixed forcing limits. The rotating field
balances forcing against `KE*VE + SE(VE)*VE + KD*IFD`; the loaded diode bridge
maps VE to delivered EFD. VEMIN and VFEMAX impose directional field-memory
stops. Initialization inverts the bridge and solves the clipped feedback and
regulator reference from the actual machine field point. Improper positive-lead
zero-lag stages and invalid selector/parameter domains reject the whole machine.

Five full-order states and exact zero-time reductions are checked independently.
Focused tests cover transfer response, initialization, clipped-feedback ordering,
terminal-collapse limit selection, four OEL/UEL combinations, 35.2 parsing,
real-machine attachment with an actual stabilizer and minimum limiter, stored
model initialization and editor/catalogue interfaces. The batch does not claim
vendor trajectory equivalence or older direct-record support. AC6A and ESAC6A
retain their separate unreviewed non-windup rules.
