"""Evaluate REECB's reactive output constraint at its declared default capability."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var


def main() -> None:
    """Check whether the default zero output can satisfy the local command residual.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    block: Block = build_reecb_template(VarFactory()).block
    variables: dict[str, Var] = dict((var.name, var) for var in block.get_all_vars())
    variables.update(dict((var.name, var) for var in block.event_dict))
    imax: Var = variables['ctrl.IMaxPu_REECB']
    initial_id: Var = variables['ctrl.Id0Pu_REECB']
    imax_value: Const = block.event_dict[imax]
    id_value: Const = block.event_dict[initial_id]
    assert isinstance(imax_value, Const) and isinstance(id_value, Const)
    bound: Var = variables['ctrl.IqMin.y_REECB']
    command: Var = variables['ctrl.iqCmdPu_REECB']
    bound_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(bound)]
    command_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(command)]
    values: dict[int, float] = dict((var.uid, 0.0) for equation in (bound_eq, command_eq) for var in equation.get_vars())
    values[variables['ctrl.currentLimitsCalculation1.IMaxPu_REECB'].uid] = float(imax_value.value)
    values[variables['ctrl.firstOrder3.y_REECB'].uid] = float(id_value.value)
    capability: float = -float(bound_eq.eval_uid(values))
    assert np.isclose(capability, np.sqrt(1.1 ** 2 - 0.8 ** 2))
    values[bound.uid] = capability
    values[command.uid] = 0.0
    # Include points straddling the implemented 1e-6 switching threshold.
    requests: np.ndarray = np.concatenate((np.linspace(-3.0, 3.0, 601),
                                           np.array((-capability - 1e-6, -capability,
                                                     -capability + 1e-6))))
    requests.sort()
    residual: np.ndarray = np.empty_like(requests)
    for index, request in enumerate(requests):
        values[variables['ctrl.add1.y_REECB'].uid] = float(request)
        residual[index] = float(command_eq.eval_uid(values))
    initial_command: Const = block.init_eqs[command]
    assert isinstance(initial_command, Const) and initial_command.value == 0.0
    assert np.allclose(np.abs(residual), capability)
    pd.DataFrame(dict(request=requests, zero_command_residual=residual)).to_csv(
        destination / 'default_initial_constraint.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(requests, residual)
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Prescribed add1 request (pu)', ylabel='Residual at iqCmdPu=0 (pu)',
             title='Generated REECB default initial reactive-output constraint')
    axes.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'default_initial_constraint.png', dpi=160)
    plt.close(figure)
    print('Default capability:', capability, 'minimum sampled absolute residual:', np.min(np.abs(residual)))


if __name__ == '__main__':
    main()
else:
    pass
