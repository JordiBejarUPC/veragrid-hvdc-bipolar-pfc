"""Inspect the constructed PF/VAr common controller state right-hand side."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.voltage_compensators.p_f_v_ar_type2_common1 import build_p_f_v_ar_type2_common1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep the derivative symbol in the built state equation.

    :return: None.
    """
    plt.switch_backend('Agg')
    # A unit integral gain and Q error 0.1 make the expected PI drive explicit.
    block: Block = build_p_f_v_ar_type2_common1_template(VarFactory()).block
    rhs: Expr = block.state_eqs[0]
    derivative: Var = block.diff_vars[0]
    variables: dict[str, Var] = dict((variable.name.rsplit('_PFVArType2Common1', 1)[0], variable)
                                     for variable in rhs.get_vars())
    assert derivative.uid in {variable.uid for variable in rhs.get_vars()}
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict([
        ('PFVArType2Common1.j', 1.0), ('PFVArType2Common1.ki', 1.0),
        ('PFVArType2Common1.ref', 0.1), ('QPu', 0.0),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    derivative_values: np.ndarray = np.linspace(-1.0, 1.0, 201)
    rhs_values: np.ndarray = np.empty_like(derivative_values)
    for index in range(derivative_values.size):
        values[derivative.uid] = float(derivative_values[index])
        rhs_values[index] = float(rhs.eval_uid(values))
    residual: np.ndarray = derivative_values - rhs_values
    assert np.allclose(rhs_values, derivative_values - 0.1)
    assert np.allclose(residual, 0.1)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(derivative_symbol=derivative_values, stored_state_rhs=rhs_values,
                      derivative_minus_rhs=residual)).to_csv(destination / 'state_rhs_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(derivative_values, rhs_values, label='Built state RHS')
    axes.plot(derivative_values, derivative_values, linestyle='--', label='Derivative symbol')
    axes.plot(derivative_values, residual, label='Derivative minus built RHS')
    axes.set(xlabel='Prescribed derivative symbol', ylabel='Value',
             title='PFVAr Type2 Common1 with unit gain and 0.1 pu error')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'state_rhs_sweep.png', dpi=160)
    plt.close(figure)
    print('Residual derivative minus RHS at nonzero error:', residual[100])


if __name__ == '__main__':
    main()
else:
    pass
