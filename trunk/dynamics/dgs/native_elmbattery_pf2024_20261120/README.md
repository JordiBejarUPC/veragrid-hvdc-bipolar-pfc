# Native ElmBattery R/L exports

Collected on 20 November 2026 from PowerFactory 2024 through VM100 job `1f79e88514e04c3495a7e5a59113d751` under Pablo's personal compute account. `export_matrix.py` ran on a dedicated copy of `VeraGrid DGS Fixtures bess 20261109` and a copied export definition. It restored the previously active project and study case. The job's `manifest.json` records native load-flow, RMS initialization, and export return codes. All four returned zero.

| Case | Ri (ohm) | Li (mH) |
| --- | ---: | ---: |
| battery_rl | 0.0062500000931322575 | 0.012500000186264515 |
| battery_ideal | 0 | 0 |
| battery_pure_inductance | 0 | 0.012500000186264515 |
| battery_resistive | 0.0062500000931322575 | 0 |

The DGS files are direct native exports. The six local fixture tests check import fidelity and battery service state. PowerFactory's return codes do not establish VeraGrid trajectory parity or complete manufacturer BESS controller support.

## Native RMS voltage-step reference

`rms_reference/export_native_rms.py` runs on VM100 with PowerFactory 2024. It copies the
source fixture project, applies two native `EvtParam` events to `ElmBattery.uset`
(1.02 p.u. at 0.1 s and 1.00 p.u. at 0.2 s), and simulates to 0.4 s with a
1 ms RMS time step. The source project is left untouched. VM100 job
`77716547db8647529e3aea887c2c8558` produced the four CSV traces and
`rms_reference/manifest.json`: all four variants returned code 0 from `ComLdf`,
`ComInc`, and `ComSim`, with 403 samples each. The recorded signals are battery
terminal current and power, DC bus voltage, and AC bus voltage.

Run `rms_reference/plot_native_rms.py` with the repository Python environment to
rebuild `rms_reference/native_battery_uset_step.png`. These traces are native
PowerFactory references. They do not by themselves establish VeraGrid trajectory
parity; a full-controller VeraGrid simulation is still needed.

## VeraGrid initialization benchmark

Run `trunk/native_options_pf2024/bess_validation/compare_native_battery_uset.py` as a module from the repository root with the
repository virtual environment, then run `rms_reference/plot_comparison.py` to
rebuild `rms_reference/powerfactory_vs_veragrid_uset_step.png`. These earlier
battery DGS exports omit the converter's separate `Rdc`/`Ldc` fields, so VeraGrid
keeps their native `iVIsource=1` converter inactive on direct import. The
benchmark reads `Rdc=0.004 Ω` and `Ldc=40 mH` from the later native
`native_elmvscmono_pf2024_20261120/base_independent.dgs` export of the same
converter. It substitutes the matching independent AC current/DC R-L voltage
source equipment and activates it **before both load flow and RMS**.

All four VeraGrid battery variants start at zero current and stay there before
the first `uset` event at 0.1 s (numerical error below 1e-10 p.u.). With the
correct source impedance, the R+L and R-only current means from 0.35–0.40 s
are within 0.00001 kA of the PowerFactory means. The ideal and L-only native
traces retain large high-frequency oscillations, while their window means are
within about 0.003 kA of VeraGrid. This comparison checks the independent
source equipment and battery response; the full imported manufacturer
controller still does not initialize in VeraGrid.

`rms_reference/plot_veragrid_initialization.py` rebuilds the VeraGrid-only
current plot. The older DGS files without `Rdc`/`Ldc` remain inactive in the
separate raw-import RMS regression, where R+L and R-only batteries stay at zero
current without an event. The ideal and L-only variants need the explicitly
activated source-equipment benchmark to provide a valid DC load-flow voltage.
