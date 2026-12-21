"""Check ANDES WTARA1 and WTPTA1 initialization at nonzero initial pitch."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Use the source checkout audited in this report.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtara1_aerodynamic import Wtara1AerodynamicSettings, build_wtara1_aerodynamic_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep the initial pitch in the saved ANDES Type-3 wind case.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    angles: np.ndarray = np.array([0.0, 0.5, 1.0, 2.0, 5.0])
    pitch_residual: np.ndarray = np.empty_like(angles)
    power_residual: np.ndarray = np.empty_like(angles)
    initial_theta: np.ndarray = np.empty_like(angles)
    lag_output: np.ndarray = np.empty_like(angles)
    veragrid_correction: np.ndarray = np.empty_like(angles)
    success: np.ndarray = np.empty(angles.size, dtype=bool)
    for sample in range(angles.size):
        system: Any = andes.load(str(destination / 'ieee14_wt3.xlsx'), default_config=True,
                                 setup=False, autogen_stale=False)
        system.WTARA1.theta0.v[0] = float(angles[sample])
        assert bool(system.setup())
        assert bool(system.PFlow.run())
        system.TDS.init()
        model: Any = system.WTARA1
        pitch: Any = system.WTPTA1
        success[sample] = bool(system.TDS.test_ok)
        initial_theta[sample] = float(model.theta.v[0])
        lag_output[sample] = float(pitch.LG_y.v[0])
        pitch_residual[sample] = float(system.dae.g[model.theta.a[0]])
        power_residual[sample] = float(system.dae.g[model.Pmg.a[0]])
        settings: Wtara1AerodynamicSettings = Wtara1AerodynamicSettings(ka=1.0, theta0=float(angles[sample]))
        block: Block = build_wtara1_aerodynamic_template(VarFactory(), settings=settings).block
        output_index: int = next(i for i, var in enumerate(block.algebraic_vars)
                                 if var.name.startswith('MechanicalPowerPu_'))
        output_eq: Expr = block.algebraic_eqs[output_index]
        variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in output_eq.get_vars())
        values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
        values[variables['KA'].uid] = 1.0
        values[variables['THETA0'].uid] = float(angles[sample])
        values[variables['PitchAngleDeg'].uid] = float(angles[sample])
        veragrid_correction[sample] = -float(output_eq.eval_uid(values))
    assert bool(success[0]) and not np.any(success[1:])
    assert np.allclose(initial_theta, np.deg2rad(angles))
    assert np.allclose(lag_output, 0.0)
    assert np.allclose(pitch_residual, -angles)
    assert np.allclose(power_residual, -(initial_theta - angles) * initial_theta)
    assert np.allclose(veragrid_correction, 0.0)
    pd.DataFrame(dict(theta0_degrees=angles, andes_initialized_theta_rad=initial_theta,
                      andes_pitch_lag_output=lag_output, andes_pitch_residual=pitch_residual,
                      andes_power_residual=power_residual, veragrid_power_correction=veragrid_correction,
                      andes_initialization_test_ok=success)).to_csv(destination / 'initial_pitch_sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(angles, pitch_residual, marker='o')
    axes[0].set(ylabel='ANDES pitch equation residual')
    axes[1].plot(angles, power_residual, marker='o', label='ANDES initial Pm residual')
    axes[1].plot(angles, veragrid_correction, marker='o', label='VeraGrid initial power correction')
    axes[1].set(xlabel='Initial pitch parameter (degrees)', ylabel='Power residual / correction (pu)')
    axes[1].legend()
    for axis in axes:
        axis.grid(True)
    figure.suptitle('WTARA1 / WTPTA1: nonzero initial pitch')
    figure.tight_layout()
    figure.savefig(destination / 'initial_pitch_sweep.png', dpi=160)
    plt.close(figure)
    print('ANDES initialization checks:', success, 'pitch residuals:', pitch_residual,
          'power residuals:', power_residual)


if __name__ == '__main__':
    main()
else:
    pass
