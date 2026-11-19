"""Evaluate GovCT2's actual speed-error residual for each droop selection."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.IO.cim.cgmes.dynamics.schema import DroopSignalFeedbackKind
from VeraGridEngine.Templates.Rms.governors.gov_c_t2 import GovCT2Parameters, build_gov_c_t2_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate actual residuals and save the sweep and figure.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    samples: np.ndarray = np.linspace(0.2, 0.8, 61)
    results: dict[str, np.ndarray] = dict()
    selectors: tuple[DroopSignalFeedbackKind, ...] = (
        DroopSignalFeedbackKind.electricalPower,
        DroopSignalFeedbackKind.fuelValveStroke,
        DroopSignalFeedbackKind.governorOutput,
    )
    for selector in selectors:
        block: Block = build_gov_c_t2_template(
            VarFactory(), parameters=GovCT2Parameters(rselect=selector),
        ).block
        equation: Expr = next(
            item for item in block.algebraic_eqs
            if any(variable.name.startswith('SpeedErrorPu_') for variable in item.get_vars())
            and any(variable.name.startswith('OmegaPu_') for variable in item.get_vars())
        )
        variables: dict[str, Var] = dict((variable.name.split('_')[0], variable)
                                          for variable in equation.get_vars())
        values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
        values[variables['OmegaPu'].uid] = 1.0
        values[variables['PRefPu'].uid] = 0.025
        output: np.ndarray = np.empty_like(samples)
        for index in range(samples.size):
            if selector == DroopSignalFeedbackKind.electricalPower:
                values[variables['PeMeasuredPu'].uid] = float(samples[index])
            else:
                pass
            output[index] = -float(equation.eval_uid(values))
        results[selector.name] = output
    expected: np.ndarray = 0.025 - 0.05 * samples
    assert np.allclose(results['electricalPower'], expected)
    assert np.allclose(results['fuelValveStroke'], 0.0)
    assert np.allclose(results['governorOutput'], 0.0)
    frame: pd.DataFrame = pd.DataFrame(dict(signal_pu=samples,
        electrical_power=results['electricalPower'], valve_selection=results['fuelValveStroke'],
        governor_selection=results['governorOutput'], hypothetical_live_feedback=expected))
    frame.to_csv(destination / 'droop_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(samples, results['electricalPower'], label='Electrical feedback: actual')
    axes.plot(samples, results['fuelValveStroke'], label='Valve feedback: actual')
    axes.plot(samples, results['governorOutput'], linestyle='--', label='Governor feedback: actual')
    axes.plot(samples, expected, linestyle=':', label='Hypothetical live feedback')
    axes.set(xlabel='Selected signal value (pu)', ylabel='Speed error (pu)',
             title='GovCT2 symbolic speed-error equations')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'droop_sweep.png', dpi=160)
    plt.close(figure)
    print('At signal 0.8: electrical =', results['electricalPower'][-1],
          'valve =', results['fuelValveStroke'][-1],
          'governor =', results['governorOutput'][-1])


if __name__ == '__main__':
    main()
else:
    pass
