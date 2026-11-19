"""Compare actual WTPTA1 PI state derivatives at prescribed inputs."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Use the audited ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtpta1_pitch import Wtpta1PitchSettings, build_wtpta1_pitch_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both PI integrator rates with inactive state limits.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent.parent
    case: Path = root / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.WTPTA1
    model.Kiw.v[:] = 1.0
    model.Kic.v[:] = 1.0
    model.Kcc.v[:] = 0.5
    model.Pref.v[:] = 0.5
    model.wt.v[:] = 1.02
    model.wref.v[:] = 1.0
    model.PIw_xi.v[:] = 5.0
    model.PIc_xi.v[:] = 5.0
    settings: Wtpta1PitchSettings = Wtpta1PitchSettings(kiw=1.0, kic=1.0, kcc=0.5)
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
        ('KIW', 1.0), ('KIC', 1.0), ('KCC', 0.5), ('PlantPrefPu', 0.5),
        ('TurbineSpeedPu', 1.02), ('SpeedReferencePu', 1.0), ('TETAMIN', 0.0),
        ('TETAMAX', 30.0), ('PitchControlIntegral', 5.0), ('PitchCompIntegral', 5.0),
    ])
    for name, value in settings_by_name.items():
        values[variables[name].uid] = value
    errors: np.ndarray = np.linspace(-0.4, 0.4, 81)
    andes_speed: np.ndarray = np.empty_like(errors)
    andes_power: np.ndarray = np.empty_like(errors)
    veragrid_speed: np.ndarray = np.empty_like(errors)
    veragrid_power: np.ndarray = np.empty_like(errors)
    for sample in range(errors.size):
        model.Pord.v[:] = 0.5 + errors[sample]
        model.PIw_xi.e[:] = 0.0
        model.PIc_xi.e[:] = 0.0
        model.f_update()
        model.l_check_eq()
        assert float(model.PIw_aw.zi[0]) == 1.0
        assert float(model.PIc_aw.zi[0]) == 1.0
        andes_speed[sample] = float(model.PIw_xi.e[0])
        andes_power[sample] = float(model.PIc_xi.e[0])
        values[variables['PordPu'].uid] = float(0.5 + errors[sample])
        veragrid_speed[sample] = float(speed_eq.eval_uid(values))
        veragrid_power[sample] = float(power_eq.eval_uid(values))
    assert np.allclose(andes_speed, veragrid_speed)
    assert np.allclose(andes_power, veragrid_power)
    assert np.allclose(andes_speed, 0.02 + 0.5 * errors)
    assert np.allclose(andes_power, errors)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(power_error=errors, andes_speed_integral_rate=andes_speed,
                      veragrid_speed_integral_rate=veragrid_speed,
                      andes_power_integral_rate=andes_power,
                      veragrid_power_integral_rate=veragrid_power)).to_csv(
        destination / 'pi_rate_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(errors, andes_speed, label='ANDES speed PI')
    axes.plot(errors, veragrid_speed, linestyle='--', label='VeraGrid speed PI')
    axes.plot(errors, andes_power, label='ANDES power PI')
    axes.plot(errors, veragrid_power, linestyle='--', label='VeraGrid power PI')
    axes.set(xlabel='Pord − Pref (pu)', ylabel='Integrator derivative',
             title='WTPTA1 PI rates, inactive limits')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'pi_rate_sweep.png', dpi=160)
    plt.close(figure)
    print('Maximum PI derivative difference:', max(np.max(np.abs(andes_speed - veragrid_speed)),
                                                    np.max(np.abs(andes_power - veragrid_power))))


if __name__ == '__main__':
    main()
else:
    pass
