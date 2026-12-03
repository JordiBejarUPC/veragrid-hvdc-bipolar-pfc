# PowSyBl – VeraGrid IIDM Benchmark Suite

This suite benchmarks VeraGrid's standalone XIIDM/IIDM parser and writer against PowSyBl (`pypowsybl`, when available in a dedicated Python environment) across:

- **Topology handling**: `BUS_BREAKER` and `NODE_BREAKER` voltage levels, `busbarSection`s, `internalConnection`s, retained vs. non-retained switches, and `.xiidm.bz2` roundtrips.
- **Power flow results**: Bus voltage magnitudes (`Vm` in p.u.), voltage angles (`Va` in deg), and branch active power flows (`Pf` in MW) for AC lines, 2W transformers with tap changers, shunts, SVCs, HVDC links, and areas.
- **Performance**: Parse time (`parse_ms`), power flow solve time (`pf_ms`), and compressed `.xiidm.bz2` write time (`write_bz2_ms`).

## Fixtures

- `src/tests/data/grids/ucte/network.xiidm`: Classic `BUS_BREAKER` network with 2W transformers, ratio tap changer, switches, and dangling lines.
- `benchmarks/powsybl_veragrid/fixtures/node_breaker_case.xiidm`: `NODE_BREAKER` + `BUS_BREAKER` mixed network with `busbarSection`, `internalConnection`, merged non-retained breaker, retained coupler, open disconnector, shunt, and 2W transformer with ratio tap changer.
- `benchmarks/powsybl_veragrid/fixtures/hvdc_svc_case.xiidm`: Two-area network with SVC, VSC converter stations, HVDC line, and `ControlArea` definitions.

## Running

Standalone (VeraGrid IIDM parser, writer, roundtrip, and power flow):

```bash
cd /home/santi/Git/eRoots/VeraGrid
.venv/bin/python benchmarks/powsybl_veragrid/run_powsybl_veragrid_benchmark.py
```

With side-by-side `pypowsybl` comparison (pass a Python interpreter that has `pypowsybl` installed):

```bash
.venv/bin/python benchmarks/powsybl_veragrid/run_powsybl_veragrid_benchmark.py \
  --powsybl-python /path/to/powsybl-env/bin/python
```

For an external case, including a private IIDM, run from the repository root:

```bash
.venv/bin/python -m benchmarks.powsybl_veragrid.compare_external_case /path/to/case.iidm \
  --powsybl-python /path/to/powsybl-env/bin/python
```

This comparison initializes from stored voltages and disables reactive limits,
distributed slack, transformer voltage control and phase regulation in both
engines. VeraGrid uses Levenberg–Marquardt with 100 maximum iterations. It
reports median, 95th-percentile and maximum complex-power differences for
connected lines with finite results and matching original IIDM IDs. It does
not verify that slack-bus selection, island treatment or every other control
setting is identical. A zero match count is not evidence of parity, and no
flow statistics are produced if either engine reports nonconvergence.
The VeraGrid report includes logged-error count and snapshot-signature
presence: an aggregate convergence flag can coexist with unsolved islands.
PowSyBl's previous-values initialization requires stored voltage magnitudes;
cases lacking them may fail before the comparison runs.

This prints one JSON record per engine without copying the input or overwriting
the fixture results. It reports nonconvergence rather than asserting. Bus
counts may differ because each engine represents and reduces node-breaker
topology differently. Both engines request stored IIDM voltage initialization;
other settings use engine defaults and do not establish equivalent numerical
models or results. The PowSyBl benchmark helper
reports the status of its first connected component.
