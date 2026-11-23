"""Compare catalog EXAC2 initial settings with actual ANDES initialization."""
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
    """Compare initialized amplifier, reference and field residual across KH values.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    block: Block = build_international_standard_template(InternationalStandardModel.EXAC2, VarFactory()).block
    parameters: dict[str, Var] = dict((variable.name.removesuffix('_EXAC2'), variable)
                                     for variable in block.event_dict)
    amplifier: Expr = block.event_dict[parameters['Amplifier0Pu']]
    reference: Expr = block.event_dict[parameters['avr_UsRef0Pu']]
    variables: dict[str, Var] = dict((variable.name.removesuffix('_EXAC2'), variable)
                                     for equation in (amplifier, reference) for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    gains: np.ndarray = np.asarray([0.2, 1.0, 2.0, 3.0])
    rows: list[dict[str, float | bool]] = list()
    for index, gain in enumerate(gains):
        system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                                 default_config=True, setup=False, autogen_stale=False)
        system.add('EXAC2', dict(idx='audit_exac2', syn=1, KL=2.0, KH=float(gain), KB=10.0,
                                 VLR=5.0, VAMAX=100.0, VAMIN=-100.0, VRMAX=100.0, VRMIN=-100.0))
        andes.io.json.write(system, str(root / f'andes_kh_{index}.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        model: Any = system.EXAC2
        assert set(model.states) == {'LG_y', 'LL_x', 'LA_y', 'INT_y', 'WF_x'}
        for name, value in (('avr_Vr0Pu', float(model.VFE.v[0])), ('KH', float(gain)), ('KB', 10.0),
                            ('avr_Us0Pu', float(model.v.v[0])), ('avr_Ka', float(model.KA.v[0]))):
            values[variables[name].uid] = value
        vera_amplifier: float = float(amplifier.eval_uid(values))
        values[variables['Amplifier0Pu'].uid] = vera_amplifier
        vera_reference: float = float(reference.eval_uid(values))
        rows.append(dict(KH=float(gain), KL=2.0, andes_initialized=bool(system.TDS.test_ok),
                         andes_field_feedback=float(model.VFE.v[0]), andes_amplifier=float(model.LA_y.v[0]),
                         veragrid_initial_amplifier=vera_amplifier, andes_vref=float(model.vref.v[0]),
                         veragrid_initial_vref=vera_reference, andes_field_residual=float(model.INT_y.e[0])))
        if index == 2:
            # Evaluate the actual strict-comparison initializer immediately around equality.
            threshold: float = float(model.VFE.v[0] / model.KL.v[0] / model.KB.v[0] + model.VFE.v[0])
            samples: np.ndarray = threshold + np.asarray([-1e-6, 0.0, 1e-6])
            initialized_reference: np.ndarray = np.empty(3)
            for sample_index, sample in enumerate(samples):
                model.VLR.v[:] = sample
                initialized_reference[sample_index] = float(model.calls.ia['VLRx'](*model.ia_args['VLRx'])[0])
            pd.DataFrame(dict(input_vlr=samples, threshold=threshold, andes_initialized_vlrx=initialized_reference)).to_csv(
                root / 'vlrx_boundary.csv', index=False)
            assert np.isclose(initialized_reference[0], threshold)
            assert initialized_reference[1] == 0.0
            assert np.isclose(initialized_reference[2], samples[2])
        else:
            pass
    boundary_rows: list[dict[str, float | bool]] = list()
    for sample_index, sample in enumerate(samples):
        boundary: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                                   default_config=True, setup=False, autogen_stale=False)
        boundary.add('EXAC2', dict(idx='boundary', syn=1, KL=2.0, KH=2.0, KB=10.0, VLR=float(sample),
                                   VAMAX=100.0, VAMIN=-100.0, VRMAX=100.0, VRMIN=-100.0))
        andes.io.json.write(boundary, str(root / f'andes_vlr_boundary_{sample_index}.json'), overwrite=True)
        assert bool(boundary.setup()) and bool(boundary.PFlow.run())
        boundary.TDS.init()
        boundary_rows.append(dict(vlr=float(sample), initialized=bool(boundary.TDS.test_ok),
                                  vlrx=float(boundary.EXAC2.VLRx.v[0]),
                                  field_residual=float(boundary.EXAC2.INT_y.e[0])))
    boundary_frame: pd.DataFrame = pd.DataFrame(boundary_rows)
    boundary_frame.to_csv(root / 'vlrx_connected_initialization.csv', index=False)
    assert boundary_frame['initialized'].tolist() == [True, False, True]
    assert boundary_frame.loc[1, 'vlrx'] == 0.0
    frame: pd.DataFrame = pd.DataFrame(rows)
    frame.to_csv(root / 'initialization_sweep.csv', index=False)
    assert frame['andes_initialized'].tolist() == [False, False, True, False]
    assert abs(frame.loc[2, 'andes_field_residual']) < 1e-8
    assert np.isclose(frame.loc[2, 'andes_amplifier'], frame.loc[2, 'veragrid_initial_amplifier'], atol=1e-8)
    assert np.allclose(frame['andes_amplifier'], frame['andes_amplifier'].iloc[0], atol=1e-8)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(gains, frame['andes_amplifier'], marker='o', label='ANDES initialized')
    axes[0].plot(gains, frame['veragrid_initial_amplifier'], marker='x', label='VeraGrid expression')
    axes[0].set_ylabel('Initial amplifier (pu)')
    axes[0].legend()
    axes[1].plot(gains, frame['andes_field_residual'], marker='o')
    axes[1].axhline(0.0, color='black', linewidth=0.7)
    axes[1].set(xlabel='KH', ylabel='ANDES field residual')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(root / 'initialization_sweep.png', dpi=160)
    plt.close(figure)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot((samples - threshold) * 1e6, boundary_frame['vlrx'], marker='o')
    axes.set(xlabel='VLR − threshold (micro-pu)', ylabel='Initialized VLRx (pu)',
             title='ANDES EXAC2 initialization at the strict-comparison boundary')
    axes.grid(True)
    figure.tight_layout()
    figure.savefig(root / 'vlrx_boundary.png', dpi=160)
    plt.close(figure)
    print(frame.to_string(index=False))


if __name__ == '__main__':
    main()
else:
    pass
