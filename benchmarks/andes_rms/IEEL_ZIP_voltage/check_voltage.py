"""Compare the IEEL voltage characteristic with an initialized ANDES ZIP."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.ieel import build_ieel_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Evaluate both built models at common prescribed positive voltages.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('ZIP', dict(idx='audit_zip', pq=system.PQ.idx.v[0],
                           kpp=20.0, kpi=30.0, kpz=50.0, kqp=40.0, kqi=45.0, kqz=15.0))
    andes.io.json.write(system, str(root / 'andes_ieel_zip.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ZIP
    voltage0: float = float(model.v0.v[0])
    power0: float = float(model.p0.v[0])
    reactive0: float = float(model.q0.v[0])
    block: Block = build_ieel_template(VarFactory()).block
    equations: list[Expr] = list(block.algebraic_eqs)
    variables: dict[str, Var] = dict((variable.name.removesuffix('_IEEL'), variable)
                                     for equation in equations for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    # IEEL uses absolute voltage, so absorb ANDES's solved voltage into its coefficients.
    parameters: dict[str, float] = dict(P0Pu=power0, Q0Pu=reactive0, FPu=1.0, Pf=0.0,
                                        a1=0.5 / voltage0 ** 2, a2=0.3 / voltage0, a3=0.2,
                                        a4=0.15 / voltage0 ** 2, a5=0.45 / voltage0, a6=0.4,
                                        a7=0.0, a8=0.0, N1=2.0, N2=1.0, N3=0.0,
                                        N4=2.0, N5=1.0, N6=0.0)
    for name, value in parameters.items():
        values[variables[name].uid] = value
    voltages: np.ndarray = voltage0 * np.linspace(0.7, 1.2, 151)
    result: np.ndarray = np.empty((voltages.size, 4))
    for index, voltage in enumerate(voltages):
        model.v.v[:] = voltage
        model.a.e[:] = 0.0
        model.v.e[:] = 0.0
        model.g_update()
        result[index, 0] = float(model.a.e[0])
        result[index, 1] = float(model.v.e[0])
        values[variables['VPu'].uid] = float(voltage)
        result[index, 2] = -float(equations[0].eval_uid(values))
        result[index, 3] = -float(equations[1].eval_uid(values))
    assert np.allclose(result[:, :2], result[:, 2:], atol=1e-12, rtol=0.0)
    pd.DataFrame(dict(voltage=voltages, andes_p=result[:, 0], andes_q=result[:, 1],
                      veragrid_p=result[:, 2], veragrid_q=result[:, 3])).to_csv(root / 'voltage_sweep.csv', index=False)
    pd.DataFrame(dict(parameter=list(parameters.keys()), value=list(parameters.values()))).to_csv(
        root / 'veragrid_parameters.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, label in enumerate(('Active power (pu)', 'Reactive power (pu)')):
        axes[index].plot(voltages, result[:, index], label='ANDES ZIP')
        axes[index].plot(voltages, result[:, index + 2], linestyle='--', label='VeraGrid IEEL')
        axes[index].set_ylabel(label)
        axes[index].grid(True)
        axes[index].legend()
    axes[-1].set_xlabel('Terminal voltage (pu)')
    figure.tight_layout()
    figure.savefig(root / 'voltage_sweep.png', dpi=160)
    plt.close(figure)
    print('Solved voltage:', voltage0, 'P0:', power0, 'Q0:', reactive0)
    print('Maximum P/Q errors:', np.max(np.abs(result[:, :2] - result[:, 2:]), axis=0))


if __name__ == '__main__':
    main()
else:
    pass
