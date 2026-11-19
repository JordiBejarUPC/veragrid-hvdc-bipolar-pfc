"""Compare actual generated REECB and ANDES REECB1 current limiters."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare reactive commands for an explicitly prescribed capability.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'ieee14_reecb1.json'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REECB1
    model.Iqmax.v[:] = 0.8
    # Refresh the sign-derived lower limit before checking limiter flags.
    lower: np.ndarray = model.Iqmin.v
    assert np.allclose(lower, -0.8)
    block: Block = build_reecb_template(VarFactory()).block
    min_var: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.IqMin.y_REECB')
    command_var: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.iqCmdPu_REECB')
    minimum_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(min_var)]
    command_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(command_var)]
    variables: dict[str, Var] = dict((var.name, var) for group in (minimum_eq.get_vars(), command_eq.get_vars())
                                    for var in group)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['ctrl.currentLimitsCalculation1.IMaxPu_REECB'].uid] = 1.0
    values[variables['ctrl.firstOrder3.y_REECB'].uid] = 0.6
    capability: float = -float(minimum_eq.eval_uid(values))
    assert np.isclose(capability, 0.8)
    values[min_var.uid] = capability
    requests: np.ndarray = np.linspace(-1.2, 1.2, 121)
    grid_outputs: np.ndarray = np.empty_like(requests)
    andes_outputs: np.ndarray = np.empty_like(requests)
    for sample in range(requests.size):
        model.Qsel.v[:] = requests[sample]
        model.Iqinj_y.v[:] = 0.0
        model.IqHL_x.v[:] = requests[sample]
        model.IqHL_x.e[:] = 0.0
        model.l_update_var(0.0)
        model.g_update()
        assert np.isclose(float(model.IqHL_x.e[0]), 0.0)
        model.b_update()
        andes_outputs[sample] = float(model.IqHL_y.v[0])
        values[variables['ctrl.add1.y_REECB'].uid] = float(requests[sample])
        grid_outputs[sample] = -float(command_eq.eval_uid(values))
    assert np.allclose(andes_outputs, np.clip(requests, -0.8, 0.8))
    assert np.isclose(andes_outputs[60], 0.0) and np.isclose(grid_outputs[60], -0.8)
    pd.DataFrame(dict(request_pu=requests, andes_limiter_output=andes_outputs,
                      veragrid_limiter_output=grid_outputs)).to_csv(destination / 'both_models_reactive_limit.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(requests, andes_outputs, label='ANDES actual limiter')
    axes.plot(requests, grid_outputs, label='VeraGrid generated limiter')
    axes.set(xlabel='Prescribed reactive-current request (pu)', ylabel='Limiter output (pu)',
             title='REECB reactive limiter at capability 0.8 pu')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'both_models_reactive_limit.png', dpi=160)
    plt.close(figure)
    print('At request zero: ANDES', andes_outputs[60], 'VeraGrid', grid_outputs[60])


if __name__ == '__main__':
    main()
else:
    pass
