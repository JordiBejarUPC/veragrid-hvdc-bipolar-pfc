# Renewable generation controls

## Evidence and release boundaries

The EPRI June 2015 guide (report 3002006525) and WECC's January 2014
second-generation specification describe the coordinated REGC_A, REEC_A and
REPC_A chain. Both are downloaded in [sources](SOURCES.md). The 2023 update and
2026 validation guide are separate evidence snapshots; their changes must not
be attributed automatically to the older library sheets.

The supplied 35.2 REGCA1 sheet, section 17.3, specifies **one ICON and fourteen
CONs**, including Accel. The supplied 33.10 inventory uses REGCAU1 in a user-model
wrapper. A raw name alias would lose allocation counts and calling convention.
Source identifiers and the original wrapper must remain inspectable.

## Required native assembly

1. A converter model injects active/reactive current into the actual network.
   Use the native bus voltage magnitude and angle with an explicit plant power
   base; do not attach a synchronous-machine rotor as a proxy.
2. REGC_A owns converter and voltage-filter memories, low-voltage active-current
   management, recovery ramping and high-voltage reactive-current management.
3. REEC_A supplies live current commands using electrical control modes,
   voltage support, current priorities and limits.
4. REPC_A adds plant-level references and monitored-bus/branch measurements.
   Plant control is optional; absent references must initialize from power flow.
5. A connected power-flow point must satisfy both network injection and every
   controller state equation. Serialization/runtime duplication must preserve
   the measurement and command connections.

Existing native REECB/REECC/REPCA/REGCbCS and complete wind-current-source
assemblies are reuse candidates, not evidence of a reviewed DYR mapping.
Each needs an equation/port audit against its intended model and edition.

## Open distinctions

- REGC_A and REGC_B have different network/current-control assumptions.
- REEC_B is a historical model; modern replacement guidance does not establish
  equation-by-equation equality with REEC_A.
- Iqr rate limits, current-sign convention, terminal versus filtered voltage,
  low-voltage recovery and zero-time branches need independent tests.
- Accel is an iteration aid in the source tool. It must not become an invented
  physical time constant.
- Generic-model tests are not vendor-model validation or proof that all inverter
  controls are represented.

## Converter/network distinction found during review

The January 2014 WECC specification Appendix A places high-voltage reactive
current management in the network-iteration flowchart. The compensation is
updated inside the network solve and reset after convergence. The EPRI guide
notes platform differences. Representing Accel as a differential state or blindly
applying a static droop would not reproduce that procedure. A native coupled
algebraic law needs explicit equation evidence and independent voltage-limit tests.

Reactive recovery limits depend on the sign of the initial reactive operating
point: the upper state-rate bound applies for initially positive Q, the lower for
initially negative Q. Network Iq uses the opposite sign from positive injected Q.
The low-voltage active-current multiplier uses live terminal voltage; the LVPL
ceiling uses filtered voltage. A moving ceiling requires memory tracking, not
only an output clip around a winding-up current state. These distinctions remain
open implementation work; no renewable binding is counted as complete here.

Independent source check: PowerWorld's 2020 wind/solar modeling lecture, slides
66–70, explicitly places high-voltage protection in network boundary equations
and distinguishes it from converter lag Tg. The archive also includes Sandia
SAND2013-8876 (October 2013), *Generic Solar Photovoltaic System Dynamic Simulation
Model Specification*, by Ellis, Behnke and Elliott. Its report date is 2013 despite
the later OSTI hosting/publication metadata. These are independent evidence
snapshots; their platform-specific numerical procedures are not native dynamics.
