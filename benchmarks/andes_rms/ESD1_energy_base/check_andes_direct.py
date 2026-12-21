"""Compare actual ANDES and VeraGrid ESD1 SOC state equations."""
from pathlib import Path
import sys
from typing import Any

# Load the audited checkout rather than an installed ANDES version.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.battery_energy_storage.esd1_rms_template import get_esd1_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep matched prescribed power with 100 MVA base and 100 MWh energy.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    source: Path = destination.parent / 'DERA1_priority_negative_command/ieee14_pvd1.json'
    system: Any = andes.load(str(source), default_config=True, setup=False, autogen_stale=False)
    # Keep the original static source and replace its active dynamic model by ESD1.
    system.PVD1.u.v[:] = [0] * system.PVD1.n
    system.add('ESD1', dict(idx='audit', bus=4, gen=6, Sn=100, En=100,
                            EtaC=0.9, EtaD=0.9, Tf=1, pqflag=1))
    andes.io.json.write(system, str(destination / 'andes_esd1_case.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    assert float(system.config.mva) == 100.0
    model: Any = system.ESD1
    root: Block = get_esd1_rms_template(VarFactory()).block
    block: Block = next(item for item in root.get_all_blocks() if any(var.name == 'Soc' for var in item.state_vars))
    derivative: Expr = next(eq for var, eq in zip(block.state_vars, block.state_eqs) if var.name == 'Soc')
    variables: dict[str, Var] = dict((variable.name, variable) for variable in derivative.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['ecap_h'].uid] = 100.0
    values[variables['eta_ch'].uid] = 0.9
    values[variables['eta_dis'].uid] = 0.9
    model.v.v[:] = 1.0
    powers: np.ndarray = np.linspace(-50.0, 50.0, 101)
    andes_rate: np.ndarray = np.empty_like(powers)
    veragrid_rate: np.ndarray = np.empty_like(powers)
    for index, power in enumerate(powers):
        model.Ipout_y.v[:] = power / 100.0
        model.l_update_var(0.0)
        model.pIG_y.e[:] = 0.0
        model.f_update()
        andes_rate[index] = float(model.pIG_y.e[0] / model.Tf.v[0])
        values[variables['P_esd1'].uid] = float(power / 100.0)
        veragrid_rate[index] = float(derivative.eval_uid(values))
    assert np.allclose(andes_rate, 100.0 * veragrid_rate, atol=1e-14, rtol=0.0)
    pd.DataFrame(dict(power_mw=powers, andes_soc_per_s=andes_rate,
                      veragrid_soc_per_s=veragrid_rate)).to_csv(destination / 'direct_soc_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(powers, andes_rate, label='ANDES ESD1')
    axes.plot(powers, veragrid_rate, label='VeraGrid ESD1')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Prescribed discharge power (MW)', ylabel='SOC derivative (1/s)',
             title='ESD1 SOC derivative at matched power and energy')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'direct_soc_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
