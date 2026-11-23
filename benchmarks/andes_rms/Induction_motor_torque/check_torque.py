"""Compare built VeraGrid motor load torque with the ANDES polynomial form."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.auxiliary_functions import InductionMachineRole, build_induction_machine
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep slip for the built motor torque residual and analytical reference.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_induction_machine(VarFactory(), 'M', InductionMachineRole.MOTOR).block
    equation: Expr = next(item for item in block.algebraic_eqs
                          if any(variable.name == 'A_M' for variable in item.get_vars()))
    variables: dict[str, Var] = dict((variable.name, variable) for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['A_M'].uid] = 0.2
    values[variables['B_M'].uid] = 0.3
    values[variables['E_M'].uid] = 1.0
    values[variables['TLoad0Pu_M'].uid] = 1.0
    slips: np.ndarray = np.linspace(0.0, 0.5, 101)
    actual: np.ndarray = np.empty_like(slips)
    for sample in range(slips.size):
        values[variables['OmegaPu_M'].uid] = float(1.0 - slips[sample])
        actual[sample] = -float(equation.eval_uid(values))
    andes: np.ndarray = 1.0 - 0.7 * slips + 0.3 * slips ** 2
    assert np.allclose(actual - andes, -0.1 * slips ** 2)
    assert np.isclose(actual[-1], 0.7)
    assert np.isclose(andes[-1], 0.725)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(slip=slips, veragrid_torque_pu=actual,
                      andes_formula_torque_pu=andes, difference_pu=actual-andes)).to_csv(
        destination / 'torque_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(slips, actual, label='VeraGrid symbolic motor torque')
    axes.plot(slips, andes, label='ANDES polynomial expression')
    axes.set(xlabel='Slip (pu)', ylabel='Mechanical load torque (pu)',
             title='Induction motor torque under a stated coefficient mapping')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'torque_sweep.png', dpi=160)
    plt.close(figure)
    print('At slip 0.5:', actual[-1], andes[-1])


if __name__ == '__main__':
    main()
else:
    pass
