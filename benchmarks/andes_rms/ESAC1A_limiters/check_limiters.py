"""Compare catalog ESAC1A limiter paths with initialized ANDES ESAC1A."""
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
    """Evaluate actual voltage-error and gated field equations at prescribed values.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('ESAC1A', dict(idx='audit_esac1a', syn=1, TE=1.0))
    andes.io.json.write(system, str(root / 'andes_esac1a.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESAC1A
    assert set(model.states) == {'LG_y', 'LL_x', 'LA_y', 'INT_y', 'WF_x'}
    block: Block = build_international_standard_template(InternationalStandardModel.ESAC1A, VarFactory()).block
    algebraics: dict[str, Expr] = dict((variable.name.removesuffix('_ESAC1A'), equation)
                                      for variable, equation in zip(block.algebraic_vars, block.algebraic_eqs))
    state_equations: dict[str, Expr] = dict((variable.name.removesuffix('_ESAC1A'), equation)
                                           for variable, equation in zip(block.state_vars, block.state_eqs))
    names: tuple[str, ...] = ('avr_sum1_y', 'MinimumGatePu', 'FieldForcingPu', 'avr_feedback1_y')
    equations: list[Expr] = list(algebraics[name] for name in names)
    equations.append(state_equations['avr_integrator_y'])
    variables: dict[str, Var] = dict((variable.name.removesuffix('_ESAC1A'), variable)
                                     for equation in equations for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    for name, value in (('avr_UsRefPu', 1.0), ('avr_firstOrder_y', 1.0), ('avr_sum1_k_4', 1.0),
                        ('avr_sum1_k_5', -1.0), ('avr_integrator_k', 1.0), ('avr_integrator_y', 1.0),
                        ('BridgeVRMAX', 5.0), ('BridgeVRMIN', -5.0)):
        values[variables[name].uid] = value
    model.vref.v[:] = 1.0
    model.LG_y.v[:] = 1.0
    model.Vs.v[:] = 0.0
    model.VFE.v[:] = 0.0
    model.vi.v[:] = 0.0
    model.UEL.v[:] = -1.0
    model.OEL.v[:] = 10.0
    values[variables['avr_UUelPu'].uid] = -1.0
    values[variables['avr_UOelPu'].uid] = 10.0
    requests: np.ndarray = np.linspace(-8.0, 8.0, 161)
    results: np.ndarray = np.empty((requests.size, 5))
    for index, request in enumerate(requests):
        model.LA_y.v[:] = request
        model.HVG.lt.check_var()
        model.b_update()
        model.LVG.lt.check_var()
        model.b_update()
        model.INT_y.e[:] = 0.0
        model.vi.e[:] = 0.0
        model.g_update()
        model.f_update()
        values[variables['avr_limitedFirstOrder_y'].uid] = float(request)
        values[variables['MinimumGatePu'].uid] = 0.0
        values[variables['MinimumGatePu'].uid] = -float(algebraics['MinimumGatePu'].eval_uid(values))
        values[variables['FieldForcingPu'].uid] = 0.0
        values[variables['FieldForcingPu'].uid] = -float(algebraics['FieldForcingPu'].eval_uid(values))
        values[variables['avr_feedback1_y'].uid] = 0.0
        values[variables['avr_feedback1_y'].uid] = -float(algebraics['avr_feedback1_y'].eval_uid(values))
        results[index, :] = [request, float(model.vi.e[0]), -float(algebraics['avr_sum1_y'].eval_uid(values)),
                             float(model.INT_y.e[0] / model.INT_y.t_const.v[0]),
                             float(state_equations['avr_integrator_y'].eval_uid(values))]
    assert np.allclose(results[:, 1], 9.0, atol=1e-12)
    assert np.allclose(results[:, 2], 0.0, atol=1e-12)
    assert np.allclose(results[:, 3], np.maximum(requests, -1.0), atol=1e-12)
    print('Field rates at -8 / 0 / 8:', results[[0, 80, -1], 3:5], flush=True)
    assert np.allclose(results[:, 4], np.minimum(results[:, 3], 5.0), atol=1e-12)
    pd.DataFrame(results, columns=['amplifier_request', 'andes_voltage_error', 'veragrid_voltage_error',
                                  'andes_field_rate', 'veragrid_field_rate']).to_csv(root / 'limiter_sweep.csv', index=False)
    pd.DataFrame(dict(andes_state=['LG_y', 'LL_x', 'LA_y', 'INT_y', 'WF_x'],
                      veragrid_state=['avr_firstOrder_y', 'avr_leadLag_x_scaled_1', 'avr_limitedFirstOrder_I_y',
                                      'avr_integrator_y', 'avr_derivative_x'],
                      qualification=['candidate; not dynamically checked'] * 5)).to_csv(root / 'state_mapping.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, label in enumerate(('Voltage error (pu)', 'Field rate (pu/s)')):
        axes[index].plot(requests, results[:, 1 + 2 * index], label='ANDES ESAC1A')
        axes[index].plot(requests, results[:, 2 + 2 * index], linestyle='--', label='VeraGrid catalog')
        axes[index].set_ylabel(label)
        axes[index].grid(True)
        axes[index].legend()
    axes[-1].set_xlabel('Amplifier output (pu)')
    figure.tight_layout()
    figure.savefig(root / 'limiter_sweep.png', dpi=160)
    plt.close(figure)
    print('Maximum voltage-error difference:', np.max(np.abs(results[:, 1] - results[:, 2])))
    print('Maximum field-rate difference:', np.max(np.abs(results[:, 3] - results[:, 4])))


if __name__ == '__main__':
    main()
else:
    pass
