"""Evaluate active-current headroom in three generated renewable assemblies."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.solar_pv_generation.pvcurrentsourcebnoplantcontrol import build_pvcurrentsourcebnoplantcontrol_template
from VeraGridEngine.Templates.Rms.wind_generation.wt4acurrentsource import build_wt4acurrentsource_template
from VeraGridEngine.Templates.Rms.battery_energy_storage.besscbcurrentsourcenoplantcontrol import build_besscbcurrentsourcenoplantcontrol_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Var


def main() -> None:
    """Sweep the reactive signal in actual active-current-limit residuals.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, ...] = (
        build_pvcurrentsourcebnoplantcontrol_template(VarFactory()).block,
        build_wt4acurrentsource_template(VarFactory()).block,
        build_besscbcurrentsourcenoplantcontrol_template(VarFactory()).block,
    )
    reactive: np.ndarray = np.linspace(0.0, 0.99, 100)
    results: np.ndarray = np.empty((reactive.size, len(blocks)))
    for index, block in enumerate(blocks):
        equation: Expr = next(e for e in block.algebraic_eqs
                              if isinstance(e, BinOp) and isinstance(e.left, Var)
                              and '.ipMaxPu_' in e.left.name)
        variables: dict[str, Var] = dict((v.name.rsplit('_', 1)[0], v) for v in equation.get_vars())
        values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
        for name, variable in variables.items():
            if name.endswith('.IMaxPu') or name.endswith('.IpmaxFromUPu.y[1]'):
                values[variable.uid] = 1.0
            elif name.endswith('.vDipFrzEndTime'):
                values[variable.uid] = -1.0
            elif name.endswith('.SOCMinPu'):
                values[variable.uid] = 0.2
            elif name.endswith('.limiter4.y'):
                values[variable.uid] = 0.5
            else:
                pass
        q_input: Var = next(v for name, v in variables.items()
                            if name.endswith('.firstOrder2.y') or name.endswith('.iqCmdPu'))
        for sample in range(reactive.size):
            values[q_input.uid] = float(reactive[sample])
            results[sample, index] = -float(equation.eval_uid(values))
    assert np.allclose(results, np.sqrt(1.0 - reactive[:, None] ** 2))
    assert np.allclose(results[60], 0.8)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(reactive_signal=reactive, pv_active_cap=results[:, 0], wind_active_cap=results[:, 1],
                      battery_active_cap=results[:, 2])).to_csv(destination / 'headroom_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(reactive, results[:, 0], label='PV filtered reactive signal')
    axes.plot(reactive, results[:, 1], linestyle='--', label='Wind reactive command')
    axes.plot(reactive, results[:, 2], linestyle=':', label='Battery reactive command')
    axes.set(xlabel='Prescribed reactive signal (pu)', ylabel='Active-current ceiling (pu)',
             title='Generated renewable active-current headroom with Imax = 1')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'headroom_sweep.png', dpi=160)
    plt.close(figure)
    print('At reactive signal 0.6:', results[60].tolist())


if __name__ == '__main__':
    main()
else:
    pass
