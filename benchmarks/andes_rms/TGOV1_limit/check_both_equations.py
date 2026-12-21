"""Evaluate real VeraGrid and local ANDES TGOV1 valve equations."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.tgov1 import build_tgov1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare prescribed interior valve-position derivatives.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parents[3]
    system: Any = andes.load(str(root / 'benchmarks/andes_rms/Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('TGOV1', dict(idx='tg', syn=1, R=0.05, T1=0.1, T2=0.2, T3=10,
                             VMAX=1.0, VMIN=0.0))
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.TGOV1
    # Prescribe a common system base after ANDES has converted the case data.
    model.VMAX.v[:] = 1.0
    model.VMIN.v[:] = 0.0
    model.T1.v[:] = 0.1
    model.pd.v[:] = 2.0
    block: Block = build_tgov1_template(VarFactory()).block
    variables: dict[str, Var] = dict((var.name, var) for var in
                                    block.state_vars + block.algebraic_vars + block.in_vars + list(block.event_dict))
    values: dict[int, float] = dict((var.uid, float(const.value)) for var, const in block.event_dict.items())
    values[variables['OmegaPu_TGOV1'].uid] = 1.0
    values[variables['SpeedErrorPu_TGOV1'].uid] = 0.0
    values[variables['PRefPu_TGOV1'].uid] = 2.0
    values[variables['Vmax_TGOV1'].uid] = 1.0
    values[variables['T1_TGOV1'].uid] = 0.1
    values[variables['ValveCommandPu_TGOV1'].uid] = 0.0
    command_eq: Expr = next(eq for eq in block.algebraic_eqs
                            if variables['ValveCommandPu_TGOV1'] in eq.get_vars())
    command: float = -float(command_eq.eval_uid(values))
    values[variables['ValveCommandPu_TGOV1'].uid] = command
    positions: np.ndarray = np.linspace(0.1, 0.9, 81)
    veragrid: np.ndarray = np.empty_like(positions)
    andes_rates: np.ndarray = np.empty_like(positions)
    for sample in range(positions.size):
        model.LAG_y.v[:] = positions[sample]
        model.l_update_var(0.0)
        model.LAG_y.e[:] = 0.0
        model.f_update()
        assert float(model.LAG_lim.zi[0]) == 1.0
        andes_rates[sample] = float(model.LAG_y.e[0] / model.LAG_y.t_const.v[0])
        values[variables['ValvePu_TGOV1'].uid] = float(positions[sample])
        veragrid[sample] = float(block.state_eqs[0].eval_uid(values))
    assert np.isclose(command, 1.0)
    assert np.allclose(andes_rates - veragrid, 10.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(valve_position_pu=positions, veragrid_valve_rate=veragrid,
                      andes_valve_rate=andes_rates)).to_csv(destination / 'both_equations_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(positions, veragrid, label='VeraGrid built state equation')
    axes.plot(positions, andes_rates, label='ANDES initialized model equation')
    axes.set(xlabel='Interior valve position (pu)', ylabel='Valve derivative (pu/s)',
             title='TGOV1 over-limit command: actual equation evaluation')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'both_equations_sweep.png', dpi=160)
    plt.close(figure)
    print('At valve position 0.5:', veragrid[40], andes_rates[40])


if __name__ == '__main__':
    main()
else:
    pass
