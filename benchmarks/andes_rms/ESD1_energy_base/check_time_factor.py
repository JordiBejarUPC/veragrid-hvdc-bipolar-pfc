"""Evaluate the ANDES ESD1 Tf factor against the built VeraGrid SOC equation."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.battery_energy_storage.esd1_rms_template import get_esd1_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare prescribed SOC rates at three initialized Tf values.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    block: Block = next(child for child in get_esd1_rms_template(VarFactory()).block.get_all_blocks()
                        if any(variable.name == 'Soc' for variable in child.state_vars))
    equation: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'Soc')
    variables: dict[str, Var] = dict((variable.name, variable) for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['ecap_h'].uid] = 100.0
    values[variables['eta_ch'].uid] = 0.9
    values[variables['eta_dis'].uid] = 0.9
    factors: np.ndarray = np.array([0.5, 1.0, 2.0])
    powers: np.ndarray = np.array([-10.0, 10.0])
    results: np.ndarray = np.empty((factors.size * powers.size, 5))
    for index, factor in enumerate(factors):
        system: Any = andes.load(str(root / 'andes_base_100mva.json'), default_config=True,
                                 setup=False, autogen_stale=False)
        system.config.mva = 100.0
        system.ESD1.Tf.v[0] = float(factor)
        andes.io.json.write(system, str(root / f'andes_tf_{factor:g}.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.ESD1
        assert np.isclose(model.pIG_y.t_const.v[0], factor)
        model.v.v[:] = 1.0
        for subindex, power in enumerate(powers):
            model.Ipout_y.v[:] = power / 100.0
            model.l_update_var(0.0)
            model.pIG_y.e[:] = 0.0
            model.f_update()
            andes_rate: float = float(model.pIG_y.e[0] / model.pIG_y.t_const.v[0])
            values[variables['P_esd1'].uid] = float(power / 100.0)
            vera_rate: float = float(equation.eval_uid(values))
            controlled_rate: float = 100.0 * vera_rate
            assert np.isclose(andes_rate, controlled_rate / factor, rtol=1e-12, atol=1e-15)
            results[index * powers.size + subindex, :] = [factor, power, andes_rate, vera_rate, controlled_rate]
    frame: pd.DataFrame = pd.DataFrame(results, columns=['andes_tf', 'power_mw', 'andes_soc_per_s',
                                                         'veragrid_soc_per_s', 'base_control_soc_per_s'])
    frame.to_csv(root / 'time_factor_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, power in enumerate(powers):
        selected: pd.DataFrame = frame[frame['power_mw'] == power]
        axes[index].plot(selected['andes_tf'], selected['andes_soc_per_s'], marker='o', label='ANDES')
        axes[index].plot(selected['andes_tf'], selected['base_control_soc_per_s'], linestyle='--',
                         label='VeraGrid with 100 MVA multiplier')
        axes[index].set(ylabel='SOC/s', title=f'Prescribed power {power:g} MW')
        axes[index].grid(True)
        axes[index].legend()
    axes[1].set_xlabel('ANDES Tf')
    figure.tight_layout()
    figure.savefig(root / 'time_factor_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
