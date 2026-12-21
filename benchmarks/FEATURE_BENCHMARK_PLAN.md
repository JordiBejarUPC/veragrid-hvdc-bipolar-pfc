# VeraGrid benchmarks

| Category | Open-source tools | Commercial tools | Task owner(s) | Private issue / scope |
|---|---|---|---|---|
| Linear OPF | PyPSA; [Sienna / PowerSimulations.jl](https://sienna-platform.github.io/PowerSimulations.jl/latest/) (production cost, dispatch and scheduling; DC/PTDF formulations) | PowerFactory; PLEXOS; PROMOD; PSR tools; PowerGem | @SanPen; @titou1del | [#562](https://github.com/eRoots-Analytics/VeraGrid/issues/562) |
| Resource adequacy | Proposed: PRAS via SiennaPRASInterface.jl; GridPath RA Toolkit; ProGRESS | PLEXOS; PSR tools; PowerGem | TBD | No issue created yet |
| Investments | PyPSA | PLEXOS; PSR tools; PowerGem | @titou1del; @ilan-mitrani-hadida | [#567](https://github.com/eRoots-Analytics/VeraGrid/issues/567); methodology undecided |
| Nonlinear Power Flow | PowSyBl; pandapower; OpenDSS; MATPOWER; proposed: Sienna / PowerFlows.jl | PSS/E; PowerFactory | @SanPen; @ilan-mitrani-hadida; @titou1del | [#563](https://github.com/eRoots-Analytics/VeraGrid/issues/563); shared power-flow task |
| Linear Power Flow | MATPOWER; pandapower; PowSyBl on supported formulations; proposed: Sienna / PowerFlows.jl | PSS/E; PowerFactory | @SanPen; @ilan-mitrani-hadida | [#563](https://github.com/eRoots-Analytics/VeraGrid/issues/563); shared power-flow task |
| Linear Factors | MATPOWER; PyPSA; proposed: Sienna / PowerNetworkMatrices.jl | PSS/E; PowerFactory | TBD | No dedicated benchmark issue identified |
| Contingency Analysis (linear + nonlinear) | pandapower; PowSyBl; proposed: Sienna / PowerNetworkMatrices.jl for linear screening | PSS/E; PowerFactory | TBD | No dedicated benchmark issue identified |
| Short circuit | pandapower; OpenDSS | PSS/E; PowerFactory | TBD | No dedicated benchmark issue identified |
| Small Signal | ANDES; STAMP public source (license to verify); proposed: Sienna / PowerSimulationsDynamics.jl | MATLAB runtime for STAMP; PowerFactory | STAMP: @PabloDJ; regression comparisons: @mrosesgh; @PabloDJ; @msans01; @adiaz-tech | [#384](https://github.com/eRoots-Analytics/VeraGrid/issues/384), [#542](https://github.com/eRoots-Analytics/VeraGrid/issues/542) |
| RMS | Dynawo; ANDES; proposed: Sienna / PowerSimulationsDynamics.jl | MATLAB; PowerFactory; PSS/E | @mrosesgh; @PabloDJ; @msans01; @adiaz-tech | [#564](https://github.com/eRoots-Analytics/VeraGrid/issues/564); regression tests [#542](https://github.com/eRoots-Analytics/VeraGrid/issues/542) |
| EMT | ParaEMT | PSCAD; EMTP | @mrosesgh; @PabloDJ; @msans01; @adiaz-tech | [#565](https://github.com/eRoots-Analytics/VeraGrid/issues/565); regression tests [#542](https://github.com/eRoots-Analytics/VeraGrid/issues/542) |
