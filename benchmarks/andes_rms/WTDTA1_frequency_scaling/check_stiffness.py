"""Compare actual WTDTA1 shaft-stiffness and torque-rate equations."""
from pathlib import Path
import sys
from typing import Any

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtdta1_drive_train import (
    Wtdta1DriveTrainSettings, build_wtdta1_drive_train_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate stiffness under equal and angular-frequency-mapped inputs.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.WTDTA1
    model.H.v[:] = 4.0
    model.Ht2.v[:] = 4.8
    model.Hg2.v[:] = 3.2
    model.s1_y.v[:] = 1.01
    model.s2_y.v[:] = 1.0
    settings: Wtdta1DriveTrainSettings = Wtdta1DriveTrainSettings(h=4.0, htfrac=0.6, freq1=1.0,
                                                                 nominal_frequency_hz=50.0)
    block: Block = build_wtdta1_drive_train_template(VarFactory(), settings=settings).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('GeneratorSpeedPu_'))
    equation: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['GeneratorSpeedPu'].uid] = 1.0
    values[variables['TurbineSpeedPu'].uid] = 1.01
    frequencies: np.ndarray = np.linspace(0.2, 2.0, 91)
    result: np.ndarray = np.empty((4, frequencies.size))
    for sample, frequency in enumerate(frequencies):
        values[variables['FREQ1'].uid] = float(frequency)
        values[variables['ShaftTwistAngle'].uid] = 0.0
        baseline: float = float(equation.eval_uid(values))
        values[variables['ShaftTwistAngle'].uid] = 1.0
        stiffness: float = (float(equation.eval_uid(values)) - baseline) * 3.2 * 2.0 * np.pi * 50.0
        result[0, sample] = stiffness
        for column, multiplier in ((1, 1.0), (2, 2.0 * np.pi)):
            model.Freq1.v[:] = frequency * multiplier
            model.Kshaft.v[:] = model.calls.s['Kshaft'](*model.s_args['Kshaft'])
            model.s3_y.e[:] = 0.0
            model.f_update()
            result[column, sample] = float(model.s3_y.e[0] / 0.01)
        result[3, sample] = result[0, sample] / result[1, sample]
    assert np.allclose(result[3], (2.0 * np.pi) ** 2)
    assert np.allclose(result[0], result[2])
    pd.DataFrame(dict(freq1_hz=frequencies, veragrid_stiffness=result[0],
                      andes_equal_parameter=result[1], andes_angular_mapping=result[2],
                      equal_parameter_ratio=result[3])).to_csv(destination / 'stiffness_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(frequencies, result[0], label='VeraGrid')
    axes.plot(frequencies, result[1], label='ANDES, equal numerical Freq1')
    axes.plot(frequencies, result[2], linestyle='--', label='ANDES, Freq1 = 2π × VeraGrid')
    axes.set(xlabel='VeraGrid Freq1 (Hz)', ylabel='Shaft stiffness', title='WTDTA1 shaft-frequency mapping')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'stiffness_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
