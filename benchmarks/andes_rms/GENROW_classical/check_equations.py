"""Compare built GENROW2 and GENROW3 with initialized ANDES GENCLS."""
from pathlib import Path
import shutil
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrow2_rms_template import get_genrow2_rms_template
from VeraGridEngine.Templates.Rms.synchronous_machines.genrow3_rms_template import get_genrow3_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Check operating-point residuals and both prescribed swing derivatives.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    source: Path = root.parent / 'Kundur/kundur_ieee_no_shunt.json'
    shutil.copyfile(source, root / 'andes_kundur.json')
    system: Any = andes.load(str(root / 'andes_kundur.json'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.GENCLS
    assert set(model.states) == {'delta', 'omega'}
    blocks: list[Block] = [get_genrow2_rms_template(VarFactory()).block,
                           get_genrow3_rms_template(VarFactory()).block]
    mappings: dict[str, str] = dict(delta='delta', omega='omega', v_d='vd', v_q='vq',
                                    i_d='Id', i_q='Iq', psid='psid', psiq='psiq',
                                    te='te', tm='tm', P_g='Pe', Q_g='Qe')
    residual_rows: list[dict[str, float | str | int]] = list()
    init_rows: list[dict[str, float | str]] = list()
    rates: np.ndarray = np.empty((101, 7))
    speeds: np.ndarray = np.linspace(0.99, 1.01, 101)
    for block_index, block in enumerate(blocks):
        equations: list[Expr] = list(block.algebraic_eqs)
        equations.extend(block.state_eqs)
        variables: dict[str, Var] = dict((variable.name, variable) for equation in equations
                                         for variable in equation.get_vars())
        values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
        for local_name, andes_name in mappings.items():
            values[variables[local_name].uid] = float(model.__dict__[andes_name].v[0])
        parameters: dict[str, float] = dict(Vm=float(model.v.v[0]), Va=float(model.a.v[0]),
                                           R1=float(model.ra.v[0]), X1=float(model.xd1.v[0]),
                                           frequ=float(system.config.freq), M=float(model.M.v[0]),
                                           D=float(model.D.v[0]), omega_ref=1.0, Kp=0.0, Ki=0.0,
                                           vf=float(model.vf.v[0]), tm0=float(model.tm.v[0]),
                                           et=float(model.delta.v[0]) / (2.0 * np.pi * float(system.config.freq)))
        for name, value in parameters.items():
            values[variables[name].uid] = value
        for index, equation in enumerate(block.algebraic_eqs):
            residual_rows.append(dict(model='GENROW2' if block_index == 0 else 'GENROW3',
                                      equation=index, residual=float(equation.eval_uid(values))))
        for variable, equation in block.init_eqs.items():
            initial_value: float = float(np.real(equation.eval_uid(values)))
            init_rows.append(dict(model='GENROW2' if block_index == 0 else 'GENROW3',
                                  variable=variable.name, andes_value=values[variable.uid],
                                  template_initial=initial_value, difference=initial_value - values[variable.uid]))
        for index, speed in enumerate(speeds):
            values[variables['omega'].uid] = float(speed)
            model.omega.v[0] = speed
            model.delta.e[:] = 0.0
            model.omega.e[:] = 0.0
            model.f_update()
            rates[index, 0] = speed
            rates[index, 1] = float(model.delta.e[0])
            rates[index, 2] = float(model.omega.e[0] / model.M.v[0])
            rates[index, 3 + 2 * block_index] = float(block.state_eqs[0].eval_uid(values))
            rates[index, 4 + 2 * block_index] = float(block.state_eqs[1].eval_uid(values))
        model.omega.v[0] = 1.0
    residuals: pd.DataFrame = pd.DataFrame(residual_rows)
    residuals.to_csv(root / 'operating_point_residuals.csv', index=False)
    initial: pd.DataFrame = pd.DataFrame(init_rows)
    initial.to_csv(root / 'initial_values.csv', index=False)
    pd.DataFrame(dict(andes_state=['delta', 'omega'], genrow2_state=['delta', 'omega'],
                      genrow3_state=['delta', 'omega'])).to_csv(root / 'state_mapping.csv', index=False)
    pd.DataFrame(rates, columns=['omega', 'andes_delta_rate', 'andes_omega_rate',
                                'genrow2_delta_rate', 'genrow2_omega_rate',
                                'genrow3_delta_rate', 'genrow3_omega_rate']).to_csv(root / 'state_rates.csv', index=False)
    assert np.max(np.abs(residuals['residual'])) < 1e-8
    assert np.max(np.abs(initial['difference'])) < 1e-8
    assert np.allclose(rates[:, 1:3], rates[:, 3:5], rtol=0.0, atol=1e-12)
    assert np.allclose(rates[:, 1:3], rates[:, 5:7], rtol=0.0, atol=1e-12)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, label in enumerate(('Rotor-angle rate', 'Speed rate')):
        axes[index].plot(speeds, rates[:, 1 + index], label='ANDES GENCLS')
        axes[index].plot(speeds, rates[:, 3 + index], linestyle='--', label='GENROW2')
        axes[index].plot(speeds, rates[:, 5 + index], linestyle=':', label='GENROW3')
        axes[index].set_ylabel(label)
        axes[index].grid(True)
        axes[index].legend()
    axes[-1].set_xlabel('Rotor speed (pu)')
    figure.tight_layout()
    figure.savefig(root / 'state_rates.png', dpi=160)
    plt.close(figure)
    print('Maximum operating-point residual:', float(np.max(np.abs(residuals['residual']))))
    print('Maximum state derivative error:', float(np.max(np.abs(rates[:, 1:3] - rates[:, 3:5]))))


if __name__ == '__main__':
    main()
else:
    pass
