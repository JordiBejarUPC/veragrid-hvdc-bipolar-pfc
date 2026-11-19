"""Inspect how the PV-load builder uses its voltage-reference argument."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.load_characteristics.pv_load_template import PVLoadBuild
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare built event initialization with the supplied reference value.

    :return: None.
    """
    plt.switch_backend('Agg')
    requested: np.ndarray = np.linspace(0.9, 1.1, 41)
    evaluated: np.ndarray = np.empty_like(requested)
    for index in range(requested.size):
        # Rebuild the graph each time so constructor arguments are actually exercised.
        block: Block = PVLoadBuild(VarFactory(), Vg0_val=float(requested[index])).block
        reference: Var = next(variable for variable in block.event_dict if variable.name == 'Vg0')
        expression: Expr = block.event_dict[reference]
        dependencies: set[str] = {variable.name for variable in expression.get_vars()}
        assert dependencies == {'Vm'}
        voltage: Var = next(variable for variable in expression.get_vars() if variable.name == 'Vm')
        evaluated[index] = float(expression.eval_uid(dict(((voltage.uid, 1.0),))))
    assert np.allclose(evaluated, 1.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(requested_reference_pu=requested, built_expression_at_vm_1_pu=evaluated)).to_csv(
        destination / 'reference_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(requested, evaluated, label='Built Vg0 event expression at Vm = 1 pu')
    axes.plot(requested, requested, linestyle='--', label='Requested Vg0 argument')
    axes.set(xlabel='Requested Vg0_val (pu)', ylabel='Reference value (pu)',
             title='PV load reference initialization expression')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'reference_sweep.png', dpi=160)
    plt.close(figure)
    print('Built Vg0 dependency is Vm for all', len(requested), 'requested values')


if __name__ == '__main__':
    main()
else:
    pass
