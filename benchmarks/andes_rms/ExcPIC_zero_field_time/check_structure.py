"""Inspect the built CGMES ExcPIC zero-field-time realization."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_pic import ExcPICParameters, build_exc_p_i_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the default zero-time field equations and graph sizes.

    :return: None.
    """
    plt.switch_backend('Agg')
    zero: Block = build_exc_p_i_c_template(VarFactory()).block
    dynamic: Block = build_exc_p_i_c_template(VarFactory(), parameters=ExcPICParameters(te=0.1, ke=1.0)).block
    assert len(zero.algebraic_vars) == 4 and len(zero.algebraic_eqs) == 5
    assert len(dynamic.algebraic_vars) == len(dynamic.algebraic_eqs) == 4
    balance: Expr = zero.algebraic_eqs[-2]
    clamp: Expr = zero.algebraic_eqs[-1]
    variables: dict[str, Var] = dict((var.name.split('_ExcPIC_')[0], var)
                                    for group in (balance.get_vars(), clamp.get_vars()) for var in group)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['VtRePu'].uid] = 1.0
    values[variables['IfdPu'].uid] = 1.0
    fields: np.ndarray = np.linspace(-0.5, 5.0, 111)
    balance_zero: np.ndarray = np.empty_like(fields)
    balance_driven: np.ndarray = np.empty_like(fields)
    clamp_residual: np.ndarray = np.empty_like(fields)
    for index in range(fields.size):
        values[variables['EfdPu'].uid] = float(fields[index])
        values[variables['VrPu'].uid] = 0.0
        balance_zero[index] = float(balance.eval_uid(values))
        values[variables['VrPu'].uid] = 0.5
        balance_driven[index] = float(balance.eval_uid(values))
        clamp_residual[index] = float(clamp.eval_uid(values))
    assert np.allclose(balance_zero, 0.0)
    assert np.allclose(clamp_residual, 0.0)
    assert np.allclose(balance_driven, balance_driven[0]) and abs(balance_driven[0]) > 1.0
    canonical: list[Var] = list(var for var in zero.event_dict if var.name.startswith('ExcPIC.'))
    assert len(canonical) == 23
    assert all(var not in equation.get_vars() for var in canonical for equation in zero.state_eqs)
    assert all(var not in equation.get_vars() for var in canonical for equation in zero.algebraic_eqs)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(field_voltage=fields, balance_vr_zero=balance_zero,
                      balance_vr_half=balance_driven, clamp_residual=clamp_residual)).to_csv(
        destination / 'zero_time_residuals.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(fields, balance_zero, label='Balance, regulator 0')
    axes.plot(fields, balance_driven, label='Balance, regulator 0.5')
    axes.plot(fields, clamp_residual, linestyle='--', label='Field clamp residual')
    axes.set(xlabel='Field voltage (pu)', ylabel='Algebraic residual',
             title='Default ExcPIC zero-time field constraints')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'zero_time_residuals.png', dpi=160)
    plt.close(figure)
    print('Zero-time graph: 4 algebraic variables, 5 equations; driven balance:', balance_driven[0])
    print('Canonical parameter entries:', len(canonical), 'used in runtime state/algebraic equations: 0')


if __name__ == '__main__':
    main()
else:
    pass
