"""Compare catalog EXAC1 voltage sensing and error against ANDES."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms import build_international_standard_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.enumerations import InternationalStandardModel

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Evaluate error and transducer rates with a fixed filter state.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('EXAC1', dict(idx='ex', syn=1, TR=0.2))
    andes.io.json.write(system, str(root / 'andes_catalog_exac1.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.EXAC1
    assert np.isclose(model.TR.v[0], 0.2)
    block: Block = build_international_standard_template(InternationalStandardModel.EXAC1, VarFactory()).block
    assert len(block.algebraic_vars) == len(block.algebraic_eqs) == 18
    assert len(block.state_vars) == 5 and len(block.in_vars) == 6
    error_eq: Expr = next(eq for variable, eq in zip(block.algebraic_vars, block.algebraic_eqs)
                          if variable.name == 'avr_sum1_y_EXAC1')
    sensor_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs)
                           if variable.name == 'avr_firstOrder_y_EXAC1')
    variables: dict[str, Var] = dict((variable.name.removesuffix('_EXAC1'), variable)
                                     for equation in (error_eq, sensor_eq) for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['avr_UsRefPu'].uid] = 1.0
    values[variables['avr_firstOrder_y'].uid] = 1.0
    values[variables['avr_firstOrder_k'].uid] = 1.0
    values[variables['avr_firstOrder_T'].uid] = 0.2
    values[variables['avr_sum1_k_4'].uid] = 1.0
    values[variables['avr_sum1_k_5'].uid] = -1.0
    model.vref.v[:] = 1.0
    model.WF_y.v[:] = 0.0
    model.LG_y.v[:] = 1.0
    voltages: np.ndarray = np.linspace(0.8, 1.2, 81)
    results: np.ndarray = np.empty((voltages.size, 5))
    for index, voltage in enumerate(voltages):
        model.v.v[:] = voltage
        model.vi.v[:] = 0.0
        model.vi.e[:] = 0.0
        model.LG_y.e[:] = 0.0
        model.g_update()
        model.f_update()
        andes_error: float = float(model.vi.e[0])
        andes_sensor_rate: float = float(model.LG_y.e[0] / model.LG_y.t_const.v[0])
        values[variables['avr_UsPu'].uid] = float(voltage)
        vera_error: float = -float(error_eq.eval_uid(values))
        vera_sensor_rate: float = float(sensor_eq.eval_uid(values))
        results[index, :] = [voltage, andes_error, vera_error, andes_sensor_rate, vera_sensor_rate]
    assert np.allclose(results[:, 1], 1.0 - voltages, atol=1e-12)
    assert np.allclose(results[:, 2], 0.0, atol=1e-12)
    assert np.allclose(results[:, 3], results[:, 4], atol=1e-12)
    pd.DataFrame(results, columns=['terminal_voltage', 'andes_voltage_error', 'veragrid_voltage_error',
                                  'andes_sensor_rate', 'veragrid_sensor_rate']).to_csv(
        root / 'catalog_voltage_input_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(voltages, results[:, 1], label='ANDES error')
    axes[0].plot(voltages, results[:, 2], linestyle='--', label='VeraGrid error')
    axes[1].plot(voltages, results[:, 3], label='ANDES sensor derivative')
    axes[1].plot(voltages, results[:, 4], linestyle='--', label='VeraGrid sensor derivative')
    axes[0].set(ylabel='Voltage error (pu)', title='EXAC1 with sensor state fixed at 1 pu')
    axes[1].set(xlabel='Terminal voltage (pu)', ylabel='Sensor derivative (pu/s)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / 'catalog_voltage_input_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
