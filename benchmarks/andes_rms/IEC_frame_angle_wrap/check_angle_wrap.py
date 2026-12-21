"""Evaluate the built IEC frame-angle filter at the atan2 branch cut."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.wind_ref_frame_rot_iec import build_wind_ref_frame_rot_i_e_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the filter derivative and save its branch-cut sweep.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_wind_ref_frame_rot_i_e_c_template(
        VarFactory(), tpll=1.0, upll1=0.8, upll2=0.4,
    ).block
    derivative: Expr = block.state_eqs[0]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['WindRefFrameRotIEC.tpll'].uid] = 1.0
    values[variables['WindRefFrameRotIEC.upll2'].uid] = 0.4
    values[variables['VoltageAngleFilterState'].uid] = 3.13
    angles: np.ndarray = np.linspace(3.10, 3.18, 401)
    active: np.ndarray = np.empty_like(angles)
    frozen: np.ndarray = np.empty_like(angles)
    # Feed physical voltage angles through the model's own sin/cos and atan2.
    for sample in range(angles.size):
        values[variables['Va'].uid] = float(angles[sample])
        values[variables['Vm'].uid] = 1.0
        active[sample] = float(derivative.eval_uid(values))
        values[variables['Vm'].uid] = 0.2
        frozen[sample] = float(derivative.eval_uid(values))
    wrapped: np.ndarray = np.arctan2(np.sin(angles - 3.13), np.cos(angles - 3.13))
    assert np.max(np.abs(frozen)) == 0.0
    assert np.min(active) < -6.2
    assert np.max(np.abs(wrapped)) < 0.06
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(physical_voltage_angle_rad=angles, built_rate_rad_s=active,
                      frozen_rate_rad_s=frozen, wrapped_reference_rad_s=wrapped)).to_csv(
        destination / 'angle_wrap_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(angles, active, label='Built filter derivative, voltage 1 pu')
    axes.plot(angles, wrapped, label='Analytical shortest-angle reference')
    axes.plot(angles, frozen, label='Built derivative, voltage 0.2 pu')
    axes.axvline(np.pi, color='black', linewidth=0.7, linestyle='--')
    axes.set(xlabel='Physical voltage angle (rad)', ylabel='Filter derivative (rad/s)',
             title='IEC wind frame filter: branch cut and low-voltage freeze')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'angle_wrap_sweep.png', dpi=160)
    plt.close(figure)
    print('Minimum active derivative:', np.min(active), 'maximum frozen magnitude:', np.max(np.abs(frozen)))


if __name__ == '__main__':
    main()
else:
    pass
