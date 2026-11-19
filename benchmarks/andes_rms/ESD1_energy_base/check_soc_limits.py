"""Compare actual ANDES current bounds and VeraGrid SOC power availability."""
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
    """Sweep SOC for a restricted, unit-voltage capability comparison.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'andes_esd1_case.json'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESD1
    model.SOCmin.v[:] = 0.1
    model.SOCmax.v[:] = 0.9
    model.ialim.v[:] = 1.0
    assert float(model.SWPQ.s1[0]) == 1.0
    root: Block = get_esd1_rms_template(VarFactory()).block
    block: Block = next(item for item in root.get_all_blocks() if any(v.name == 'P_dis_av' for v in item.algebraic_vars))
    equations: list[Expr] = list(block.algebraic_eqs[5:7])
    variables: dict[str, Var] = dict()
    for equation in equations:
        for variable in equation.get_vars():
            variables[variable.name] = variable
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['soc_min'].uid] = 0.1
    values[variables['soc_max'].uid] = 0.9
    values[variables['soc_db'].uid] = 0.1
    values[variables['p_dis_max'].uid] = 1.0
    values[variables['p_ch_max'].uid] = 1.0
    samples: np.ndarray = np.linspace(0.0, 1.0, 201)
    result: np.ndarray = np.empty((4, samples.size))
    for index, soc in enumerate(samples):
        model.pIG_y.v[:] = soc
        model.l_update_var(0.0)
        model.Ipmax.v[:] = 0.0
        model.Ipmin.v[:] = 0.0
        model.Ipmax.e[:] = 0.0
        model.Ipmin.e[:] = 0.0
        model.g_update()
        result[0, index] = float(model.Ipmax.e[0])
        result[1, index] = float(model.Ipmin.e[0])
        values[variables['Soc'].uid] = float(soc)
        result[2, index] = -float(equations[0].eval_uid(values))
        result[3, index] = float(equations[1].eval_uid(values))
    assert np.isclose(result[0, 30], 1.0) and np.isclose(result[2, 30], 0.5)
    assert np.isclose(result[1, 170], -1.0) and np.isclose(result[3, 170], -0.5)
    pd.DataFrame(dict(soc=samples, andes_upper_current=result[0], andes_lower_current=result[1],
                      veragrid_discharge_power=result[2], veragrid_negative_charge_power=result[3])).to_csv(
        destination / 'soc_limit_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(samples, result[0], label='ANDES upper current')
    axes.plot(samples, result[1], label='ANDES lower current')
    axes.plot(samples, result[2], linestyle='--', label='VeraGrid available discharge power')
    axes.plot(samples, result[3], linestyle='--', label='VeraGrid negative charge power')
    axes.set(xlabel='State of charge', ylabel='Capability (pu at 1 pu voltage)', title='ESD1 SOC capability paths')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'soc_limit_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
