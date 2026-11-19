"""Compare built IEEEST input-filter behavior when A4 is zero."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES source checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.ieeest import IeeestParameters, build_ieeest_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the prescribed upstream step and save the filter comparison.

    :return: None.
    """
    plt.switch_backend('Agg')
    case: Path = Path(__file__).resolve().parent / 'kundur_ieeest.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    system.IEEEST.A3.v[0] = 1.0
    system.IEEEST.A4.v[0] = 0.0
    system.IEEEST.A5.v[0] = 0.0
    system.IEEEST.A6.v[0] = 0.0
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.IEEEST
    model.F1_y.v[:] = 1.0
    model.F2_y.v[:] = 0.0
    model.F2_y.e[:] = 0.0
    model.g_update()
    residual_at_zero: float = float(model.F2_y.e[0])
    model.F2_y.v[:] = 1.0
    model.F2_y.e[:] = 0.0
    model.g_update()
    residual_at_one: float = float(model.F2_y.e[0])
    assert float(model.F2_LT.z1[0]) == 1.0
    assert np.isclose(residual_at_zero, -1.0)
    assert np.isclose(residual_at_one, 0.0)
    parameters: IeeestParameters = IeeestParameters(filter_coefficients=(0.0, 0.0, 1.0, 0.0, 0.0, 0.0))
    block: Block = build_ieeest_template(VarFactory(), parameters=parameters).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('FilterState0_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['A3'].uid] = 1.0
    values[variables['SignalPu'].uid] = 1.0
    times: np.ndarray = np.linspace(0.0, 3.0, 3001)
    veragrid: np.ndarray = np.zeros_like(times)
    # Forward Euler integrates the actual built state derivative at 1 ms.
    for sample in range(1, times.size):
        values[variables['FilterState0'].uid] = float(veragrid[sample - 1])
        veragrid[sample] = veragrid[sample - 1] + 0.001 * float(derivative.eval_uid(values))
    analytical: np.ndarray = 1.0 - np.exp(-times)
    assert np.max(np.abs(veragrid - analytical)) < 0.0002
    andes_values: np.ndarray = np.ones_like(times)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(time_s=times, veragrid_filter=veragrid, andes_filter=andes_values,
                      first_order_analytical=analytical)).to_csv(destination / 'filter_step.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(times, veragrid, label='VeraGrid built filter, Euler integration')
    axes.plot(times, andes_values, label='ANDES F2 algebraic constraint')
    axes.set(xlabel='Time after prescribed step (s)', ylabel='Filter output (pu)',
             title='IEEEST A3=1, A4=A5=A6=0: input-filter response')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'filter_step.png', dpi=160)
    plt.close(figure)
    print('ANDES F2 residuals at output 0 and 1:', residual_at_zero, residual_at_one,
          'VeraGrid output at 1 s:', veragrid[1000])


if __name__ == '__main__':
    main()
else:
    pass
