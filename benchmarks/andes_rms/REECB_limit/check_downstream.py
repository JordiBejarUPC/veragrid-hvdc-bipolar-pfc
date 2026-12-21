"""Evaluate the generated REECB reactive clamps and internal lag."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both clamps and the lag with prescribed intermediate values.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    block: Block = build_reecb_template(VarFactory()).block
    names: tuple[str, str] = ('ctrl.varLimPIDFreeze.y_REECB', 'ctrl.iqCmdPu_REECB')
    equations: list[Expr] = list()
    for name in names:
        index: int = next(i for i, variable in enumerate(block.algebraic_vars) if variable.name == name)
        equations.append(block.algebraic_eqs[index])
    state_index: int = next(i for i, variable in enumerate(block.state_vars) if variable.name == 'ctrl.firstOrder2.y_REECB')
    equations.append(block.state_eqs[state_index])
    variables: dict[str, Var] = dict((variable.name, variable)
                                    for equation in equations for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['ctrl.IqMin.y_REECB'].uid] = 0.8
    values[variables['ctrl.firstOrder2.k_REECB'].uid] = 1.0
    values[variables['ctrl.firstOrder2.T_REECB'].uid] = 0.02
    requests: np.ndarray = np.linspace(-1.2, 1.2, 121)
    results: np.ndarray = np.empty((3, requests.size))
    for sample, request in enumerate(requests):
        values[variables['ctrl.varLimPIDFreeze.addFF.y_REECB'].uid] = float(request)
        values[variables['ctrl.add1.y_REECB'].uid] = float(request)
        values[variables[names[0]].uid] = 0.0
        values[variables[names[1]].uid] = 0.0
        results[0, sample] = -float(equations[0].eval_uid(values))
        results[1, sample] = -float(equations[1].eval_uid(values))
        values[variables[names[1]].uid] = results[1, sample]
        results[2, sample] = float(equations[2].eval_uid(values))
    assert names[1] in list(variable.name for variable in block.out_vars)
    assert np.allclose(results[0], results[1])
    assert np.isclose(results[1, 60], -0.8) and np.isclose(results[2, 60], -40.0)
    pd.DataFrame(dict(prescribed_request=requests, upstream_clamp=results[0], exported_command=results[1],
                      internal_lag_rate=results[2])).to_csv(destination / 'downstream_sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(requests, results[0], label='Upstream PI clamp')
    axes[0].plot(requests, results[1], linestyle='--', label='Exported command')
    axes[1].plot(requests, results[2], label='Internal lag rate at zero state')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    axes[0].set(ylabel='Current command (pu)', title='Generated REECB at prescribed 0.8 capability')
    axes[1].set(xlabel='Prescribed request (pu)', ylabel='Lag rate (pu/s)')
    figure.tight_layout()
    figure.savefig(destination / 'downstream_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
