"""Compare actual ESD1 active-current lag equations at common commands."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.battery_energy_storage.esd1_rms_template import get_esd1_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both lag derivatives with inactive limits and equal command.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root / 'andes_esd1_10mw_qmatched.json'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESD1
    model.tip.v[:] = 0.02
    model.Ipcmd_lim.zi[:] = 1.0
    model.Ipcmd_lim.zl[:] = 0.0
    model.Ipcmd_lim.zu[:] = 0.0
    model.Fvl.v[:] = 1.0
    model.Fvh.v[:] = 1.0
    model.Ffl.v[:] = 1.0
    model.Ffh.v[:] = 1.0
    model.recflag.v[:] = 1.0
    block: Block = next(child for child in get_esd1_rms_template(VarFactory()).block.get_all_blocks()
                        if any(variable.name == 'Ipout_y' for variable in child.state_vars))
    derivative: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'Ipout_y')
    variables: dict[str, Var] = dict((variable.name, variable) for variable in derivative.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['tip'].uid] = 0.02
    currents: np.ndarray = np.linspace(-0.2, 0.2, 161)
    andes_rates: np.ndarray = np.empty_like(currents)
    veragrid_rates: np.ndarray = np.empty_like(currents)
    model.Ipcmd_x.v[:] = 0.15
    values[variables['Ip_cmd'].uid] = 0.15
    for sample in range(currents.size):
        model.Ipout_y.v[:] = currents[sample]
        model.Ipout_y.e[:] = 0.0
        model.f_update()
        andes_rates[sample] = float(model.Ipout_y.e[0] / model.Ipout_y.t_const.v[0])
        values[variables['Ipout_y'].uid] = float(currents[sample])
        veragrid_rates[sample] = float(derivative.eval_uid(values))
    assert np.allclose(andes_rates, (0.15 - currents) / 0.02, atol=1e-12)
    assert np.allclose(veragrid_rates, andes_rates, atol=1e-12)
    model.tiq.v[:] = 0.02
    model.Iqcmd_lim.zi[:] = 1.0
    model.Iqcmd_lim.zl[:] = 0.0
    model.Iqcmd_lim.zu[:] = 0.0
    model.Iqcmd_x.v[:] = 0.12
    reactive_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'Iqout_y')
    reactive_vars: dict[str, Var] = dict((variable.name, variable) for variable in reactive_eq.get_vars())
    reactive_values: dict[int, float] = dict((variable.uid, 0.0) for variable in reactive_vars.values())
    reactive_values[reactive_vars['tiq'].uid] = 0.02
    reactive_values[reactive_vars['Iq_cmd'].uid] = 0.12
    andes_reactive: np.ndarray = np.empty_like(currents)
    veragrid_reactive: np.ndarray = np.empty_like(currents)
    for sample in range(currents.size):
        model.Iqout_y.v[:] = currents[sample]
        model.Iqout_y.e[:] = 0.0
        model.f_update()
        andes_reactive[sample] = float(model.Iqout_y.e[0] / model.Iqout_y.t_const.v[0])
        reactive_values[reactive_vars['Iqout_y'].uid] = float(currents[sample])
        veragrid_reactive[sample] = float(reactive_eq.eval_uid(reactive_values))
    assert np.allclose(andes_reactive, (0.12 - currents) / 0.02, atol=1e-12)
    assert np.allclose(veragrid_reactive, andes_reactive, atol=1e-12)
    pd.DataFrame(dict(current=currents, andes_rate=andes_rates, veragrid_rate=veragrid_rates,
                      andes_reactive_rate=andes_reactive, veragrid_reactive_rate=veragrid_reactive)).to_csv(
        root / 'current_lag_sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(currents, andes_rates, label='ANDES active-current derivative')
    axes[0].plot(currents, veragrid_rates, linestyle='--', label='VeraGrid active-current derivative')
    axes[1].plot(currents, andes_reactive, label='ANDES reactive-current derivative')
    axes[1].plot(currents, veragrid_reactive, linestyle='--', label='VeraGrid reactive-current derivative')
    axes[0].set(ylabel='Derivative (pu/s)', title='ESD1 current lags with common commands')
    axes[1].set(xlabel='Current (pu)', ylabel='Derivative (pu/s)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / 'current_lag_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
