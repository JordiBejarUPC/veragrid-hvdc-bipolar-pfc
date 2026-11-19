"""Compare built polar and multilinear line terminal-power residuals."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.line.line_rms_ml_template import get_line_rms_ml_template
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep voltage angle with equal magnitudes and matched series admittance.

    :return: None.
    """
    plt.switch_backend('Agg')
    ml: Block = get_line_rms_ml_template(VarFactory()).block
    root: Block = get_line_rms_template(VarFactory()).block
    polar: Block = next(block for block in root.get_all_blocks() if block.algebraic_eqs)
    names: tuple[str, ...] = ('Pf', 'Pt', 'Qf', 'Qt')
    rows: np.ndarray = np.empty((201, 9))
    angles: np.ndarray = np.linspace(-0.2, 0.2, 201)
    for group_index, block in enumerate((ml, polar)):
        equations: list[Expr] = list()
        for name in names:
            equations.append(next(e for e in block.algebraic_eqs
                                  if any(v.name == name for v in e.get_vars())))
        variables: dict[str, Var] = dict()
        for equation in equations:
            for variable in equation.get_vars():
                variables[variable.name] = variable
        values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
        settings: dict[str, float] = dict([
            ('g', 5.0), ('b', -12.0), ('bsh', 0.0), ('gsh', 0.0),
            ('Vmf', 1.0), ('Vmt', 1.0), ('v0', 1.0), ('v2', 1.0),
            ('u', 1.0), ('vtap_f', 1.0), ('vtap_t', 1.0),
        ])
        for name, value in settings.items():
            if name in variables:
                values[variables[name].uid] = value
            else:
                pass
        for index in range(angles.size):
            values[variables['Vaf'].uid] = float(angles[index])
            rows[index, 0] = angles[index]
            for column, equation in enumerate(equations):
                rows[index, 1 + group_index * 4 + column] = -float(equation.eval_uid(values))
    assert np.allclose(rows[:, 1], rows[:, 5]) and np.allclose(rows[:, 3], rows[:, 7])
    assert np.isclose(rows[100, 4], 24.0) and np.isclose(rows[100, 8], 0.0, atol=1e-12)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(rows, columns=['angle_rad', 'ml_Pf', 'ml_Pt', 'ml_Qf', 'ml_Qt',
                                'polar_Pf', 'polar_Pt', 'polar_Qf', 'polar_Qt']).to_csv(
        destination / 'line_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(angles, rows[:, 2], label='Multilinear Pt')
    axes[0].plot(angles, rows[:, 6], linestyle='--', label='Polar Pt')
    axes[0].set_ylabel('Receiving-end P (pu)')
    axes[0].legend()
    axes[1].plot(angles, rows[:, 4], label='Multilinear Qt')
    axes[1].plot(angles, rows[:, 8], linestyle='--', label='Polar Qt')
    axes[1].set(xlabel='From-minus-to voltage angle (rad)', ylabel='Receiving-end Q (pu)')
    axes[1].legend()
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'line_sweep.png', dpi=160)
    plt.close(figure)
    print('Equal-voltage Qt: ML', rows[100, 4], 'polar', rows[100, 8])


if __name__ == '__main__':
    main()
else:
    pass
