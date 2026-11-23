"""Compare the built HYGOV gate derivative with the ANDES source equations."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.hygov import NonlinearHydroGovernorParameters, build_hygov_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep reset time at a fixed filtered error and zero filter derivative.

    :return: None.
    """
    plt.switch_backend('Agg')
    parameters: NonlinearHydroGovernorParameters = NonlinearHydroGovernorParameters(velocity=1.0)
    block: Block = build_hygov_template(VarFactory(), parameters=parameters).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('DesiredGatePu_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    settings: dict[str, float] = dict([
        ('GatePu', 0.5), ('DesiredGatePu', 0.5), ('FilterOutputPu', 0.1),
        ('Rperm', 0.05), ('Rtemp', 0.3), ('Tf', 0.05), ('PRefPu', 0.125),
        ('Velm', 1.0), ('Gmax', 1.0), ('Gmin', 0.0),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    reset_times: np.ndarray = np.linspace(0.5, 10.0, 200)
    veragrid: np.ndarray = np.empty_like(reset_times)
    # At this prescribed point the filter derivative is zero, avoiding a
    # feedback-loop ambiguity in comparing the two desired-gate derivatives.
    for sample in range(reset_times.size):
        values[variables['Tr'].uid] = float(reset_times[sample])
        veragrid[sample] = float(derivative.eval_uid(values))
    andes: np.ndarray = np.full_like(reset_times, 0.1)
    assert np.allclose(veragrid, 0.1 / (0.3 * reset_times))
    assert np.isclose(veragrid[0], 2.0 / 3.0)
    assert np.isclose(andes[0], 0.1)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(reset_time_s=reset_times, veragrid_gate_rate=veragrid,
                      andes_source_gate_rate=andes)).to_csv(
        destination / 'reset_time_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(reset_times, veragrid, label='VeraGrid built desired-gate derivative')
    axes.plot(reset_times, andes, label='ANDES source expression (analytical)')
    axes.set(xlabel='Reset time Tr (s)', ylabel='Desired-gate derivative (pu/s)',
             title='HYGOV reset-time sensitivity at fixed filtered error')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'reset_time_sweep.png', dpi=160)
    plt.close(figure)
    print('Tr=0.5: VeraGrid', veragrid[0], 'ANDES source expression', andes[0])


if __name__ == '__main__':
    main()
else:
    pass
