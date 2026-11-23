"""Evaluate the IEESGO controller state-coordinate mapping."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.ieesgo import SteamGovernorParameters, build_ieesgo_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

# Use the audited local checkout and the saved ANDES case.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Compare derivatives after applying the state transformation.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root / 'andes_case_2.json'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.IEESGO
    settings: SteamGovernorParameters = SteamGovernorParameters(t1=0.01, t2=0.1, t3=0.2)
    block: Block = build_ieesgo_template(VarFactory(), parameters=settings).block
    state_eqs: dict[str, Expr] = dict((var.name.split('_')[0], eq)
                                      for var, eq in zip(block.state_vars, block.state_eqs))
    algebraic_eqs: dict[str, Expr] = dict((var.name.split('_')[0], eq)
                                          for var, eq in zip(block.algebraic_vars, block.algebraic_eqs))
    expressions: list[Expr] = [state_eqs['SpeedCompensatedPuState'],
                               state_eqs['GovernorCorrectionPu'],
                               algebraic_eqs['SpeedCompensatedPu']]
    variables: dict[str, Var] = dict((var.name.split('_')[0], var)
                                    for expr in expressions for var in expr.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for name, number in [('T1', 0.01), ('T2', 0.1), ('T3', 0.2), ('K1', 20.0)]:
        values[variables[name].uid] = number
    samples: np.ndarray = np.linspace(-0.2, 0.2, 101)
    results: np.ndarray = np.empty((samples.size, 7))
    for index in range(samples.size):
        # z and x are prescribed internal states, and the speed input is common.
        x: float = float(samples[index])
        z: float = 0.03 - 0.4 * x
        deviation: float = 0.005 + 0.01 * x
        correction: float = 0.5 * (x + z)
        model.omega.v[:] = 1.0 + deviation
        model.F1_y.v[:] = x
        model.F2_x.v[:] = z
        model.F2_y.v[:] = correction
        model.F1_y.e[:] = 0.0
        model.F2_x.e[:] = 0.0
        model.F2_y.e[:] = 0.0
        model.f_update()
        model.g_update()
        x_rate: float = float(model.F1_y.e[0] / model.F1_y.t_const.v[0])
        z_rate: float = float(model.F2_x.e[0] / model.F2_x.t_const.v[0])
        assert abs(float(model.F2_y.e[0])) < 1e-12
        values[variables['SpeedCompensatedPuState'].uid] = x
        values[variables['ControlledSpeedDeviationPu'].uid] = deviation
        values[variables['GovernorCorrectionPu'].uid] = correction
        # Its algebraic residual is signal minus expression; signal is zero here.
        values[variables['SpeedCompensatedPu'].uid] = 0.0
        compensated: float = -float(algebraic_eqs['SpeedCompensatedPu'].eval_uid(values))
        values[variables['SpeedCompensatedPu'].uid] = compensated
        vera_x_rate: float = float(state_eqs['SpeedCompensatedPuState'].eval_uid(values))
        vera_c_rate: float = float(state_eqs['GovernorCorrectionPu'].eval_uid(values))
        results[index, :] = [x, z, correction, x_rate, vera_x_rate,
                             0.5 * (x_rate + z_rate), vera_c_rate]
    assert np.allclose(results[:, 3], results[:, 4], atol=1e-11)
    assert np.allclose(results[:, 5], results[:, 6], atol=1e-11)
    pd.DataFrame(results, columns=['andes_f1', 'andes_f2_x', 'mapped_correction',
                                  'andes_f1_rate', 'veragrid_f1_rate',
                                  'andes_mapped_correction_rate', 'veragrid_correction_rate']).to_csv(
        root / 'state_mapping_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(results[:, 0], results[:, 5], label='ANDES transformed derivative')
    axes.plot(results[:, 0], results[:, 6], linestyle='--', label='VeraGrid correction derivative')
    axes.set(xlabel='ANDES F1_y and VeraGrid speed-filter state (pu)',
             ylabel='Correction derivative (pu/s)', title='IEESGO transformed controller states')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'state_mapping_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
