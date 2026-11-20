"""Evaluate local ANDES HYGOV equations at the archived prescribed point."""
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.hygov import NonlinearHydroGovernorParameters, build_hygov_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

# Select the audited checkout instead of the installed ANDES distribution.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Initialize a real ANDES HYGOV and evaluate its built residuals.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    case: Path = root / 'benchmarks/andes_rms/Kundur/kundur_ieee_no_shunt.json'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    system.add('HYGOV', dict(idx='hg', syn=1, R=0.05, r=0.3, Tf=0.05, Tr=0.5,
                             Tg=0.5, VELM=1.0, GMAX=1.0, GMIN=0.0,
                             Tw=1.0, At=1.0, qNL=0.08))
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.HYGOV
    # Work in the prescribed common per-unit base after ANDES setup has converted
    # the network's generator-base parameters to its internal system base.
    model.R.v[:] = 0.05
    model.r.v[:] = 0.3
    model.gr.v[:] = 1.0 / 0.3
    model.VELM.v[:] = 1.0
    model.GMAX.v[:] = 1.0
    model.GMIN.v[:] = 0.0
    model.gtpos.v[:] = 1.0 / 6.0
    model.dg.v[:] = 0.5
    model.LG_y.v[:] = 0.1
    model.pd.v[:] = 0.1
    model.pref.v[:] = 0.125
    model.LAG_y.v[:] = 0.5
    reset_times: np.ndarray = np.array([0.5, 5.0])
    integrator_rates: np.ndarray = np.empty_like(reset_times)
    filter_rates: np.ndarray = np.empty_like(reset_times)
    gate_rates: np.ndarray = np.empty_like(reset_times)
    for sample in range(reset_times.size):
        model.Tr.v[:] = reset_times[sample]
        model.tr.v[:] = 0.3 * reset_times[sample]
        model.s_update_var()
        model.l_update_var(0.0)
        # Model f_update accumulates residuals, so clear them for each sample.
        model.gtpos.e[:] = 0.0
        model.LG_y.e[:] = 0.0
        model.f_update()
        integrator_rates[sample] = float(model.gtpos.e[0])
        filter_rates[sample] = float(model.LG_y.e[0] / model.LG_y.t_const.v[0])
        gate_rates[sample] = integrator_rates[sample] + float(model.gr.v[0]) * filter_rates[sample]
        assert float(model.dg_lim.zi[0]) == 1.0
    assert np.allclose(gate_rates, 0.1)
    assert np.allclose(filter_rates, 0.0)
    pd.DataFrame(dict(reset_time_s=reset_times, andes_integrator_rate=integrator_rates,
                      andes_filter_rate=filter_rates, andes_gate_rate=gate_rates)).to_csv(
        Path(__file__).resolve().parent / 'andes_equation_evaluation.csv', index=False,
    )
    print('ANDES actual desired-gate rates:', gate_rates)

    # Hold desired gate and filter output fixed while the actual gate lags it.
    parameters: NonlinearHydroGovernorParameters = NonlinearHydroGovernorParameters(velocity=1.0)
    block: Block = build_hygov_template(VarFactory(), parameters=parameters).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('FilterOutputPu_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    settings: dict[str, float] = dict([('FilterOutputPu', 0.1), ('Rperm', 0.05),
                                      ('Tf', 0.05), ('PRefPu', 0.125)])
    for name, value in settings.items():
        values[variables[name].uid] = value
    actual_gates: np.ndarray = np.linspace(0.4, 0.6, 101)
    andes_rates: np.ndarray = np.empty_like(actual_gates)
    veragrid_rates: np.ndarray = np.empty_like(actual_gates)
    model.pd.e[:] = 0.0
    model.dg.e[:] = 0.0
    model.g_update()
    assert abs(float(model.pd.e[0])) < 1e-12
    assert abs(float(model.dg.e[0])) < 1e-12
    for sample in range(actual_gates.size):
        model.LAG_y.v[:] = actual_gates[sample]
        model.LG_y.e[:] = 0.0
        model.f_update()
        andes_rates[sample] = float(model.LG_y.e[0] / model.LG_y.t_const.v[0])
        values[variables['GatePu'].uid] = float(actual_gates[sample])
        veragrid_rates[sample] = float(derivative.eval_uid(values))
    assert np.allclose(andes_rates, 0.0, atol=1e-12)
    assert np.allclose(veragrid_rates, 0.5 - actual_gates, atol=1e-12)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(actual_gate=actual_gates, andes_filter_rate=andes_rates,
                      veragrid_filter_rate=veragrid_rates)).to_csv(destination / 'gate_feedback_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(actual_gates, andes_rates, label='ANDES desired-gate feedback')
    axes.plot(actual_gates, veragrid_rates, label='VeraGrid actual-gate feedback')
    axes.set(xlabel='Actual gate (pu)', ylabel='Filter derivative (pu/s)',
             title='HYGOV permanent droop with desired gate fixed at 0.5 pu')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'gate_feedback_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
