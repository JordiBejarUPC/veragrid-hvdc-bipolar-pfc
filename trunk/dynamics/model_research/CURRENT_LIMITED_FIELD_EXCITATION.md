# Current-limited static field regulation

The supplied 35.2 section 6.80 defines ST6C with 25 CONs and OEL/UEL/SCL/SW1
ICONs. Limiter selectors are 1–4; the supply selector is 1–2. The source prints
VMMAX twice at J+16/J+17. The explicit modern schema calls the second value
**VMMIN**, supported by the independent physical firing-limit diagram. Source
KDA/TDA define an additional filtered derivative path around the documented
outer proportional/integral loop. Earlier 33/34 layouts remain unreviewed;
36 is provisional. Depicted SCL signals are unused by this source implementation.

Independent primary evidence is archived as the [physical diagram](sources/powerworld_st6c_diagram_1.svg),
[location key](sources/powerworld_st6c_diagram_2.svg),
[parameter page](sources/powerworld_st6c_reference.html) and
[EMTP specification](sources/emtp_st6c_reference.pdf). These resolve the earlier
RTE figure's missing feedback gain and ambiguous source label. ST6B remains
separately pending because its sixteen-CON record leaves available supply VB
externally defined; no extra source constants or defaults are invented.

The live outer PID ceiling is
`min(VAMAX,max(VRMIN,KLR*(KCI*ILR-IFD)))`.
KCI scales the current reference. The current limiter moves the outer capability,
not a post-amplifier low gate. Inner command is
`clip(KM*(VA-VG)+KFF*VA,VRMIN,VRMAX)`, followed by optional output takeover gates
and a separately bounded firing lag. VG filters **KG times firing command before
supply multiplication**. The source bridge loads on generator IFD. Consequently
`VM0=EFD0/VB0` and `VA0=VM0*(1+KM*KG)/(KM+KFF)` balance initial field regulation.

Limiter choices are error addition, input takeover, post-input-gate addition,
and output takeover. Supplement always adds after input gates. Signed sums and
actual auxiliary bias determine reference; absent takeover signals follow exposed
moving pre-gate outputs. The native interface has ten inputs and five outputs.
Five full-order memories reduce exactly for disabled PID and zero-time paths.
Native docstrings describe behavior, ports, units and operating-point feasibility
without source-product attribution. Provenance remains in PsseCircuit.

18 initial native checks and 70 conversion checks passed, including all 16 limiter
pairs with both source choices in stored/cloned graphs, four actual-MNLEX choices,
and release boundaries. Independent transfer checks distinguish pre-supply
feedback; current-capability checks verify KCI placement, anti-windup and inward
recovery. Sixteen disturbed routing checks independently exercise all locations.
The actual loaded-network compiled RMS check passed. Exact vendor numerical
switching trajectories remain unverified. Initial supply and all capabilities
must admit the operating point; no automatic capability enlargement is claimed.
