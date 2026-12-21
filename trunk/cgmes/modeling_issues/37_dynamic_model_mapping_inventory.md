# CGMES Dynamics to VeraGrid RMS template mapping inventory

## Scope and interpretation

This is a first-pass inventory for the synchronous machine, excitation, turbine-governor, and stabilizer chain. A shared model name or family is only a candidate mapping: an import mapping is valid only when the equations, input/output conventions, parameter bases, limits, and initialization are compatible. CGMES represents a connected set of function blocks; VeraGrid templates can represent individual blocks or combined blocks.

CGMES 2.4.15 and 3.0 Dynamics use the established IEC 61970-302:2018 family. IEC 61970-302:2024 adds substantially more classes and is not yet included in the CGMES 2.4/3.0 specifications, per ENTSO-E. The table below describes the CGMES Dynamics vocabulary and does not claim 2024-only profile support.

## Candidate mappings

| CGMES class or model | VeraGrid template candidate | Status | Reason / remaining checks |
|---|---|---|---|
| `SynchronousMachineTimeConstantReactance` | `GENROU`, `GENSAL`, `GENROE`, `GENTRA`, `GENSAE` | Family match; no exact mapping selected | CGMES machine family supplies reactances/time constants and model-kind selectors. VeraGrid templates implement particular rotor/axis orders. Select from model kind and verify parameter set, saturation convention, base, and initialization. |
| `SynchronousMachineEquivalentCircuit` | `GENROU`, `GENSAL`, `GENROE`, `GENTRA`, `GENSAE` | Family match; no exact mapping selected | Equivalent-circuit formulation alone does not identify a specific VeraGrid order. Need rotor type and model-kind interpretation. |
| `SynchronousMachineSimplified` | `GENCLS` | Not a direct mapping | CGMES explicitly models constant internal voltage behind `Rs + jXp`, with no `Efd` input and no `Ifd` output; it states associated excitation is ignored. VeraGrid `GENCLS` is a classical rotor machine with a dynamic swing equation. Despite the shared simplicity, the electrical model interface differs. A dedicated constant-voltage model or explicit equivalence proof is needed. |
| `SynchronousMachineUserDefined` | Native/custom symbolic model | No generic mapping | CGMES conveys user-defined model parameters, not executable equations. |
| `ExcSEXS` | `SEXS` | Family match; not field-for-field | CGMES exposes `efdmax`, `efdmin`, `emax`, `emin`, `k`, `kc`, `tatb`, `tb`, `tc`, `te`. VeraGrid `SEXS` exposes `EMax`, `EMin`, `K`, `Ta`, `Tb`, `Te`, and initializes `Efd0Pu`; it does not expose the two separate `efd*` output limits or the CGMES `kc`/`tc` PI terms. CGMES `tatb` is a ratio, while VeraGrid has separate `Ta` and `Tb`. The implementation therefore needs either an exact reduced-form condition or a richer template before mapping. |
| `ExcST1A` | `ST1A` | Strong family candidate, not verified | Names align, but CGMES profile-specific extensions and VeraGrid port/limiter semantics need an equation-level comparison. |
| `ExcAC1A` | `AC1A` | Strong candidate, not verified | Name/family align; check rectifier loading, saturation, feedback, and limits. |
| Other `Exc*` classes | `international_standards/excitation_systems/*` | Candidate by model-specific comparison | Do not infer equivalence from IEEE prefix alone; class variants differ in feedback and limiter behavior. |
| `GovSteam1` | `GovSteam1` | Strong structural candidate; not field-for-field | CGMES exposes `mwbase`, `k`, `t1..t7`, `uo`, `uc`, `pmax`, `pmin`, `k1..k8`. VeraGrid's template surface contains several implementation-specific table/backlash values and does not show a simple one-to-one parameter API. CGMES can describe four boiler passes; check whether VeraGrid's unused stages can be bypassed exactly. Reconcile `mwbase` before using per-unit values. |
| `GovSteamIEEE1` | `GovSteam1` | Candidate; likely not a direct mapping | CGMES attributes overlap the staged steam governor, but its complete stages and load-controller association must be checked against VeraGrid `GovSteam1`, whose exposed structure includes additional implementation-specific inputs. |
| `GovHydro4` | `GovHydro4` | Structural candidate; significant contract check required | CGMES fields include `mwbase`, `tg`, `tp`, `uo`, `uc`, `gmax`, `gmin`, `rperm`, `rtemp`, `tr`, `tw`, `at`, `dturb`, `hdam`, `qnl`, `db1`, `eps`, `db2`. VeraGrid's template appears hydro-family specific, but a field/equation comparison is needed before claiming all CGMES inputs are represented. |
| `GovGAST*` | `GAST*` | Family candidates only | Compare each gas model independently; shared family does not ensure equivalent stages or parameter set. |
| Other `GovHydro*` / `GovSteam*` | `HYDRO*` / `IEEEG*` / `TGOV*` / available governor templates | Candidate by model-specific comparison | Keep unsupported variants as imported data until exact compatible implementation is identified. |
| `PssIEEE2B` | `PSS2B` | Equation-backed; host signal selection remains unmapped | Both models expose two independently clipped signal paths, two washouts and a transducer per path, ramp tracking of order `(1+s*T8)/(1+s*T9)^M` repeated `N` times, the KS1/KS2/KS3 gain placement, three phase compensators, and output clipping. CGMES parameters choose exact zero-time bypass topology. `inputSignal1Type` and `inputSignal2Type` still need binding to VeraGrid host signals; the imported template currently exposes two open selected-signal ports. |
| `Pss2B` | `PSS2B` | Candidate, variant check needed | CGMES class is described as modified IEEE PSS2B; compare its exact parameters with `PssIEEE2B` and VeraGrid implementation. |
| `PssIEEE1A` | CGMES catalog PSS1A realization | Equation-backed; host signal selection remains unmapped | Implements the T6 transducer, T5 washout, second-order torsional filter `1/(1+A1*s+A2*s^2)`, KS gain, two lead-lag stages, and VST clipping. Zero-time transducer/phase stages and zero washout are structural bypasses. `inputSignalType` still needs binding to a VeraGrid host signal. |
| Other `Pss*` classes | `power_system_stabilizers/*` | Candidate by model-specific comparison | Do not map by number alone; available input choices and compensation stages differ. |

## Important integration constraints

1. **Preserve block links.** Machine, exciter, governor, PSS, limiters, and controllers are separate CGMES objects with associations. Convert after all references are resolved.
2. **Do not merge everything into a fixed combined model.** Keep each supported function block's identity and make composition explicit. This permits partial chains and future coverage.
3. **Make bases explicit.** CGMES governor models commonly carry `mwbase`; machine and VeraGrid templates may use machine/system bases. A numerical copy of pu values is unsafe until those bases are reconciled.
4. **Preserve unsupported models.** Unknown/user-defined blocks and unmatched parameters must remain available in the imported CGMES circuit and be reported as unmapped.
5. **Initialization is part of equivalence.** A model that has matching equations but lacks required steady-state initialization is not a faithful import.

## Recommended first implementation slice

The name-level audit does not yet prove any full chain can be translated losslessly. Implement import and reference resolution for the machine/exciter/governor/PSS objects without translating them yet. Next compare the full parameter contracts and equations for `SynchronousMachineSimplified`/`GENCLS`, `ExcSEXS`/`SEXS`, and a selected governor model; only then select a first complete chain. `PssIEEE2B` is a good parallel candidate because both sides expose two input paths, but still needs a field/equation/initialization comparison.

## Sources inspected

- ENTSO-E CGMES Dynamics vocabulary: https://modellen.netbeheernederland.nl/cgmes/Dynamics/
- IEC 61970-302:2024 scope and its clarification that the 2024 update is not yet included in CGMES 2.4/3.0: https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/
- CGMES model attribute pages: `GovSteamIEEE1`, `GovHydro4`, and `PssIEEE2B` in the vocabulary above.
- VeraGrid templates under `VeraGridEngine/Templates/Rms/international_standards/{synchronous_machines,excitation_systems,governors,power_system_stabilizers}`.
