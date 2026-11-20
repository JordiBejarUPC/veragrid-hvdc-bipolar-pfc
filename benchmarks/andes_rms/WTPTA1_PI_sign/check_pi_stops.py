"""Compare the actual WTPTA1 PI directional stops in both implementations."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtpta1_pitch import Wtpta1PitchSettings, build_wtpta1_pitch_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Check both PI derivatives at limits and in the interior.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'),
                             default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.WTPTA1
    model.Kiw.v[:] = 1.0
    model.Kic.v[:] = 1.0
    model.Kcc.v[:] = 1.0
    model.Pref.v[:] = 0.5
    model.wt.v[:] = 1.0
    model.wref.v[:] = 1.0
    settings: Wtpta1PitchSettings = Wtpta1PitchSettings(kiw=1.0, kic=1.0, kcc=1.0)
    block: Block = build_wtpta1_pitch_template(VarFactory(), settings=settings).block
    speed_index: int = next(i for i, var in enumerate(block.state_vars)
                            if var.name.startswith('PitchControlIntegral_'))
    power_index: int = next(i for i, var in enumerate(block.state_vars)
                            if var.name.startswith('PitchCompIntegral_'))
    speed_eq: Expr = block.state_eqs[speed_index]
    power_eq: Expr = block.state_eqs[power_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for group in (speed_eq.get_vars(), power_eq.get_vars()) for var in group)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    settings_by_name: dict[str, float] = dict([
        ('KIW', 1.0), ('KIC', 1.0), ('KCC', 1.0), ('PlantPrefPu', 0.5),
        ('TurbineSpeedPu', 1.0), ('SpeedReferencePu', 1.0), ('TETAMIN', 0.0), ('TETAMAX', 30.0),
    ])
    for name, value in settings_by_name.items():
        values[variables[name].uid] = value
    states: np.ndarray = np.array([0.0, 5.0, 30.0])
    errors: np.ndarray = np.array([-0.2, 0.0, 0.2])
    rows: list[dict[str, float]] = list()
    for state in states:
        for error in errors:
            model.Pord.v[:] = 0.5 + error
            model.PIw_xi.v[:] = state
            model.PIc_xi.v[:] = state
            model.PIw_xi.e[:] = 0.0
            model.PIc_xi.e[:] = 0.0
            model.f_update()
            model.l_check_eq()
            values[variables['PordPu'].uid] = float(0.5 + error)
            values[variables['PitchControlIntegral'].uid] = float(state)
            values[variables['PitchCompIntegral'].uid] = float(state)
            andes_speed: float = float(model.PIw_xi.e[0])
            andes_power: float = float(model.PIc_xi.e[0])
            grid_speed: float = float(speed_eq.eval_uid(values))
            grid_power: float = float(power_eq.eval_uid(values))
            assert np.isclose(andes_speed, grid_speed)
            assert np.isclose(andes_power, grid_power)
            rows.append(dict(integral_state=float(state), error=float(error), andes_speed=andes_speed,
                             veragrid_speed=grid_speed, andes_power=andes_power, veragrid_power=grid_power))
    frame: pd.DataFrame = pd.DataFrame(rows)
    expected: np.ndarray = np.array([0.0, 0.0, 0.2, -0.2, 0.0, 0.2, -0.2, 0.0, 0.0])
    assert np.allclose(frame['andes_speed'], expected)
    assert np.allclose(frame['andes_power'], expected)
    frame.to_csv(destination / 'pi_stop_comparison.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    for state in states:
        subset: pd.DataFrame = frame.loc[frame['integral_state'] == state]
        axes.plot(subset['error'], subset['andes_speed'], marker='o', label=f'State {state:g}: both engines')
    axes.set(xlabel='Power error Pord − Pref', ylabel='PI integral derivative',
             title='WTPTA1 integrator directional stops')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'pi_stop_comparison.png', dpi=160)
    plt.close(figure)
    print('Matched both PI derivatives for', len(frame), 'limit and recovery cases.')


if __name__ == '__main__':
    main()
else:
    pass
