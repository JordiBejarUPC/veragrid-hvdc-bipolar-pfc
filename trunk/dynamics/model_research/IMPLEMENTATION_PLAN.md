# PSS/E dynamic-model implementation plan

## Starting point

The live coverage check currently reports **193/445 reviewed source
bindings**, **one documented PSS1A-to-IEEEST parameter projection**, **251
pending identifiers** and **182 native catalogue entries**. PSS/E has no direct
PSS1A DYR record; the supplied model sheet documents the IEEEST mapping, which
is tracked separately from a parsed source binding.
This includes TGOV2's native template and generator-bound 33.10/35.2 import;
its fast-valving schedule has an explicit native representability restriction.
ST6B now has a four-state native realization and direct 33.10/35.2 bindings;
its import assumes terminal-voltage excitation supply and rejects external OEL
composition. The source's separate HV/LV gates are not yet represented, so its
OEL/UEL imports are rejected pending those paths; profiles 34/36 remain
unreviewed.
The 35.2 AC6A and ESAC6A direct records are connected to field-dynamic
machines, with distinct limiter realizations. OEL2C is connected through the
AC6A/ESAC6A supplementary-voltage path with its source selectors translated;
its `IFDRATED`/`KSCALE` relationship, timer initialization and 33/34 layouts
remain unverified.
ST9C now has a restricted 35.2 binding with live machine phasors and operating-
point initialization; separate OEL/UEL records remain gated because the native
template does not represent their takeover paths. Profiles 33/34/36 remain
unreviewed.
AC11C now has a nine-state template and restricted 35.2 binding with its two
potential-source bridges, selector paths, boost release and machine operating-
point initialization. Profiles 33/34/36 remain gated without matching source
layouts.
OSTB2T and OSTB5T now use a shared four-state native kernel with timed S1
switching and connected 33.10/35.2 GENROU imports. OSTB5T's T1, T2, T3/T4 and
T4 fields are converted to the kernel's numerator/denominator times; its
quadratic state labels describe the combined two-section path in its diagram.
Profiles 34/36 remain gated for both.
BEPSST now has a native six-state PSS path and restricted 33.10/35.2 import for
selectors 1/3/5 with ITS=0. The transient excitation boost branch remains
unrepresented and rejects nonzero ITS; profiles 34/36 remain gated.
PSS7C now has a native 19-state realization and a restricted PSS/E 35.2
binding for selectors 1/3/5. Frequency, accelerating-power, voltage-derivative
and compensated-frequency selector 7 remain gated; profiles 33/34/36 remain
unreviewed.
PSS/E 35.2 CIM5/CIM6/CIMW layouts now classify as load-target DYR records for
all five scope suffixes. A PSS/E-specific native builder implements the Type A
and Type B saturated two-cage equations, model-specific torque laws, motor to
system base power conversion, and undervoltage timer/breaker delay; CIM5/6 are
registered in the RMS catalog and CIMW's catalog entry now uses the same
source-specific kernel. The upstream OpenIPSL PSS/E equations and license are
archived in `sources/openipsl_psse_cim/`. Release 35.2 DYR records now expand
all five documented scopes and explicit/wildcard load IDs, solve and seed each
matched load's operating point and Mvar correction, and attach templates only
after all targets pass validation. Integration tests cover all 15
model/scope-name combinations, wildcard expansion, overlap rejection and
generator isolation. Release 33/34/36 layouts and reserved relay action
equivalence remain gated; see `CIM_LOAD_MOTORS.md`.
AC9C now has a restricted 35.2 binding for both power stages, selector
positions 1/2, and both SW1 sources. Chopper initialization selects and seeds
its consistent threshold branch; selector position 3, separate external OEL/UEL
records and profiles 33/34/36 remain gated.
AC3C now has a native catalogue template following the plotted PID/lead-lag,
field-feedback and limiter-gate paths. Its DYR binding remains pending because
the 35.2 table has 28 constants while the example record has 22 and the state
table does not account for the plotted PID memories.
CCOMP4U1 now has its exact 33.10 wrapper contract and a restricted binding to
the connected four-machine CCOMP4A realization; 34–36 remain unreviewed.
ST10C now has a native terminal-fed AVR/rectifier realization and a restricted
35.2 binding for the all-summation selector combination. PSS/E's six limiter
lead-lag constants, PSS-only limits, alternate PSS path, limiter takeover
gates and independent supply are not yet implemented; other selector settings
and profiles 33/34/36 remain gated. See `ST10C.md`.
`MODEL_COVERAGE.csv` is generated from the binding and schema code; a native
catalogue entry or a parsed DYR record does not count as a working import.
Several reviewed bindings still have documented operating restrictions.
The ordinary PSS/E 35.2 CMLD records use exact `USRLOD` calling/allocation
contracts and a restricted static-only load binding. ACMT's `USRLOD` contracts
are parsed, and its ACMT run/stall algebraic power kernel is implemented, but
its stateful host and source binding remain pending. The CMLD binding requires
zero motor/electronic fractions, zero feeder/transformer and frequency terms,
disabled LTC, unity fixed taps, and source PFS matching the RAW load. Full
composite assembly and all other source configurations remain pending; see
`CMLD_COMPOSITE_LOAD.md`.

The supplied 33.10 `DOCS 33/MODELS.pdf` and 35.2
`DOCS 35/ModelLibrary.pdf` define release-specific DYR layouts. In particular,
35.2 uses direct REGCA1 (1 ICON, 14 CON), REECA1 (6 ICON, 45 CON) and
REPCA1 (7 ICON, 27 CON) records. The corresponding 33.10 REGCAU1, REECAU1
and REPCAU1 records are `USRMDL` wrappers with allocation contracts
`101,1,1,14,3,4`, `102,0,6,45,6,9` and `107,0,7,27,7,9` respectively.
These are separate source contracts, even where a physical kernel can be shared.
The Type 3 wind mechanical chain binds 35.2 WTDTA1, WTARA1, WTTQA1 and WTPTA1
records and their 33.10 WTDTAU1, WTARAU1, WTTQAU1 and WTPTAU1 wrappers into the
existing REGCA1/REECA1 assembly. REPCTA1/REPCTAU1 local plant Pref routes through
the required WTTQA1 Type 3 torque path. Profile 36 and unsupported plant
selectors remain gated.

## Execution order

| Step | Deliverable | Completion evidence |
| --- | --- | --- |
| 1. Finish the handoff checkpoint (done) | Resolve AC6C and AC6C2 from their actual diagrams and release sheets. The generated AC6C graph was replaced; AC6C2 shares the reviewed physical kernel with its own limit selector. | Source-field table, equation/port review, focused native disturbance and initialization tests, and an explicit per-release decision in `TWO_STAGE_BRUSHLESS_EXCITATION.md`. |
| 2. Build the renewable network host (done with restrictions) | Connect a current-injecting generator RMS template to the AC network, with live polar terminal voltage, power-flow P/Q initialization, explicit machine/system MVA bases and positive injection signs. | Connected polar assembly and persistence checks pass. The phasor current-source base mapping remains unresolved; see `RENEWABLES.md`. |
| 3. Implement REGCA1 (native kernel done; source binding restricted) | Add converter lag, filtered-voltage LVPL, live-voltage active-current multiplier, moving current ceiling and reactive-current recovery. Keep Accel as source iteration metadata. | Focused equation, initialization, voltage response and limiter checks pass. DYR activation requires KHV=0 because nonzero KHV belongs to the source network-iteration procedure. |
| 4. Implement REECA1/REPCA1 (local modes connected; remote modes pending) | Feed REGCA1 from REECA1 current limits, voltage support, direct-power and constant-Q controls. Add local REPCA1 plant P/Q control. | Restricted connected assemblies pass; remote bus/branch measurements, other REECA selector combinations and REPCA frequency response remain rejected. See `RENEWABLES.md`. |
| 5. Enable reviewed DYR import (33.10 and 35.2 restricted subset) | Map the 35.2 direct records and exact 33.10 `USRMDL` headers/payloads. Attach by RAW bus/unit identity and reject duplicate, incomplete, unsupported or conflicting neighboring models. Do not infer 34/36 support. | Direct and wrapper import tests cover REGCA1+REECA1; direct tests cover optional local REPCA1. Coverage is marked reviewed with restrictions; unsupported modes stay unresolved. |
| 6. Continue by impact and evidence | After the converter chain, take remaining governor/stabilizer/exciter restrictions and compensators such as COMPCC, then REECC/DERA, load/motor and protection families in `PRIORITIES.md`. Prefer a documented, usable chain over many disconnected catalogue entries. | Each family has reviewed source layout, physical equations, connected native behavior and focused regression evidence before its binding is marked reviewed. |

## Files each model batch must reach

- Physical equations and ports: `src/VeraGridEngine/Templates/Rms/international_standards/`, with catalogue export and editor metadata when a new entry is added. Keep source-vendor details in IO/research notes, not native model docstrings.
- DYR release contracts: `src/VeraGridEngine/IO/raw/versioned/` and `src/VeraGridEngine/IO/raw/dyr_to_veragrid.py`. Keep unsupported records inspectable and their failure on `PsseCircuit.conversion_report`; do not add source attributes to native devices.
- Verification: focused `src/tests/RMS/`, `src/tests/FileFormats/PSSe/` and catalogue/persistence checks. Run the broader RMS/PSSe regression once a coherent batch changes shared assembly or network behavior.
- Evidence: update the relevant research note, `PROGRESS.md`, `PSSE_FILE_FORMATS.md` and generated `MODEL_COVERAGE.csv`. Run `update_coverage.py --check` after regeneration. Record exact source release and unresolved restrictions.

## Decision rule

Promote an identifier from pending only when its source fields, physical kernel,
signals, host, initialization and connected conversion are reviewed and tested.
If a manual is ambiguous, record the ambiguity and work on the next supported
model; do not alias another model or count a disconnected block as coverage.
No source-simulator trajectory equivalence is claimed without an actual
comparison. The 445-name inventory is a tracking target, not a promise that all
names have enough published information for faithful native implementation.
