"""Evaluate REECB circle kernels from the numba-comp RMS compiler module."""
from pathlib import Path
import shutil
from typing import Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.jit_compiler_rms_numba_comp import (
    RMSCompiler, RMSCompilerVec, SparseJacobianEvaluatorWrapper, SparseJacobianEvaluatorVecWrapper,
)
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate scalar and vector local residuals and Jacobian partials.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    block: Block = build_reecb_template(VarFactory()).block
    bound: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.IqMin.y_REECB')
    equation: Expr = block.algebraic_eqs[block.algebraic_vars.index(bound)]
    variables: list[Var] = list(equation.get_vars())
    indices: dict[str, int] = dict((var.name, index) for index, var in enumerate(variables))
    scalar_bindings: dict[int, str] = dict((var.uid, f'vrs[{index}]') for index, var in enumerate(variables))
    vector_bindings: dict[int, str] = dict((var.uid, f'vrs[{index},:]') for index, var in enumerate(variables))
    scalar_compiler: RMSCompiler = RMSCompiler(variables, list(), list(), list(), scalar_bindings)
    vector_compiler: RMSCompilerVec = RMSCompilerVec(variables, list(), list(), list(), vector_bindings)
    scalar_rhs: Callable = scalar_compiler.compile_rhs(list((equation,)), 'audit_numba_comp_circle')
    vector_rhs: Callable = vector_compiler.compile_rhs(list((equation,)), 'audit_numba_comp_vector_circle')
    scalar_jac: SparseJacobianEvaluatorWrapper = scalar_compiler.compile_sparse_jacobian(
        list((equation,)), variables, 'audit_numba_comp_jac',
    )
    vector_jac: SparseJacobianEvaluatorVecWrapper = vector_compiler.compile_sparse_jacobian(
        list((equation,)), variables, 'audit_numba_comp_vector_jac',
    )
    for source, name in ((scalar_rhs, 'numba_comp_scalar_rhs.py'), (vector_rhs, 'numba_comp_vector_rhs.py'),
                         (scalar_jac._filler_fn, 'numba_comp_scalar_jac.py'),
                         (vector_jac._filler_fn, 'numba_comp_vector_jac.py')):
        shutil.copyfile(Path(source.__code__.co_filename), destination / name)
    pd.DataFrame(dict(variable=list(var.name for var in variables),
                      array_index=list(range(len(variables))))).to_csv(destination / 'numba_comp_bindings.csv', index=False)
    currents: np.ndarray = np.array((0.9, 0.999999, 1.0, 1.000001, 1.1))
    batch: np.ndarray = np.zeros((len(variables), len(currents)))
    batch[indices['ctrl.currentLimitsCalculation1.IMaxPu_REECB']] = 1.0
    active_index: int = indices['ctrl.firstOrder3.y_REECB']
    batch[active_index] = currents
    empty: np.ndarray = np.empty(0)
    empty_vector: np.ndarray = np.empty((0, len(currents)))
    scalar_results: np.ndarray = np.empty((2, len(currents)))
    with np.errstate(invalid='ignore', divide='ignore'):
        for sample in range(len(currents)):
            scalar_results[0, sample] = scalar_rhs(batch[:, sample], empty, empty, empty)[0]
            scalar_results[1, sample] = scalar_jac(batch[:, sample], empty, empty, empty, 0.001).toarray()[0, active_index]
        vector_residuals: np.ndarray = vector_rhs(batch, empty_vector, empty_vector, empty_vector)[0]
        vector_data: np.ndarray = vector_jac(batch, empty_vector, empty_vector, empty_vector, 0.001)
    vector_partials: np.ndarray = vector_data[vector_jac._cols.index(active_index)]
    assert np.allclose(scalar_results[0], vector_residuals, equal_nan=True)
    assert np.allclose(scalar_results[1], vector_partials, equal_nan=True)
    assert np.isnan(vector_residuals[3:]).all() and np.isnan(vector_partials[3:]).all()
    assert np.isclose(vector_partials[1], 707.10625084) and vector_partials[2] == 0.0
    pd.DataFrame(dict(active_current=currents, scalar_residual=scalar_results[0],
                      scalar_partial=scalar_results[1], vector_residual=vector_residuals,
                      vector_partial=vector_partials)).to_csv(destination / 'numba_comp_sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(currents, scalar_results[0], marker='o', label='Scalar')
    axes[0].plot(currents, vector_residuals, linestyle='--', label='Vector')
    axes[1].plot(currents, scalar_results[1], marker='o', label='Scalar')
    axes[1].plot(currents, vector_partials, linestyle='--', label='Vector')
    axes[0].set(ylabel='Residual', title='Numba-comp RMS compiler kernels')
    axes[1].set(xlabel='Prescribed active current (pu)', ylabel='Current partial')
    for axis in axes:
        axis.axvline(1.0, color='black', linewidth=0.7)
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(destination / 'numba_comp_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
