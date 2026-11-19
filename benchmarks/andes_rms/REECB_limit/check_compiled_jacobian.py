"""Inspect the compiled scalar REECB current-circle Jacobian near its boundary."""
from pathlib import Path
import shutil

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.jit_compiler import RMSCompiler, SparseJacobianEvaluatorWrapper
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate local residual partials around a unit current-circle boundary.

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
    jacobian: SparseJacobianEvaluatorWrapper = compiler.compile_sparse_jacobian(
        list((equation,)), variables, 'audit_reecb_circle_jac', independent_partials=True,
    )
    shutil.copyfile(Path(jacobian._filler_fn.__code__.co_filename), destination / 'compiled_jacobian_source.py')
    pd.DataFrame(dict(variable=list(var.name for var in variables),
                      array_index=list(range(len(variables))))).to_csv(destination / 'compiled_jacobian_bindings.csv', index=False)
    vector: np.ndarray = np.zeros(len(variables))
    vector[indices['ctrl.currentLimitsCalculation1.IMaxPu_REECB']] = 1.0
    empty: np.ndarray = np.empty(0)
    currents: np.ndarray = np.array((0.99, 0.999, 0.9999, 0.999999, 0.9999999, 1.0, 1.000001, 1.01))
    partials: np.ndarray = np.empty((len(currents), len(variables)))
    for row, current in enumerate(currents):
        vector[indices['ctrl.firstOrder3.y_REECB']] = current
        with np.errstate(invalid='ignore', divide='ignore'):
            partials[row, :] = jacobian(vector, empty, empty, empty, 0.001).toarray()[0]
    active_index: int = indices['ctrl.firstOrder3.y_REECB']
    bound_index: int = indices['ctrl.IqMin.y_REECB']
    assert np.isclose(partials[3, active_index], 707.10625084)
    assert partials[5, active_index] == 0.0
    assert np.isnan(partials[6:, active_index]).all()
    assert np.allclose(partials[:, bound_index], 1.0)
    frame: pd.DataFrame = pd.DataFrame(partials, columns=list(var.name for var in variables))
    frame.insert(0, 'active_current', currents)
    frame.to_csv(destination / 'compiled_jacobian_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(np.arange(len(currents)), partials[:, active_index], marker='o')
    axes.set_xticks(np.arange(len(currents)), list(f'{value:.7f}' for value in currents), rotation=30)
    axes.set(xlabel='Prescribed active current (pu)', ylabel='Residual partial with respect to current',
             title='REECB scalar compiled Jacobian at circle boundary')
    axes.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'compiled_jacobian_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
