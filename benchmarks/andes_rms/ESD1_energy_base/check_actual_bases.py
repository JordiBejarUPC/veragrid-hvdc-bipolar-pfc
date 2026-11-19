"""Compare actual ESD1 SOC equations at multiple system bases."""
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
    """Evaluate initialized ANDES and built VeraGrid SOC derivatives.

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
    bases: np.ndarray = np.array([25.0, 50.0, 100.0, 200.0])
    powers: np.ndarray = np.array([-10.0, 10.0])
    results: np.ndarray = np.empty((bases.size * powers.size, 4))
    for index, base in enumerate(bases):
        # A minimal case avoids unrelated dynamic models with base-sensitive limits.
        system: Any = andes.System(default_config=True)
        system.config.mva = float(base)
        system.add('Bus', dict(idx=1, Vn=110))
        system.add('Bus', dict(idx=2, Vn=110))
        system.add('Slack', dict(idx='s', bus=1, Vn=110, v0=1))
        system.add('PV', dict(idx='g', bus=2, Vn=110, v0=1, p0=0.1))
        system.add('Line', dict(idx='l', bus1=1, bus2=2, r=0.01, x=0.1))
        system.add('ESD1', dict(idx='e', bus=2, gen='g', Sn=100, En=100,
                                EtaC=0.9, EtaD=0.9, Tf=1, pqflag=1))
        andes.io.json.write(system, str(root / f'andes_base_{int(base)}mva.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.ESD1
        assert np.isclose(model.get_inputs()['sys_mva'], base)
        assert np.isclose(model.En.v[0], 100.0) and np.isclose(model.Tf.v[0], 1.0)
        model.v.v[:] = 1.0
        for subindex, power in enumerate(powers):
            # Both equations receive the same physical power in system-base pu.
            model.Ipout_y.v[:] = power / base
            model.l_update_var(0.0)
            model.pIG_y.e[:] = 0.0
            model.f_update()
            andes_rate: float = float(model.pIG_y.e[0] / model.Tf.v[0])
            values[variables['P_esd1'].uid] = float(power / base)
            vera_rate: float = float(equation.eval_uid(values))
            assert np.isclose(andes_rate, base * vera_rate, rtol=1e-12, atol=1e-15)
            results[index * powers.size + subindex, :] = [base, power, andes_rate, vera_rate]
    frame: pd.DataFrame = pd.DataFrame(results, columns=['system_base_mva', 'power_mw',
                                                         'andes_soc_per_s', 'veragrid_soc_per_s'])
    frame.to_csv(root / 'actual_base_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, power in enumerate(powers):
        selected: pd.DataFrame = frame[frame['power_mw'] == power]
        axes[index].plot(selected['system_base_mva'], selected['andes_soc_per_s'], label='ANDES actual equation')
        axes[index].plot(selected['system_base_mva'], selected['veragrid_soc_per_s'], linestyle='--',
                         label='VeraGrid built equation')
        axes[index].set(ylabel='SOC/s', title=f'Prescribed power {power:g} MW')
        axes[index].grid(True)
        axes[index].legend()
    axes[1].set_xlabel('System base (MVA)')
    figure.tight_layout()
    figure.savefig(root / 'actual_base_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
