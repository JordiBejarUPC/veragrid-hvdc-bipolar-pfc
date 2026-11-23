"""Compare CGMES IEEE and non-IEEE ST6B output-supply equations."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_st6b import build_exc_i_e_e_e_s_t6_b_template
from VeraGridEngine.Templates.Rms.excitation_systems.exc_st6b import build_exc_s_t6_b_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate prescribed-output constraints with fixed regulator demand.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, Block] = (
        build_exc_i_e_e_e_s_t6_b_template(VarFactory()).block,
        build_exc_s_t6_b_template(VarFactory(), vilim=False, vmult=True, xc=0.0, ts=0.0).block,
    )
    voltages: np.ndarray = np.linspace(0.5, 1.2, 71)
    result: np.ndarray = np.empty((2, voltages.size))
    for index, block in enumerate(blocks):
        output: Var = next(var for var in block.algebraic_vars if var.name.startswith('EfdPu_'))
        equation: Expr = block.algebraic_eqs[block.algebraic_vars.index(output)]
        variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
        values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
        values[variables['RegulatorPu'].uid] = 2.0
        if index == 0:
            values[variables['VbPu'].uid] = 1.0
        else:
            values[variables['ExcST6B.xc'].uid] = 0.0
        for sample in range(voltages.size):
            if index == 1:
                values[variables['UsPu'].uid] = float(voltages[sample])
            else:
                pass
            result[index, sample] = -float(equation.eval_uid(values))
    assert np.allclose(result[0], 2.0)
    assert np.allclose(result[1], 2.0 * voltages)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(terminal_voltage=voltages, ieee_output=result[0],
                      non_ieee_output=result[1])).to_csv(destination / 'supply_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(voltages, result[0], label='ExcIEEEST6B, fixed Vb=1')
    axes.plot(voltages, result[1], label='ExcST6B, terminal multiplier enabled')
    axes.set(xlabel='Terminal voltage (pu)', ylabel='Prescribed regulator field output (pu)',
             title='CGMES ST6B output supply paths')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'supply_sweep.png', dpi=160)
    plt.close(figure)
    print('At terminal 0.8: IEEE output', result[0, 30], 'non-IEEE output', result[1, 30])


if __name__ == '__main__':
    main()
else:
    pass
