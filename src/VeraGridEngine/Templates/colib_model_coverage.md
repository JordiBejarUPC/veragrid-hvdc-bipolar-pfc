# Colib model coverage in VeraGrid templates

## Purpose

This is a source-inventory report for offering VeraGrid implementations to the
Collaborative Open-Source Dynamic Simulation Library (Colib), and for choosing
the next models to implement in VeraGrid.

It compares `src/VeraGridEngine/Templates` with the `models/` tree in
[`CRESYM/Colib_Quarto.github.io`](https://github.com/CRESYM/Colib_Quarto.github.io),
at commit [`16d6171`](https://github.com/CRESYM/Colib_Quarto.github.io/tree/16d6171513fd1adf900d51a0ec664888d66b274a).
The source trees were inspected on 2026-11-09.

## Model index

This is the report's decision table. **Exact** is a source-level identifier
match, not a validation claim. **Candidate** needs the comparison stated in
the detailed review below. **Absent** means no dedicated template was found.

| Colib model | Colib repository path | VeraGrid equivalent or candidate | Status |
| --- | --- | --- | --- |
| GENQEC | `models/1-SynchronousMachines/Generator/GENQEC/index.qmd` | `Rms/genqec_phasor_rms_template.py` | Exact identifier |
| GENROU/GENSAL | `models/1-SynchronousMachines/Generator/GENSAL/index.qmd` | `international_standards/synchronous_machines/genrou.py`, `gensal.py` | Exact identifiers |
| GENTPF/GENTPJ | `models/1-SynchronousMachines/Generator/GENTPJ/index.qmd` | No dedicated template | Absent; do not substitute GENROU/GENSAL/GENQEC |
| SM1 | `models/1-SynchronousMachines/Generator/SM1/index.qmd` | `synchronous_machine_simplified.py`, `gencls_rms_template.py` | Not equivalent; new detailed model required |
| AC1C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/AC1C/index.qmd` | `excitation_systems/ac1c.py` | Exact identifier |
| AC6C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/AC6C/index.qmd` | `excitation_systems/ac6c.py` | Exact identifier |
| AC7C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/AC7C/index.qmd` | `excitation_systems/ac7c.py` | Exact identifier |
| AC8C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/AC8C/index.qmd` | `excitation_systems/ac8c.py` | Exact identifier |
| AcRotatingExciter | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/AcRotatingExciter/index.qmd` | `ac9c_rotating_exciter.py` | Partial candidate; interface/saturation mapping required |
| BBSEX1 | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/BBSEX1/index.qmd` | `excitation_systems/bbsex1.py` | Exact identifier |
| DC1C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/DC1C/index.qmd` | `excitation_systems/dc1c.py` | Exact identifier |
| IEEEX2 | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/IEEEX2/index.qmd` | `excitation_systems/ieeex2.py` | Exact identifier |
| IEEX2A | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/IEEX2A/index.qmd` | `excitation_systems/ieex2a.py` | Exact identifier |
| SCRX | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/SCRX/index.qmd` | `excitation_systems/scrx.py` | Exact identifier |
| ST1C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/ST1C/index.qmd` | `excitation_systems/st1c.py` | Exact identifier |
| ST4C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/ST4C/index.qmd` | `excitation_systems/st4c.py` | Exact identifier |
| ST5C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/ST5C/index.qmd` | `excitation_systems/st5c.py` | Exact identifier |
| ST6C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/ST6C/index.qmd` | `excitation_systems/st6c.py` | Exact identifier |
| ST7C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/ST7C/index.qmd` | `excitation_systems/st7c.py` | Exact identifier |
| ST9C | `models/1-SynchronousMachines/ExciterAndVoltageRegulator/ST9C/index.qmd` | `excitation_systems/st9c.py` | Exact identifier |
| GAST | `models/1-SynchronousMachines/Governor/GAST/index.qmd` | `governors/gast.py` | Exact identifier |
| GovCT2/GGOV2 | `models/1-SynchronousMachines/Governor/GovCT2/index.qmd` | `governors/gov_c_t2.py` | Exact identifier |
| GovHydro4 | `models/1-SynchronousMachines/Governor/GovHydro4/index.qmd` | `governors/govhydro4.py` | Exact identifier |
| GovSteamEU | `models/1-SynchronousMachines/Governor/GovSteamEU/index.qmd` | `governors/govsteameu.py` | Exact identifier |
| HYGOV | `models/1-SynchronousMachines/Governor/HYGOV/index.qmd` | `governors/hygov.py` | Exact identifier |
| IEEEG1/GovSteam1 | `models/1-SynchronousMachines/Governor/IEEEG1/index.qmd` | `governors/ieeeg1.py` | Exact identifier |
| IEEEG2/GovSteam2 | `models/1-SynchronousMachines/Governor/IEEEG2/index.qmd` | `governors/ieeeg2.py` | Exact identifier |
| TGOV1 | `models/1-SynchronousMachines/Governor/TGOV1/index.qmd` | `governors/tgov1.py` | Exact identifier |
| TGOV3 | `models/1-SynchronousMachines/Governor/TGOV3/index.qmd` | `governors/tgov3.py` | Exact identifier |
| OEL2C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/OEL2C/index.qmd` | `excitation_limiters/oel2c.py` | Exact identifier |
| OEL3C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/OEL3C/index.qmd` | `excitation_limiters/oel3c.py` | Exact identifier |
| OEL4C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/OEL4C/index.qmd` | `excitation_limiters/oel4c.py` | Exact identifier |
| OEL5C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/OEL5C/index.qmd` | `excitation_limiters/oel5c.py` | Exact identifier |
| SCL1C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/SCL1C/index.qmd` | `excitation_limiters/scl1c.py` | Exact identifier |
| SCL2C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/SCL2C/index.qmd` | `excitation_limiters/scl2c.py` | Exact identifier |
| UEL1 | `models/1-SynchronousMachines/OverUnderExcitationLimiter/UEL1/index.qmd` | `excitation_limiters/uel1.py` | Exact identifier |
| UEL2C | `models/1-SynchronousMachines/OverUnderExcitationLimiter/UEL2C/index.qmd` | `excitation_limiters/uel2c.py` | Exact identifier |
| PSS1A | `models/1-SynchronousMachines/PowerSystemStabilizer/PSS1A/index.qmd` | `power_system_stabilizers/pss1a.py` | Exact identifier |
| PSS2C | `models/1-SynchronousMachines/PowerSystemStabilizer/PSS2C/index.qmd` | `power_system_stabilizers/pss2c.py` | Exact identifier |
| PSS3C | `models/1-SynchronousMachines/PowerSystemStabilizer/PSS3C/index.qmd` | `power_system_stabilizers/pss3c.py` | Exact identifier |
| PSS6C | `models/1-SynchronousMachines/PowerSystemStabilizer/PSS6C/index.qmd` | `power_system_stabilizers/pss6c.py` | Exact identifier |
| Frequency-dependent load | `models/2-Loads/FDLoad/index.qmd` | `Rms/load_frequency_dependent.py` | Exact functional name |
| Exponential load | `models/2-Loads/ExpLoad/index.qmd` | `Rms/load_exponential_template.py` | Exact functional name |
| ZIP load | `models/2-Loads/ZIPLoad/index.qmd` | `Rms/load_zip_template.py` | Exact functional name |
| Single-cage induction motor | `models/2-Loads/Motor/SimpleMotor/index.qmd` | `induction_machines/load_motor.py` | Strong candidate; base/torque mapping required |
| WECC rotor-flux induction motor | `models/2-Loads/Motor/WECC_Motor/index.qmd` | `induction_machines/load_motor.py` | Strong candidate; state/sign validation required |
| Capacitors | `models/3-CompensationAndFACTS/Capacitors/index.qmd` | `Rms/shunt_template.py` | Static-network equivalent; check sign/switching |
| Static Compensator | `models/3-CompensationAndFACTS/StaticCompensator/index.qmd` | `Rms/shunt_template.py` | Equivalent only as static shunt compensation |
| EMT STATCOM (GFL) | `models/3-CompensationAndFACTS/STATCOM/index.qmd` | `Emt/vsc_gfl_emt.py` | Candidate; DC-voltage control and validation required |
| LCC | `models/4-HVDC/LCC/index.qmd` | `Rms/hvdc_rms_template.py` | Candidate; Colib page has no specification to validate |
| L2EP RMS GFL VSC | `models/4-HVDC/VSC/GridFollowingConverter/L2EP-RMS-GFL-VSC/index.qmd` | `Rms/vsc_gfl.py` | Partial; L2EP-specific dynamics/limits missing |
| UPC EMT GFL VSC | `models/4-HVDC/VSC/GridFollowingConverter/UPC-EMT-GFL-VSC/index.qmd` | `Emt/vsc_gfl_emt.py` | Strong candidate; DC boundary and limits differ |
| Full-Phasor GFL VSC | `models/4-HVDC/VSC/GridFollowingConverter/UPC-RMS-GFL-VSC/index.qmd` | `Rms/vsc_gfl.py` | Partial; current/filter equations and controls need comparison |
| UPC RMS GFL Phasor-I0 | `models/4-HVDC/VSC/GridFollowingConverter/UPC-RMS-GFL-VSC/PhasorIo/index.qmd` | `Rms/vsc_gfl.py` | Not established; named variant absent |
| UPC RMS GFL Phasor-I1 | `models/4-HVDC/VSC/GridFollowingConverter/UPC-RMS-GFL-VSC/PhasorI1/index.qmd` | `Rms/vsc_gfl.py` | Not established; named variant absent |
| UPC RMS GFL Phasor-PQ1 | `models/4-HVDC/VSC/GridFollowingConverter/UPC-RMS-GFL-VSC/PhasorPQ1/index.qmd` | `Rms/vsc_gfl.py` | Not established; named variant absent |
| EPRI GFM VSC | `models/4-HVDC/VSC/GridFormingConverter/EPRI-GFM-Converter/index.qmd` | `Rms/vsc_gfm.py` | Partial; EPRI-specific control not matched |
| UPC RMS GFM VSC | `models/4-HVDC/VSC/GridFormingConverter/UPC-RMS-GFM-VSC/index.qmd` | `Rms/vsc_gfm.py` | Partial; UPC-specific control not matched |
| UPC EMT GFM VSC | `models/4-HVDC/VSC/GridFormingConverter/UPC-EMT-GFM-VSC/index.qmd` | `Emt/vsc_gfm_upc_emt.py` | Strong candidate; compose external filter first |
| UPC EMT point-to-point HVDC | `models/4-HVDC/VSC/Point-to-Point-HVDC/UPC-EMT-HVDC/index.qmd` | EMT GFM/GFL plus DC-line components | Absent as a composed link |
| RTE RMS average VSC-HVDC | `models/4-HVDC/VSC/Point-to-Point-HVDC/RTE-RMS-Average-HVDC/index.qmd` | No equivalent | Absent; existing RMS HVDC is LCC, not VSC |
| Photovoltaics | `models/5-RenewablesAndStorage/PV/index.qmd` | `Rms/pvd1_rms_template.py`, `Emt/pv_emt_template.py` | Unassessable; Colib page has no specification |
| Flywheel | `models/5-RenewablesAndStorage/Storage/Flywheel/index.qmd` | No dedicated template | Absent |
| IEC wind turbine type 3 | `models/5-RenewablesAndStorage/Wind/iec_wt_type3/index.qmd` | `wind_gen_type3a_iec.py`, `wind_gen_type3b_iec.py` | Partial components; no composed plant/turbine |
| Bus | `models/6-NetworkComponents/Bus/index.qmd` | `Rms/bus_rms_template.py`, `Emt/bus_emt_template.py` | Functional equivalent; interface mapping required |
| Pi-equivalent line | `models/6-NetworkComponents/Line/piLine/index.qmd` | `Emt/pi_line_emt_template.py` | Equivalent class; RMS interface not established |
| Constant-parameter line | `models/6-NetworkComponents/Line/cpLine/index.qmd` | `Emt/bergeron_line_emt_template.py` | Strong candidate; travelling-wave history present |
| Frequency-dependent line | `models/6-NetworkComponents/Line/FDLine/index.qmd` | `Emt/jmarti_line_emt_template.py` | Partial; rational/modal implementation not proven |
| Cantilever transformer | `models/6-NetworkComponents/Transformers/CantileverTransformer/index.qmd` | `Rms/transformer_rms_template.py` | Strong candidate; test-data adapter required |
| Machine protection | `models/7-Protection/MachineProtection/index.qmd` | `wind_protection_iec.py`, relay templates | Partial infrastructure; no Colib-equivalent model |
| Line protection | `models/7-Protection/LineProtection/index.qmd` | No dedicated template | Absent |
| Transformer protection | `models/7-Protection/TransformerProtection/index.qmd` | No dedicated template | Absent |
| System integrity protection schemes | `models/7-Protection/SystemIntegrityProtectionSchemes/index.qmd` | No dedicated template | Absent |
| SFRM underfrequency load shedding | `models/7-Protection/LoadShedding/UFLS/index.qmd` | `protection_relays/frqtpa.py`, `frqtpat.py` | Absent; relays are not Colib SFRM/UFLS |
| Absolute value | `models/8-Others/BasicControlBlocks/absoluteValue/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Algebraic equation | `models/8-Others/BasicControlBlocks/algebraicEquation/index.qmd` | Generic symbolic blocks | Candidate; semantic audit deferred |
| Deadband | `models/8-Others/BasicControlBlocks/deadband/index.qmd` | `BasicBlockCatalog/Functions/typ_89__deadband_p.py` | Candidate; semantic audit deferred |
| Hysteresis | `models/8-Others/BasicControlBlocks/hysteresis/index.qmd` | Generic/procedural control blocks | Candidate; semantic audit deferred |
| Integrator | `models/8-Others/BasicControlBlocks/integrator/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Integrator with output limits | `models/8-Others/BasicControlBlocks/limitedIntegrator/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Integrator with variable limits | `models/8-Others/BasicControlBlocks/integratorVariableLimits/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Limiter | `models/8-Others/BasicControlBlocks/limiter/index.qmd` | `BasicBlockCatalog/Functions/typ_310__limit.py` | Candidate; semantic audit deferred |
| Limiter with variable bounds | `models/8-Others/BasicControlBlocks/limiterVariableBounds/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| PI controller | `models/8-Others/BasicControlBlocks/proportionalIntegralController/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Limited PI controller | `models/8-Others/BasicControlBlocks/limitedProportionalIntegralController/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Fully limited PI controller | `models/8-Others/BasicControlBlocks/2limitedProportionalIntegralController/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Switch | `models/8-Others/BasicControlBlocks/switch/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Timer | `models/8-Others/BasicControlBlocks/timer/index.qmd` | `BasicBlockCatalog/Functions/typ_531__timer_reset.py` | Candidate; semantic audit deferred |
| One-time-constant transfer function | `models/8-Others/BasicControlBlocks/transferFunction/index.qmd` | `BasicBlockCatalog/Functions/` | Candidate; semantic audit deferred |
| Events | `models/8-Others/Events/index.qmd` | RMS fault and EMT switch/fault templates | Partial infrastructure; no single Colib event contract |

## Reading this report

- **Exact identifier** means a VeraGrid template has the same published model
  identifier. It is suitable to propose to Colib after an equation, interface,
  licence, and validation review.
- **Family counterpart** means the device class exists, but the template is not
  evidence that it implements Colib's specified variant. It must not be
  advertised as that Colib model without a model-by-model comparison.
- **No dedicated counterpart found** means no matching template name was found
  in the Templates tree. It is an implementation candidate, not proof that the
  capability is absent elsewhere in VeraGrid.

This is deliberately a source-presence inventory. It does not claim that a
template is wired into a public API, initializes identically to the Colib
model, or has passed a transient validation case.

## Exact identifier coverage: propose to Colib after review

| Colib family | Colib model identifiers | VeraGrid template location |
| --- | --- | --- |
| Synchronous machines | `GENQEC` | `Rms/genqec_phasor_rms_template.py` |
| Synchronous machines | `GENROU`, `GENSAL` | `Rms/international_standards/synchronous_machines/genrou.py`, `gensal.py` |
| Excitation systems | `AC1C`, `AC6C`, `AC7C`, `AC8C` | `Rms/international_standards/excitation_systems/ac1c.py`, `ac6c.py`, `ac7c.py`, `ac8c.py` |
| Excitation systems | `BBSEX1`, `DC1C`, `IEEEX2`, `IEEX2A`, `SCRX` | `Rms/international_standards/excitation_systems/bbsex1.py`, `dc1c.py`, `ieeex2.py`, `ieex2a.py`, `scrx.py` |
| Excitation systems | `ST1C`, `ST4C`, `ST5C`, `ST6C`, `ST7C`, `ST9C` | `Rms/international_standards/excitation_systems/st1c.py`, `st4c.py`, `st5c.py`, `st6c.py`, `st7c.py`, `st9c.py` |
| Governors | `GAST`, `GovCT2`, `GovHydro4`, `GovSteamEU`, `HYGOV` | `Rms/international_standards/governors/gast.py`, `gov_c_t2.py`, `govhydro4.py`, `govsteameu.py`, `hygov.py` |
| Governors | `IEEEG1`, `IEEEG2`, `TGOV1`, `TGOV3` | `Rms/international_standards/governors/ieeeg1.py`, `ieeeg2.py`, `tgov1.py`, `tgov3.py` |
| Excitation limiters | `OEL2C`, `OEL3C`, `OEL4C`, `OEL5C`, `SCL1C`, `SCL2C`, `UEL1`, `UEL2C` | `Rms/international_standards/excitation_limiters/oel2c.py`, `oel3c.py`, `oel4c.py`, `oel5c.py`, `scl1c.py`, `scl2c.py`, `uel1.py`, `uel2c.py` |
| Power-system stabilizers | `PSS1A`, `PSS2C`, `PSS3C`, `PSS6C` | `Rms/international_standards/power_system_stabilizers/pss1a.py`, `pss2c.py`, `pss3c.py`, `pss6c.py` |
| Loads | Frequency-dependent load, exponential load, ZIP load | `Rms/load_frequency_dependent.py`, `load_exponential_template.py`, `load_zip_template.py` |

There are 42 direct identifier matches in this table when `GENROU` and
`GENSAL` are counted separately. The matching-name set is the best first
contribution batch because it is broad, standards-oriented, and easy for Colib
maintainers to triage.

## Family counterparts: compare before reporting coverage

| Colib model or family | VeraGrid evidence | What remains to check |
| --- | --- | --- |
| `GENTPF/GENTPJ` | Generic RMS generator templates and `genqec_*` templates | Saturation law, state set, and parameter semantics; do not call this `GENTPJ` yet. |
| `SM1` | `synchronous_machine_simplified.py`, `gencls_rms_template.py` | The Colib SM1 equations and initialization. |
| `AcRotatingExciter` | `pid_rotating_exciter.py`, `ac9c_rotating_exciter.py` | Colib submodel interface and limiter behaviour. |
| Simple motor and WECC rotor-flux motor | `load_motor_template.py`, `induction_machines/load_motor.py`, `Emt/induction_motor_emt_template.py` | Cage/flux state equations and the WECC parameter interface. |
| Capacitors | `Rms/shunt_template.py` | Whether the Colib capacitor switching and operating assumptions match. |
| Grid-following VSC models (L2EP, UPC EMT, UPC RMS I0/I1/PQ1) | `Rms/vsc_gfl.py`, `vsc_gfl_dclinked.py`, `Emt/vsc_gfl_emt.py`, `Emt/vsc_emt_upc.py` | Controller architecture, phasor interface, current-limit priority, and DC-link treatment. |
| Grid-forming VSC models (EPRI, UPC EMT, UPC RMS) | `Rms/vsc_gfm.py`, `Emt/vsc_gfm_emt.py`, `Emt/vsc_gfm_upc_emt.py` | Droop/virtual-machine equations, limiters, and the published UPC/EPRI variant. |
| Point-to-point VSC-HVDC (UPC EMT, RTE RMS average) | `Rms/hvdc_rms_template.py`, `Rms/hvdc_vsc_gfl_rms_template.py`, `Emt/dc_line_emt_template.py` | End-to-end topology, converter controls, and the stated averaging assumptions. |
| Photovoltaics | `Rms/pvd1_rms_template.py`, `Emt/pv_emt_template.py` | Whether the Colib PV model means the same plant-level model. |
| IEC wind turbine type 3 | `wind_generation/wind_gen_type3a_iec.py`, `wind_gen_type3b_iec.py` | Colib's DFIG composition and controller variants. |
| Buses and lines (pi, constant-parameter, frequency-dependent) | RMS bus/line templates; `Emt/pi_line_emt_template.py`, `bergeron_line_emt_template.py`, `jmarti_line_emt_template.py` | The exact line formulation; Bergeron/JMarti is not automatically Colib's frequency-dependent line. |
| Cantilever transformer | `Rms/transformer_rms_template.py`, `Emt/transformer_emt_template.py` | The cantilever-equivalent formulation. |
| Basic control blocks | `BasicBlockCatalog/Functions/` plus RMS control templates | One-to-one block semantics, limits, reset behaviour, and initialization. |
| Events | RMS fault and EMT switch/fault templates | Colib event interface and supported event set. |

### Deep review of the family counterparts

The following review reads the Colib equations/assumptions and the cited
VeraGrid templates. It replaces the previous filename-only inference for these
models. **Status** is intentionally about behavioural compatibility, not
whether the two names resemble each other.

| Colib scope | Status | Evidence from the two sources | Consequence |
| --- | --- | --- | --- |
| `GENTPF/GENTPJ` | **Not equivalent** | Colib exposes d/q/zero-sequence and damper flux linkages, subtransient saturation reactances, and a saturation factor. VeraGrid has `GENROU`/`GENSAL` and `GENQEC`, but no `GENTPJ` template or GENTPJ parameter contract. | Implement/derive a dedicated GENTPJ template; do not submit `GENROU`, `GENSAL`, or `GENQEC` as GENTPJ. |
| `SM1` | **Not equivalent** | Colib SM1 is a physical ABC-winding model with field and three damper windings, winding resistances, and an inductance matrix. VeraGrid's `synchronous_machine_simplified.py` has only rotor-angle and speed states; `gencls_rms_template.py` is a two-state classical model. | A new detailed machine is required if Colib SM1 coverage is wanted. |
| `AcRotatingExciter` | **Partial, close structural candidate** | Colib uses `Efe`, `Ir` and returns `Efd`, `Vfe`, with `Ae`, `Be`, `Kc`, `Kd`, `Ke`, `Te`, `Vemin`, `Vfemax`. VeraGrid's AC9C rotating-exciter block has the same loading/demagnetizing/field-resistance/time-constant roles and a rectifier function, but uses AC9C parameterisation (`E1`, `SE1`, `E2`, `SE2`) and has a different host interface. | Write an adapter only after proving saturation-law and limiter equivalence; the PID rotating-exciter is not a candidate. |
| Colib single-cage induction motor | **Partial, strong candidate** | The Colib model is a single-cage machine with stator/rotor/magnetising parameters, a speed state, and torque-speed exponent. VeraGrid's `load_motor.py` implements one- or two-cage induction equations and can reduce to one cage; it also has a mechanical speed and voltage-triggered breaker. Its public contract is CGMES/per-unit rather than Colib's SI parameter list. | Map bases and compare the torque equation and initialization before reporting it. This is not a new solver model. |
| Colib WECC rotor-flux motor | **Partial, strong candidate** | Colib documents the fifth-order rotor-flux form (`E'_d`, `E'_q`, `E''_d`, `E''_q`, speed). VeraGrid's shared motor source explicitly implements four cage-flux states plus rotor speed and exposes `Ls`, `Lp`, `Lpp`, `Tp0`, `Tpp0`, and `H` through its LoadMotor adaptation. | Validate state/sign conventions against Colib; likely an adapter/test task, not a fresh implementation. |
| Capacitors | **Equivalent at the static-network level** | Colib's capacitor page contains no distinct dynamic equation. VeraGrid's `shunt_template.py` represents a shunt network injection. | Report only as a static shunt/capacitor implementation after checking the susceptance sign and switching convention. |
| Static Compensator | **Equivalent at the documented abstraction level** | Colib's model computes compensation through variable reactance/injected reactive power, and names Dynawo `ShuntB` as an implementation. VeraGrid's shunt template provides the corresponding static shunt element. | Contribute as static shunt compensation, with an explicit note that it is not a controlled SVC/STATCOM. |
| L2EP RMS GFL VSC | **Partial** | Colib requires a constant DC voltage, differential transformer-current equations, PLL blocking/restart hysteresis, P/Q-or-voltage loops, and prescribed reactive-current priority. VeraGrid's `vsc_gfl.py` has PLL, PI current/power/voltage controls and R/L variables, but the inspected template does not establish those L2EP-specific current dynamics, PLL hysteresis, or recovery law. | Do an equation-level gap implementation; do not report it as L2EP. |
| UPC EMT GFL VSC | **Partial, strong candidate** | Both describe balanced two-level grid-following EMT control with Clarke/Park transforms, PLL, R-L AC connection, outer P/Q control and inner current control. VeraGrid's `vsc_gfl_emt.py` contains those elements and an explicit DC-link state, whereas Colib assumes an ideal DC source. | Align the DC boundary and compare current-limit/anti-windup equations before claiming UPC compatibility. |
| UPC RMS GFL I0/I1/PQ1 variants | **Not established** | VeraGrid exposes generic GFL controls but no templates or configuration names for the three Colib phasor variants. The distinction is part of the Colib control/interface definition, not merely a P/Q setting. | Add named variants or a documented mapping after reading each variant's equations. |
| EPRI/UPC RMS GFM VSC | **Partial** | VeraGrid's `vsc_gfm.py` has P-f/Q-V droop, LCL-filter parameters, current limiting and anti-windup. Colib EPRI and UPC RMS pages define named control variants whose detailed limits and reference interfaces have not been matched. | Use the generic GFM only as a starting point; compare each named variant separately. |
| UPC EMT GFM VSC | **Partial, strong candidate** | VeraGrid has `vsc_gfm_upc_emt.py`, but its own docstring says it leaves filter equations to connected EMT lines. Colib treats the converter/filter package as the specified model. | Compose and test the required external filter before reporting this as a UPC EMT implementation. |
| UPC EMT point-to-point HVDC | **Not equivalent as a composed link** | Colib requires two VSC stations, a resistive bipolar DC cable, two DC capacitors, and coordinated GFM/GFL control. VeraGrid has individual EMT GFM/GFL and DC-line templates, but no inspected point-to-point composition with that contract. | Build an explicit composite test/template; individual pieces are not a Colib HVDC implementation. |
| RTE RMS average VSC-HVDC | **Not equivalent** | Colib uses two controlled VSC current injectors, DC voltage/P control, U/Q control, PQ/UQ limits, fault reactive current and blocking. VeraGrid `hvdc_rms_template.py` uses firing/extinction angles (`alpha`, `gamma`) and converter taps, i.e. an LCC-style formulation. | Treat this as missing VSC-HVDC functionality; do not map the existing RMS HVDC template to RTE. |
| Photovoltaics | **Unassessable from Colib source** | The Colib PV page contains only title metadata, without equations, interface, or implementation reference. VeraGrid has several PVD1/PV EMT templates. | Do not claim a Colib PV match until Colib publishes a specification. |
| IEC wind turbine type 3 | **Partial components only** | Colib defines a full DFIG turbine and plant: turbine mechanics, P/Q controls, fault ride-through, protection, plant controls, delays, and initialization. VeraGrid has `wind_gen_type3a_iec.py`/`type3b` plus separate IEC control blocks, but no inspected composed turbine/plant template. | Build and validate the composition before reporting a Type-3 model. |
| Pi-equivalent line | **Equivalent class; parameter mapping required** | Colib's pi page is a phasor R/L/G/C line. VeraGrid's `pi_line_emt_template.py` implements explicit series-current and half-shunt dynamic equations. | A phasor/RMS pi implementation must be checked separately; the EMT template covers the physical class but not automatically the Colib RMS interface. |
| Constant-parameter travelling-wave line | **Strong candidate** | Colib's constant-parameter line has travel time, characteristic impedance, and terminal history terms. VeraGrid's Bergeron template has delayed history parameters and a runtime history buffer. | Compare modal/phase assumptions and initialization; this is the best non-identifier network-model candidate. |
| Frequency-dependent line | **Partial / incomplete evidence** | Colib requires frequency-dependent characteristic impedance and propagation approximation. VeraGrid's JMarti template currently declares history-current parameters, while the richer Bergeron runtime exposes a frequency-dependent terminal-admittance calculation but is not evidence of Colib's rational approximation. | Do not report frequency-dependent-line coverage until the rational/modal implementation is demonstrated and tested. |
| Cantilever transformer | **Partial, strong candidate** | Colib parameterizes a fixed-ratio equivalent from open-/short-circuit tests, leakage impedance, and magnetising branch. VeraGrid's RMS transformer has series and magnetising conductance/susceptance plus ratio/phase taps. | Add a parameter adapter from test data to `R`, `X`, `G`, `B`, and validate no-load/short-circuit cases. |
| Basic control blocks | **Unassessed as one-to-one models** | VeraGrid has a large generated `BasicBlockCatalog` and generic control realizations, but a filename inventory cannot prove the Colib reset, saturation, initial-condition, and discrete-event semantics. | Audit each Colib block only when it is needed by a proposed model; do not claim catalog-wide coverage. |
| Events | **Partial infrastructure only** | VeraGrid has fault/switch templates; the Colib entry is a category page rather than an individual event contract. | There is no specific Colib model to claim or implement yet. |

## No dedicated counterpart found: implementation candidates

The following Colib entries had no direct, dedicated template identifier in
`src/VeraGridEngine/Templates` during this scan:

| Priority | Colib model | Rationale |
| --- | --- | --- |
| High | EMT STATCOM (grid-following) | No dedicated STATCOM template was found. The generic EMT GFL VSC is a strong starting point but needs the STATCOM DC-voltage control and validation. |
| Medium | Underfrequency load shedding scheme based on system-frequency response | Existing frequency relay templates (`frqtpa.py`, `frqtpat.py`) are not evidence of the Colib system-frequency-response scheme. |
| Medium | Flywheel model | No flywheel/storage-specific template was found. |
| Medium | Line, machine, transformer, and system-integrity protection models | No dedicated template matched these Colib protection pages. |
| Medium | `GENTPF/GENTPJ` and `SM1` | Related synchronous-machine templates exist, but the named Colib variants are not yet established. |
| Low | Cantilever transformer | A generic transformer exists; add only after the Colib formulation shows useful differentiation. |

## Recommended contribution sequence

1. Start with one small, reviewable exact-match batch: excitation limiters
   (`OEL*`, `SCL*`, `UEL*`). Their identifiers and source files align directly.
2. Follow with governors, PSSs, and excitation systems, preserving the exact
   Colib identifier in the proposed implementation metadata.
3. For each direct match, compare equations, parameter names/units, limiting,
   initialization, licence compatibility, and one Colib-relevant test case
   before telling Colib it is implemented.
4. Implement the high-priority missing candidates only after their Colib pages
   have been converted into a VeraGrid-specific technical specification and
   regression test.

## Scope and reproducibility

- VeraGrid scan root: `src/VeraGridEngine/Templates`.
- Colib scan root: `models/` at commit `16d6171513fd1adf900d51a0ec664888d66b274a`.
- The scan includes RMS, EMT, international-standard, and basic-block template
  directories. It excludes non-template code, tests, and generated artifacts.
- No model code was changed and no model was executed for this report.
