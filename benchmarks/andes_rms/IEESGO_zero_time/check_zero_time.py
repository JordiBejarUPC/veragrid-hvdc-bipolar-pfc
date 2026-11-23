"""Check IEESGO zero-time construction and ANDES initialization."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.ieesgo import SteamGovernorParameters, build_ieesgo_template

# Select the local reference checkout used throughout this audit.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Compare structural zero-time cases at matching IEESGO settings.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    source: Path = root.parent / 'Kundur/kundur_ieee_no_shunt.json'
    t1: np.ndarray = np.array([0.0, 0.0, 0.01])
    t2: np.ndarray = np.array([0.0, 0.1, 0.1])
    andes_ok: np.ndarray = np.zeros(3, dtype=int)
    vera_ok: np.ndarray = np.zeros(3, dtype=int)
    f1_mass: np.ndarray = np.empty(3)
    f2_mass: np.ndarray = np.empty(3)
    messages: list[str] = list()
    for index in range(t1.size):
        # Save each reference input before setup converts its parameter bases.
        system: Any = andes.load(str(source), default_config=True, setup=False, autogen_stale=False)
        system.add('IEESGO', dict(idx='ig', syn=1, T1=float(t1[index]), T2=float(t2[index]),
                                  T3=0.2, T4=0.3, T5=1.0, T6=0.5, K1=20.0,
                                  K2=0.6, K3=0.5, PMIN=0.0, PMAX=2.0))
        andes.io.json.write(system, str(root / f'andes_case_{index}.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        andes_ok[index] = int(bool(system.TDS.test_ok))
        f1_mass[index] = float(system.IEESGO.F1_y.t_const.v[0])
        f2_mass[index] = float(system.IEESGO.F2_x.t_const.v[0])
        # Test construction itself; a rejected graph cannot be saved as a case.
        try:
            build_ieesgo_template(VarFactory(), parameters=SteamGovernorParameters(
                t1=float(t1[index]), t2=float(t2[index]), t3=0.2, t4=0.3,
                t5=1.0, t6=0.5, gain=20.0, reheat_fraction=0.6,
                low_pressure_fraction=0.5, power_min=0.0, power_max=2.0))
            vera_ok[index] = 1
            messages.append('constructed')
        except ValueError as error:
            messages.append(str(error))
    assert np.array_equal(andes_ok, np.ones(3, dtype=int))
    assert np.array_equal(vera_ok, np.array([1, 0, 1]))
    assert np.allclose(f1_mass, t1) and np.allclose(f2_mass, 0.2)
    pd.DataFrame(dict(t1_s=t1, t2_s=t2, andes_initialized=andes_ok,
                      veragrid_constructed=vera_ok, andes_f1_mass_s=f1_mass,
                      andes_f2_mass_s=f2_mass, veragrid_message=messages)).to_csv(
        root / 'zero_time_results.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(6, 3))
    positions: np.ndarray = np.arange(t1.size)
    axes.bar(positions - 0.18, andes_ok, 0.36, label='ANDES initialized')
    axes.bar(positions + 0.18, vera_ok, 0.36, label='VeraGrid constructed')
    axes.set_xticks(positions, ['T1=0, T2=0', 'T1=0, T2=0.1', 'T1=0.01, T2=0.1'])
    axes.set(ylim=(0, 1.25), ylabel='Success', title='IEESGO zero-time configurations')
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'zero_time_results.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
