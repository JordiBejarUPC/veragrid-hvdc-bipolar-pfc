"""Evaluate the built ESD1 SOC derivative under explicit system-base mapping."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.battery_energy_storage.esd1_rms_template import get_esd1_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep system base at fixed physical charge and discharge power.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Block = get_esd1_rms_template(VarFactory()).block
    block: Block = next(b for b in root.get_all_blocks() if any(v.name == 'Soc' for v in b.state_vars))
    derivative: Expr = next(e for v, e in zip(block.state_vars, block.state_eqs) if v.name == 'Soc')
    variables: dict[str, Var] = dict((v.name, v) for v in derivative.get_vars())
    assert set(variables) == {'P_esd1', 'ecap_h', 'eta_ch', 'eta_dis'}
    values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
    values[variables['ecap_h'].uid] = 100.0
    values[variables['eta_ch'].uid] = 0.9
    values[variables['eta_dis'].uid] = 0.9
    bases: np.ndarray = np.linspace(25.0, 200.0, 176)
    discharge: np.ndarray = np.empty_like(bases)
    charge: np.ndarray = np.empty_like(bases)
    for index in range(bases.size):
        values[variables['P_esd1'].uid] = 50.0 / float(bases[index])
        discharge[index] = float(derivative.eval_uid(values))
        values[variables['P_esd1'].uid] = -50.0 / float(bases[index])
        charge[index] = float(derivative.eval_uid(values))
    # ANDES ESD1 uses sys_mva/En and an additional Tf divisor; choose Tf=1 s here.
    andes_discharge: np.ndarray = np.full_like(bases, -50.0 / (0.9 * 3600.0 * 100.0))
    andes_charge: np.ndarray = np.full_like(bases, 50.0 * 0.9 / (3600.0 * 100.0))
    assert np.allclose(discharge * bases, andes_discharge)
    assert np.allclose(charge * bases, andes_charge)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(system_base_mva=bases, veragrid_discharge_rate=discharge,
                      andes_form_discharge_rate=andes_discharge, veragrid_charge_rate=charge,
                      andes_form_charge_rate=andes_charge)).to_csv(destination / 'soc_base_sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(bases, discharge, label='Built VeraGrid SOC derivative')
    axes[0].plot(bases, andes_discharge, linestyle='--', label='ANDES-form derivative, Tf=1')
    axes[0].set_ylabel('Discharge SOC/s')
    axes[0].legend()
    axes[1].plot(bases, charge, label='Built VeraGrid SOC derivative')
    axes[1].plot(bases, andes_charge, linestyle='--', label='ANDES-form derivative, Tf=1')
    axes[1].set(xlabel='System base (MVA)', ylabel='Charge SOC/s')
    axes[1].legend()
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'soc_base_sweep.png', dpi=160)
    plt.close(figure)
    print('At 100 MVA: discharge', discharge[75], andes_discharge[75], 'charge', charge[75], andes_charge[75])


if __name__ == '__main__':
    main()
else:
    pass
