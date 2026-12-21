"""Inspect algebraic equation ownership in the built VSC AC2AC template."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.converters.vsc_ac2ac import VscAc2acModel
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate equation dependencies and a numerical residual Jacobian.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = VscAc2acModel(VarFactory()).block
    equations: list[Expr] = block.algebraic_eqs
    unknowns: list[Var] = block.algebraic_vars
    assert len(equations) == 4 and len(unknowns) == 5
    variables: dict[str, Var] = dict()
    for equation in equations:
        for variable in equation.get_vars():
            variables[variable.name] = variable
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict([
        ('vac_', 1.0), ('theta_ac_', 0.1), ('vdc_', 1.0), ('rT', 0.01), ('xT', 0.1),
        ('pac', 0.2), ('qac', 0.1), ('alpha', 0.05), ('am', 0.8), ('pdc', -0.2),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    incidence: np.ndarray = np.zeros((len(equations), len(unknowns)), dtype=int)
    jacobian: np.ndarray = np.zeros_like(incidence, dtype=float)
    epsilon: float = 1e-6
    for row, equation in enumerate(equations):
        present: set[int] = {variable.uid for variable in equation.get_vars()}
        for column, unknown in enumerate(unknowns):
            if unknown.uid in present:
                incidence[row, column] = 1
                center: float = values[unknown.uid]
                values[unknown.uid] = center + epsilon
                upper: float = float(equation.eval_uid(values))
                values[unknown.uid] = center - epsilon
                lower: float = float(equation.eval_uid(values))
                values[unknown.uid] = center
                jacobian[row, column] = (upper - lower) / (2.0 * epsilon)
            else:
                pass
    output_names: list[str] = [variable.name for variable in block.out_vars]
    unowned: set[str] = set(output_names) - {variable.name for variable in unknowns} - {variable.name for variable in block.in_vars}
    assert unowned == {'iac', 'phi_ac'}
    rank: int = int(np.linalg.matrix_rank(jacobian))
    assert rank <= 4
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(incidence, columns=[variable.name for variable in unknowns],
                 index=[f'equation_{i + 1}' for i in range(len(equations))]).to_csv(destination / 'incidence.csv')
    pd.DataFrame(jacobian, columns=[variable.name for variable in unknowns],
                 index=[f'equation_{i + 1}' for i in range(len(equations))]).to_csv(destination / 'jacobian.csv')
    pd.DataFrame(dict(metric=['algebraic_equations', 'algebraic_unknowns', 'sample_jacobian_rank', 'unowned_outputs'],
                      value=[str(len(equations)), str(len(unknowns)), str(rank), ', '.join(sorted(unowned))])).to_csv(
        destination / 'summary.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 3.5))
    axes.imshow(incidence, cmap='Blues', vmin=0, vmax=1, aspect='auto')
    axes.set_xticks(np.arange(len(unknowns)), labels=[v.name for v in unknowns])
    axes.set_yticks(np.arange(len(equations)), labels=[f'equation {i+1}' for i in range(len(equations))])
    axes.set_title('Built VSC AC2AC equation dependencies')
    figure.tight_layout()
    figure.savefig(destination / 'incidence.png', dpi=160)
    plt.close(figure)
    print('Equations:', len(equations), 'unknowns:', len(unknowns), 'rank:', rank, 'unowned outputs:', unowned)


if __name__ == '__main__':
    main()
else:
    pass
