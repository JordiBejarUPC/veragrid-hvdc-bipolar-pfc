"""Evaluate REECB current-circle residuals using the vectorized RMS compiler."""
from pathlib import Path
import shutil
from typing import Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.jit_compiler import RMSCompilerVec, SparseJacobianEvaluatorVecWrapper
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate a batch of prescribed currents around the circle boundary.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    block: Block = build_reecb_template(VarFactory()).block
    bound: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.IqMin.y_REECB')
    equation: Expr = block.algebraic_eqs[block.algebraic_vars.index(bound)]
    variables: list[Var] = list(equation.get_vars())
    indices: dict[str, int] = dict((var.name, index) for index, var in enumerate(variables))
    bindings: dict[int, str] = dict((var.uid, f'vrs[{index},:]') for index, var in enumerate(variables))
    compiler: RMSCompilerVec = RMSCompilerVec(variables, list(), list(), list(), bindings)
    function: Callable = compiler.compile_rhs(list((equation,)), 'audit_reecb_vector_circle')
    jacobian: SparseJacobianEvaluatorVecWrapper = compiler.compile_sparse_jacobian(
        list((equation,)), variables, 'audit_reecb_vector_jac', independent_partials=True,
    )
    shutil.copyfile(Path(function.__code__.co_filename), destination / 'vectorized_circle_source.py')
    shutil.copyfile(Path(jacobian._filler_fn.__code__.co_filename), destination / 'vectorized_jacobian_source.py')
    pd.DataFrame(dict(variable=list(var.name for var in variables),
                      array_index=list(range(len(variables))))).to_csv(destination / 'vectorized_bindings.csv', index=False)
    currents: np.ndarray = np.array((0.9, 0.999999, 1.0, 1.000001, 1.1))
    batch: np.ndarray = np.zeros((len(variables), currents.size))
    batch[indices['ctrl.currentLimitsCalculation1.IMaxPu_REECB'], :] = 1.0
    batch[indices['ctrl.firstOrder3.y_REECB'], :] = currents
    empty: np.ndarray = np.empty((0, currents.size))
    with np.errstate(invalid='ignore', divide='ignore'):
        residuals: np.ndarray = function(batch, empty, empty, empty)[0]
        jacobian_data: np.ndarray = jacobian(batch, empty, empty, empty, 0.001)
    active_index: int = indices['ctrl.firstOrder3.y_REECB']
    active_row: int = jacobian._cols.index(active_index)
    partials: np.ndarray = jacobian_data[active_row]
    assert np.isfinite(residuals[:3]).all() and np.isnan(residuals[3:]).all()
    assert np.isclose(partials[1], 707.10625084) and partials[2] == 0.0
    assert np.isnan(partials[3:]).all()
    pd.DataFrame(dict(active_current=currents, residual=residuals, active_partial=partials)).to_csv(
        destination / 'vectorized_radicand_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(currents, residuals, marker='o')
    axes[1].plot(currents, partials, marker='o')
    axes[0].set(ylabel='Residual', title='Vectorized REECB current-circle kernel')
    axes[1].set(xlabel='Prescribed active current (pu)', ylabel='Current partial')
    for axis in axes:
        axis.axvline(1.0, color='black', linewidth=0.7)
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'vectorized_radicand_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
