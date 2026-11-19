"""Compare zero-time and positive-time ExcELIN2 field realizations."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_elin2 import ExcELIN2Parameters, build_exc_e_l_i_n2_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare built field residuals with other inputs held equal.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, Block] = (
        build_exc_e_l_i_n2_template(VarFactory(), parameters=ExcELIN2Parameters(te2=0.0)).block,
        build_exc_e_l_i_n2_template(VarFactory(), parameters=ExcELIN2Parameters(te2=0.1)).block,
    )
    fields: np.ndarray = np.linspace(0.0, 2.0, 201)
    result: np.ndarray = np.empty((2, fields.size))
    for branch, block in enumerate(blocks):
        if branch == 0:
            index: int = next(i for i, var in enumerate(block.algebraic_vars)
                              if var.name.startswith('BrushlessFieldVoltagePu_'))
            equation: Expr = block.algebraic_eqs[index]
        else:
            index = next(i for i, var in enumerate(block.state_vars)
                         if var.name.startswith('BrushlessFieldVoltagePu_'))
            equation = block.state_eqs[index]
        variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
        values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
        for parameter, initial in block.event_dict.items():
            if parameter.uid in values and initial.value is not None:
                values[parameter.uid] = float(initial.value)
            else:
                pass
        values[variables['UsPu'].uid] = 1.0
        values[variables['UsRefPu'].uid] = 1.0
        values[variables['FieldCurrentFilterPu'].uid] = 1.0
        for sample in range(fields.size):
            values[variables['BrushlessFieldVoltagePu'].uid] = float(fields[sample])
            result[branch, sample] = float(equation.eval_uid(values))
    assert np.allclose(result[0], fields - 0.1 * result[1])
    dynamic_residual: np.ndarray = -0.1 * result[1]
    assert np.isclose(result[0, 50] - dynamic_residual[50], 0.5)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(field_voltage=fields, zero_time_residual=result[0],
                      positive_time_equilibrium_residual=dynamic_residual)).to_csv(
        destination / 'field_reduction_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(fields, result[0], label='Built TE2=0 algebraic residual')
    axes.plot(fields, dynamic_residual, label='Negative TE2 × built TE2=0.1 derivative')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Brushless field variable (pu)', ylabel='Residual',
             title='ExcELIN2 field equation and zero-time reduction')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'field_reduction_sweep.png', dpi=160)
    plt.close(figure)
    print('At field 0.5, zero-time residual minus dynamic equilibrium residual:',
          result[0, 50] - dynamic_residual[50])


if __name__ == '__main__':
    main()
else:
    pass
