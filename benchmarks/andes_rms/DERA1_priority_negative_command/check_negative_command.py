"""Compare DERA1 and PVD1 priority paths for negative active requests."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.dera1_current_limit import build_dera1_current_limit_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep prescribed active requests at fixed reactive request.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'ieee14_pvd1.json'), default_config=True,
                             setup=False, autogen_stale=False)
    system.PVD1.pqflag.v[0] = 1.0
    system.PVD1.recflag.v[0] = 0.0
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.PVD1
    assert float(model.SWPQ.s1[0]) == 1.0
    model.ialim.v[0] = 1.0
    block: Block = build_dera1_current_limit_template(VarFactory(), imax=1.0,
                                                      active_current_priority=True, generator=True).block
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for var in block.algebraic_vars + block.in_vars + list(block.event_dict))
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['IMAX'].uid] = 1.0
    values[variables['ReactiveCurrentCommandPu'].uid] = 0.5
    requests: np.ndarray = np.linspace(-1.0, 1.0, 201)
    andes_active: np.ndarray = np.empty_like(requests)
    andes_reactive: np.ndarray = np.empty_like(requests)
    grid_active: np.ndarray = np.empty_like(requests)
    grid_reactive: np.ndarray = np.empty_like(requests)
    for sample in range(requests.size):
        model.Ipmax.v[0] = 1.0
        model.Iqmax.v[0] = 1.0
        model.Ipul.v[0] = requests[sample]
        model.Iqul.v[0] = 0.5
        model.Ipcmd_x.v[0] = requests[sample]
        model.Iqcmd_x.v[0] = 0.5
        model.l_update_var(0.0)
        model.b_update()
        model.s_update_var()
        model.Iqmax.v[0] = 0.0
        model.Iqmax.e[:] = 0.0
        model.Ipcmd_x.e[:] = 0.0
        model.Iqcmd_x.e[:] = 0.0
        model.g_update()
        capability: float = float(model.Iqmax.e[0])
        assert np.isclose(float(model.Ipcmd_x.e[0]), 0.0)
        assert np.isclose(float(model.Iqcmd_x.e[0]), 0.0)
        model.Iqmax.v[0] = capability
        model.l_update_var(0.0)
        model.b_update()
        andes_active[sample] = float(model.Ipcmd_y.v[0])
        andes_reactive[sample] = float(model.Iqcmd_y.v[0])
        values[variables['ActiveCurrentCommandPu'].uid] = float(requests[sample])
        # Evaluate the actual four algebraic constraints in their dependency order.
        for variable, equation in zip(block.algebraic_vars, block.algebraic_eqs):
            values[variable.uid] = 0.0
            values[variable.uid] = -float(equation.eval_uid(values))
        grid_active[sample] = values[variables['LimitedActiveCurrentPu'].uid]
        grid_reactive[sample] = values[variables['LimitedReactiveCurrentPu'].uid]
    assert np.isclose(andes_active[0], 0.0) and np.isclose(grid_active[0], 0.0)
    assert np.isclose(andes_reactive[0], 0.5) and np.isclose(grid_reactive[0], 0.0)
    assert np.allclose(andes_active, grid_active)
    assert np.allclose(andes_reactive[requests >= 0], grid_reactive[requests >= 0])
    pd.DataFrame(dict(active_request=requests, andes_active=andes_active, veragrid_active=grid_active,
                      andes_reactive=andes_reactive, veragrid_reactive=grid_reactive)).to_csv(
        destination / 'priority_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(requests, andes_active, label='ANDES PVD1')
    axes[0].plot(requests, grid_active, linestyle='--', label='VeraGrid DERA1')
    axes[0].set_ylabel('Limited active current')
    axes[0].legend()
    axes[1].plot(requests, andes_reactive, label='ANDES PVD1')
    axes[1].plot(requests, grid_reactive, linestyle='--', label='VeraGrid DERA1')
    axes[1].set(xlabel='Active-current request (pu)', ylabel='Limited reactive current')
    axes[1].legend()
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'priority_sweep.png', dpi=160)
    plt.close(figure)
    print('At active request -1: active 0 in both; reactive ANDES', andes_reactive[0],
          'VeraGrid', grid_reactive[0])


if __name__ == '__main__':
    main()
else:
    pass
