# Compound-fed commutator excitation

The supplied 35.2 section 6.23 documents DC4C: 24 CONs and OEL/UEL/SCL/SW1
ICONs, each 1 or 2. The integral label is printed **KJR**; the version-specific
schema preserves that spelling and maps its value to the native integral gain.
This is not the potential-circuit KI. Earlier 33/34 layouts remain unreviewed;
36 inherits provisionally. The source explicitly leaves depicted SCL signals
unused; an actual unreviewed SCL controller still blocks the affected machine.

Physical evidence is archived as the [primary diagram](sources/powerworld_dc4c_diagram.svg),
[parameter/reference page](sources/powerworld_dc4c_reference.html) and
[EMTP description](sources/emtp_dc4c_reference.pdf). The diagram specifies PID
bounds VRMIN/KA to VRMAX/KA, high/low takeover gates after PID, fixed amplifier
limits and multiplication by loaded supply after amplification. Additive maximum
limiting opposes the voltage reference; minimum limiting raises it. Platform
limit enlargement and time-step substitutions are not silently reproduced.
The EMTP text uses a different magnetic fit; the native quadratic loss follows
the supplied source mathematical convention already reviewed for DC4B.

The shared PID rotating-field kernel now distinguishes terminal-fed, compound-fed
and unbounded independent arrangements. Compound rectification loads on winding
VFE = KE*EFD + magnetic loss, rather than generator IFD. Initial winding loss
divided by loaded supply and KA seeds PID. Field washout measures delivered EFD;
the lower field stop permits inward recovery and no arbitrary upper field ceiling
is imposed. A shared physical supply helper also serves AC8C without changing
its exposed parameter names. Saved generated graphs are not rewritten.

Nine native inputs and three outputs are explicitly documented by the builder.
The actual-machine adapter freezes initial field/sensing, connects phasors on
compatible bases, balances real supplementary/minimum bias, and connects absent
takeover limiters to their moving pre-gate demand. Provenance remains on
PsseCircuit. KE=0 automatic calibration and invalid selectors are declined.

24 initial native/shared-kernel checks and 20 conversion checks passed, including
all eight source/location combinations in stored/cloned graphs and actual MNLEX.
Independent frequency-response calculations include field feedback and supply.
A supply-collapse check preserves decaying field memory. Follow-up checks cover
additive maximum sign, unsupported-source whole-machine rejection, catalogue
persistence and editor ports. A loaded-network compiled RMS check passed.
No executable vendor trajectory comparison or full test suite was run.
