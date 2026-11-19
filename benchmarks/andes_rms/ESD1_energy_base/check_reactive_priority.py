"""Compare ESD1 active-current headroom under reactive priority."""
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
    """Sweep reactive demand at unit voltage with an interior SOC.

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
    model.SWPQ.s0[:] = 1.0
    model.SWPQ.s1[:] = 0.0
    model.ialim.v[:] = 1.0
    model.Iqmax.v[:] = 1.0
    model.pIG_y.v[:] = 0.5
    model.SOClim.check_var()
    model.Fvl.v[:] = 1.0
    model.Fvh.v[:] = 1.0
    model.Ffl.v[:] = 1.0
    model.Ffh.v[:] = 1.0
    model.recflag.v[:] = 1.0
    block: Block = next(child for child in get_esd1_rms_template(VarFactory()).block.get_all_blocks()
                        if any(variable.name == 'Ip_max' for variable in child.algebraic_vars))
    equation: Expr = next(eq for variable, eq in zip(block.algebraic_vars, block.algebraic_eqs) if variable.name == 'Ip_max')
    variables: dict[str, Var] = dict((variable.name, variable) for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['Vm'].uid] = 1.0
    values[variables['ialim'].uid] = 1.0
    values[variables['qmin'].uid] = -2.0
    values[variables['qmax'].uid] = 2.0
    demands: np.ndarray = np.linspace(-1.2, 1.2, 241)
    andes_headroom: np.ndarray = np.empty_like(demands)
    veragrid_headroom: np.ndarray = np.empty_like(demands)
    for sample in range(demands.size):
        model.Iqcmd_x.v[:] = demands[sample]
        model.Iqcmd_lim.check_var()
        model.s_update_var()
        model.Ipmax.v[:] = 0.0
        model.Ipmax.e[:] = 0.0
        model.g_update()
        andes_headroom[sample] = float(model.Ipmax.e[0])
        values[variables['qref0'].uid] = float(demands[sample])
        veragrid_headroom[sample] = -float(equation.eval_uid(values))
    assert np.allclose(andes_headroom, np.sqrt(np.maximum(1.0 - np.minimum(np.abs(demands), 1.0) ** 2, 0.0)), atol=1e-12)
    assert np.allclose(veragrid_headroom, np.sqrt(np.maximum(1.0 - demands ** 2, 1e-8)), atol=1e-12)
    pd.DataFrame(dict(reactive_demand=demands, andes_active_headroom=andes_headroom,
                      veragrid_active_headroom=veragrid_headroom)).to_csv(root / 'reactive_priority_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(demands, andes_headroom, label='ANDES active-current limit')
    axes.plot(demands, veragrid_headroom, linestyle='--', label='VeraGrid active-current limit')
    axes.set(xlabel='Reactive demand (pu)', ylabel='Active-current limit (pu)', title='ESD1 reactive-priority headroom')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'reactive_priority_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
