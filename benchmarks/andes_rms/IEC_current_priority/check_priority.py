"""Examine the built IEC current limiter under reactive-priority fault operation."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.wind_cont_curr_lim_iec import build_wind_cont_curr_lim_i_e_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate actual residuals and save a hypothetical capped-command comparison.

    :return: None.
    """
    plt.switch_backend('Agg')
    # Pick fixed curves and voltage so that the independent reactive limit is 0.5 pu.
    block: Block = build_wind_cont_curr_lim_i_e_c_template(
        VarFactory(), imax=1.0, imaxdip=1.0, kpqu=1.0, mqpri=True,
        upqumax=2.0, ipmax_curve=((0.0, 1.0), (2.0, 1.0)),
        iqmax_curve=((0.0, 0.5), (2.0, 0.5)),
    ).block
    active: Expr = next(equation for equation in block.algebraic_eqs
                        if any(variable.name.startswith('IpMaxPu_') for variable in equation.get_vars()))
    reactive: Expr = next(equation for equation in block.algebraic_eqs
                          if any(variable.name.startswith('IqMaxPu_') for variable in equation.get_vars())
                          and any(variable.name.startswith('IpCmdPu_') for variable in equation.get_vars()))
    variables: dict[str, Var] = dict()
    for equation in (active, reactive):
        for variable in equation.get_vars():
            variables[variable.name.rsplit('_WindContCurrLimIEC', 1)[0]] = variable
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict([
        ('FUVRTPu', 1.0), ('UwtPu', 1.0), ('FilteredUwtPu', 1.0),
        ('WindContCurrLimIEC.imax', 1.0), ('WindContCurrLimIEC.imaxdip', 1.0),
        ('WindContCurrLimIEC.mdfslim', 1.0), ('WindContCurrLimIEC.mqpri', 1.0),
        ('WindContCurrLimIEC.kpqu', 1.0), ('WindContCurrLimIEC.upqumax', 2.0),
        ('WindContCurrLimIEC.ipmax_voltage_1', 2.0), ('WindContCurrLimIEC.iqmax_voltage_1', 2.0),
        ('WindContCurrLimIEC.ipmax_limit_0', 1.0), ('WindContCurrLimIEC.ipmax_limit_1', 1.0),
        ('WindContCurrLimIEC.iqmax_limit_0', 0.5), ('WindContCurrLimIEC.iqmax_limit_1', 0.5),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    # The residual has output minus expression; output is fixed to zero for evaluation.
    requests: np.ndarray = np.linspace(0.0, 1.0, 201)
    active_limit: np.ndarray = np.empty_like(requests)
    reactive_limit: np.ndarray = np.empty_like(requests)
    for index in range(requests.size):
        values[variables['IqCmdPu'].uid] = float(requests[index])
        active_limit[index] = -float(active.eval_uid(values))
        reactive_limit[index] = -float(reactive.eval_uid(values))
    alternative: np.ndarray = np.sqrt(1.0 - np.minimum(requests, reactive_limit) ** 2)
    assert np.allclose(reactive_limit, 0.5)
    assert np.allclose(active_limit, np.sqrt(1.0 - requests ** 2))
    assert np.isclose(active_limit[-1], 0.0) and np.isclose(alternative[-1], np.sqrt(0.75))
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(reactive_command_pu=requests, actual_active_limit_pu=active_limit,
                      actual_reactive_limit_pu=reactive_limit,
                      capped_command_circle_pu=alternative)).to_csv(
        destination / 'current_priority_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(requests, active_limit, label='Built IEC active-current ceiling')
    axes.plot(requests, alternative, label='Circle using capped reactive command', linestyle='--')
    axes.axhline(0.5, color='grey', label='Built IEC reactive-current ceiling')
    axes.set(xlabel='Reactive current command (pu)', ylabel='Current ceiling (pu)',
             title='IEC limiter with reactive priority and 1 pu fault current limit')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'current_priority_sweep.png', dpi=160)
    plt.close(figure)
    print('At IqCmd=1: active limit', active_limit[-1], 'reactive limit', reactive_limit[-1],
          'capped-command circle', alternative[-1])


if __name__ == '__main__':
    main()
else:
    pass
