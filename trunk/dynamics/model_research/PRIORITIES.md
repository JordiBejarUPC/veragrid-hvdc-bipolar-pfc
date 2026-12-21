# Implementation priorities

This is an engineering priority ranking, not a claim about model frequencies in
customer cases: no representative case corpus has been supplied. Importance
means relevance to present-day grid studies and how many other models a working
implementation enables. Completing an obscure one-block controller is not a
substitute for making the common renewable or governor chains work.

| Priority | Models | Why | Implementation work |
| --- | --- | --- | --- |
| 1 | REGCA1 / older REGCAU1, REECA1 / REECAU1, REPCA1 / REPCAU1 | A complete converter/electrical/plant control chain enables generic wind and PV dynamic studies. | Converter network host, live voltage/frequency/current measurements, current priority, low-voltage recovery, plant references, initialization and explicit release headers. |
| 2 | IEEEG1, GGOV1, LCFB1 | Thermal frequency response needs valve limits, turbine response and the effects of load control; a TGOV1 substitution discards them. | Inspect existing native templates; implement missing dynamics, source headers, turbine rating and control interconnections. Cross-compound targets need explicit references. |
| 3 | PSS2A, PSS2B, then PSS2C | Dual-input stabilizers matter to oscillatory damping and already have reviewed measurement infrastructure to reuse. | Parameterized ramp-tracking order, both measurement paths, bypasses, input/output limits, signal bases and connected initialization. |
| 4 | ESST1A, ESST4B, ESAC8B / AC8B | Static and digital excitation controllers broaden common synchronous generation coverage. | Distinct gate locations, PI/PID realizations, supply scaling and field/current limits. |
| 5 | REECC1 / REECCU1, DERA1, REGCBU1 | Storage, aggregated DER and weaker-grid converter behavior. | SOC/energy states, bidirectional limits, voltage/frequency protection and different converter interfaces; do not alias these to REGCA1. |
| 6 | CIM5/CIM6/CIMW, CMPLDW variants and protection | Load recovery, induction motors and protection materially affect voltage stability. | CIM5/CIM6/CIMW now have restricted 35.2 equations, initialization and all five load scopes. Continue with CMPLDW variants, relay action semantics and release-specific evidence. |

Implementation starts with PSS2A/PSS2B while specifying the larger renewable
assembly. They reuse existing symbolic stages and selected-measurement wiring;
renewables require a network-facing converter instead of a synchronous-machine
substitution. This order makes useful progress without counting a disconnected
renewable control block as a working plant.

## Evidence

- The [EPRI renewable guide](sources/epri_2015_generic_renewable_model_user_guide.pdf)
  organizes generation, electrical control and plant control as a coordinated
  chain. The [WECC summary](sources/wecc_2021_generic_res_summary.pdf) distinguishes
  later families and retired alternatives. Historical REECB records still need
  faithful import, rather than silent conversion to another model.
- The [NERC governor guide](sources/nerc_2019_turbine_governor_application_guide.pdf)
  discusses operating limits, load control and power-base mistakes. The
  [IEEE report](sources/ieee_2013_turbine_governor_report.pdf) is the equation-level
  reference when available; a failed retrieval remains listed in SOURCES.md.
- The [WECC stabilizer tuning guide](sources/wecc_pss_tuning_guidelines.pdf)
  motivates dual-input damping controls. Supplied 33.10/35.2 sheets establish
  the exact PSS2A/PSS2B ICON/CON order and bypass conventions.

## Current completion within these priorities

PSS2A/PSS2B and single-shaft IEEEG1/IEEEG1D are reviewed. LCFB1 is connected to
its reviewed IEEEG1 host. GGOV1/direct-35 GGOV1D now have tracked native kernels
and bindings with explicit acceleration/delay/gain restrictions; see GGOV1.md.
The restricted local REGCA1/REECA1 current-source chain and optional REPCA1
paths are implemented for the reviewed 33.10/35.2 records. Remote measurements,
unsupported selectors and REGCA1 nonzero-KHV behavior remain gated; continue
with the next high-impact governor/stabilizer/exciter restrictions and the
storage/DER/load families below.

The reviewed deadband-governor family is complete within its recorded restrictions.
Exciter additions now include PID rotating excitation, all three compound-source
couplings, explicit static-feedback routing and release-specific bounded PI
excitation; see [EXCITERS.md](EXCITERS.md). The downloaded
[NEPLAN exciter guide](sources/neplan_2015_exciter_block_diagrams.pdf) adds 186
pages of independent diagrams for the remaining excitation families.

ESST1A is implemented within the restrictions recorded in EXCITERS.md, as are
DC1C/DC2C, AC4C and DC3A. ESST1A's extreme crossed-capability source convention
still needs resolution before declaring fault-response equivalence. Next
excitation research targets newer brushless families; DC4B bounded PID output,
terminal-fed amplification and distinct limiter selections are now implemented. Native
catalogue presence alone never activates a source binding.


Reviewed excitation now also includes AC1C/AC2C/AC5C, ST1C and ST7B/ST7C.
AC3C's 28-versus-22-CON record conflict and AC6A/ESAC6A's differing non-windup
rules are recorded in EXCITERS.md/PROGRESS.md. IVOGO/IVOST now have reviewed rational-stage bindings within their documented
source-degeneration restrictions. WESGOV/WESGOVD now have sampled PI, separate
speed/power holds and ALIM behavior with connected 33.10/35.2 source bindings;
PSS/E 34/36 layouts remain unreviewed.
