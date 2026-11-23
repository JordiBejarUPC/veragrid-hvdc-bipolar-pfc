"""Evaluate the REECB current-circle expression through the scalar RMS compiler."""
from pathlib import Path
import shutil
from typing import Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.jit_compiler import RMSCompiler
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the generated scalar residual across the circle boundary.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    block: Block = build_reecb_template(VarFactory()).block
    bound: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.IqMin.y_REECB')
    equation: Expr = block.algebraic_eqs[block.algebraic_vars.index(bound)]
    variables: list[Var] = list(equation.get_vars())
    indices: dict[str, int] = dict((var.name, index) for index, var in enumerate(variables))
    bindings: dict[int, str] = dict((var.uid, f'vrs[{index}]') for index, var in enumerate(variables))
    compiler: RMSCompiler = RMSCompiler(variables, list(), list(), list(), bindings)
    function: Callable = compiler.compile_rhs(list((equation,)), 'audit_reecb_circle')
    shutil.copyfile(Path(function.__code__.co_filename), destination / 'compiled_circle_source.py')
    pd.DataFrame(dict(variable=list(var.name for var in variables),
                      array_index=list(range(len(variables))))).to_csv(destination / 'compiled_bindings.csv', index=False)
    x: np.ndarray = np.zeros(len(variables))
    x[indices['ctrl.currentLimitsCalculation1.IMaxPu_REECB']] = 1.0
    empty: np.ndarray = np.empty(0)
    currents: np.ndarray = np.linspace(0.8, 1.2, 81)
    residuals: np.ndarray = np.empty_like(currents)
    for index, current in enumerate(currents):
        x[indices['ctrl.firstOrder3.y_REECB']] = current
        with np.errstate(invalid='ignore'):
            residuals[index] = function(x, empty, empty, empty)[0]
    assert np.isfinite(residuals[currents <= 1.0]).all()
    assert np.isnan(residuals[currents > 1.0]).all()
    pd.DataFrame(dict(active_current=currents, compiled_residual=residuals,
                      nonfinite=~np.isfinite(residuals))).to_csv(destination / 'compiled_radicand_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(currents, residuals, label='Compiled residual')
    axes.axvline(1.0, color='black', linewidth=0.7, label='Circle boundary')
    axes.set(xlabel='Prescribed active-current signal (pu)', ylabel='Residual',
             title='Scalar RMS compiled REECB circle constraint')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'compiled_radicand_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
