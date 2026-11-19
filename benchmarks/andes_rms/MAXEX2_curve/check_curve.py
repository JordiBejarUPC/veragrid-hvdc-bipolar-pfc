"""Compare built MAXEX2 and CGMES OverexcLimX1 exposure-time curves."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.maxex2 import build_maxex2_template
from VeraGridEngine.Templates.Rms.excitation_limiters.overexc_lim_x1 import build_overexc_lim_x1_template, OverexcLimX1Parameters
from VeraGridEngine.Utils.procedural_logic import TimeDelayLogic
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the actual built delay expressions for matched curve points.

    :return: None.
    """
    plt.switch_backend('Agg')
    maxex: Block = build_maxex2_template(VarFactory()).block
    x1: Block = build_overexc_lim_x1_template(
        VarFactory(), parameters=OverexcLimX1Parameters(
            efdrated=1.0, efd1=1.1, t1=60.0, efd2=1.2, t2=30.0,
            efd3=1.5, t3=15.0, efddes=1.0, kmx=0.2, vlow=0.5,
        ),
    ).block
    timer: TimeDelayLogic = next(logic for logic in maxex.procedural_logic if isinstance(logic, TimeDelayLogic))
    delay: Expr = timer.delay_expr
    curve: Expr = next(equation for equation in x1.algebraic_eqs
                       if any(variable.name.startswith('TripTimeSec_') for variable in equation.get_vars()))
    first: dict[str, Var] = dict((v.name.rsplit('_MAXEX2', 1)[0], v) for v in delay.get_vars())
    second: dict[str, Var] = dict((v.name.rsplit('_OverexcLimX1', 1)[0], v) for v in curve.get_vars())
    first_values: dict[int, float] = dict((v.uid, 0.0) for v in first.values())
    second_values: dict[int, float] = dict((v.uid, 0.0) for v in second.values())
    first_settings: dict[str, float] = dict([
        ('RatedMeasurement', 1.0), ('Level1PuRated', 1.1), ('Level2PuRated', 1.2),
        ('Level3PuRated', 1.5), ('Time1Sec', 60.0), ('Time2Sec', 30.0), ('Time3Sec', 15.0),
    ])
    second_settings: dict[str, float] = dict([
        ('OverexcLimX1.efdrated', 1.0), ('OverexcLimX1.efd1', 1.1), ('OverexcLimX1.efd2', 1.2),
        ('OverexcLimX1.efd3', 1.5), ('OverexcLimX1.t1', 60.0),
        ('OverexcLimX1.t2', 30.0), ('OverexcLimX1.t3', 15.0),
    ])
    for name, value in first_settings.items():
        if name in first:
            first_values[first[name].uid] = value
        else:
            pass
    for name, value in second_settings.items():
        second_values[second[name].uid] = value
    levels: np.ndarray = np.linspace(1.1, 2.0, 181)
    maxex_delay: np.ndarray = np.empty_like(levels)
    x1_curve: np.ndarray = np.empty_like(levels)
    for index in range(levels.size):
        first_values[first['ExcitationMeasurementPu'].uid] = float(levels[index])
        second_values[second['EfdPu'].uid] = float(levels[index])
        maxex_delay[index] = float(delay.eval_uid(first_values))
        x1_curve[index] = -float(curve.eval_uid(second_values))
    assert np.allclose(maxex_delay[levels <= 1.5], x1_curve[levels <= 1.5])
    assert np.isclose(maxex_delay[-1], 0.0) and np.isclose(x1_curve[-1], 15.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(measurement_pu_rated=levels, maxex2_delay_s=maxex_delay,
                      x1_reported_time_s=x1_curve)).to_csv(destination / 'curve_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(levels, maxex_delay, label='MAXEX2 timer delay')
    axes.plot(levels, x1_curve, linestyle='--', label='OverexcLimX1 reported curve')
    axes.axvline(1.5, color='black', linestyle=':', label='Third curve point')
    axes.set(xlabel='Field measurement (pu rated)', ylabel='Time (s)',
             title='Matched inverse-time points; distinct high-range behavior')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'curve_sweep.png', dpi=160)
    plt.close(figure)
    print('At measurement 2.0:', maxex_delay[-1], x1_curve[-1])


if __name__ == '__main__':
    main()
else:
    pass
