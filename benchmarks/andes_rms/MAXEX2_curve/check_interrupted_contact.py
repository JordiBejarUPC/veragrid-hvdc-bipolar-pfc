"""Replay an interrupted overload through the built MAXEX2 delay logic."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.maxex2 import build_maxex2_template, Maxex2Parameters
from VeraGridEngine.Utils.procedural_logic import ProceduralExpressionMode, TimeDelayLogic
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var


class FunctionalRuntimeProblem:
    """Minimal variable mapping for interpreted procedural evaluation."""

    __slots__ = ('sys_block', 'glob_time', 'uid2idx_vars', 'uid2idx_event_params', 'uid2idx_params')

    def __init__(self, block: Block, clock: Var) -> None:
        """Bind block inputs and event symbols to small runtime arrays.

        :param block: Built MAXEX2 block.
        :param clock: Time variable.
        """
        self.sys_block: Block = block
        self.glob_time: Var = clock
        self.uid2idx_vars: dict[int, int] = dict((v.uid, i) for i, v in enumerate(block.in_vars))
        self.uid2idx_event_params: dict[int, int] = dict((v.uid, i) for i, v in enumerate(block.event_dict))
        self.uid2idx_params: dict[int, int] = dict()

    def get_variable_parameter_number(self) -> int:
        """Return the count of mutable runtime parameters.

        :return: Event parameter count.
        """
        return len(self.uid2idx_event_params)

    def get_parameters_values(self) -> list[Const]:
        """Return the empty constant-parameter array.

        :return: No separate constants.
        """
        return list()


def main() -> None:
    """Run the real history-delay logic alongside a sustained-timer counterfactual.

    :return: None.
    """
    plt.switch_backend('Agg')
    factory: VarFactory = VarFactory()
    block: Block = build_maxex2_template(factory, parameters=Maxex2Parameters(
        time1=2.0, time2=1.5, time3=1.0,
    )).block
    history: TimeDelayLogic = next(item for item in block.procedural_logic if isinstance(item, TimeDelayLogic))
    assert not history.continuous
    sustained: TimeDelayLogic = TimeDelayLogic(
        output_var_name=history.output_var_name, output_var_uid=history.output_var_uid,
        source_expr=history.source_expr, delay_expr=history.delay_expr, continuous=True,
        name='Counterfactual sustained timer',
    )
    problem: FunctionalRuntimeProblem = FunctionalRuntimeProblem(block, factory.add_var('time'))
    state: np.ndarray = np.zeros(len(problem.uid2idx_vars))
    params: np.ndarray = np.zeros(len(problem.uid2idx_event_params))
    for variable, value in block.event_dict.items():
        assert isinstance(value, Const) and value.value is not None
        params[problem.uid2idx_event_params[variable.uid]] = float(value.value)
    history.bind(problem, expression_mode=ProceduralExpressionMode.Interpreted)
    sustained.bind(problem, expression_mode=ProceduralExpressionMode.Interpreted)
    measurement: Var = next(variable for variable in block.in_vars if variable.name.startswith('ExcitationMeasurementPu_'))
    times: np.ndarray = np.arange(0, 81, dtype=float) * 0.1
    measurements: np.ndarray = np.where((times >= 1.0) & (times < 1.5), 1.5, 0.9)
    history_output: np.ndarray = np.zeros_like(times)
    sustained_output: np.ndarray = np.zeros_like(times)
    delay: np.ndarray = np.zeros_like(times)
    for index in range(times.size):
        state[problem.uid2idx_vars[measurement.uid]] = measurements[index]
        history.update(float(times[index]), state, params)
        history_output[index] = params[history.output_idx]
        delay[index] = history.timer_delay
        sustained.update(float(times[index]), state, params)
        sustained_output[index] = params[sustained.output_idx]
    assert np.max(history_output[times >= 1.5]) == 1.0
    assert np.max(sustained_output) == 0.0
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(time_s=times, measurement_pu=measurements, current_delay_s=delay,
                      built_history_contact=history_output, sustained_counterfactual=sustained_output)).to_csv(
        destination / 'interrupted_contact.csv', index=False,
    )
    figure, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
    axes[0].step(times, measurements, where='post')
    axes[0].set_ylabel('Measurement (pu)')
    axes[1].step(times, delay, where='post')
    axes[1].set_ylabel('Current delay (s)')
    axes[2].step(times, history_output, where='post', label='Built history contact')
    axes[2].step(times, sustained_output, where='post', linestyle='--', label='Sustained timer counterfactual')
    axes[2].set(xlabel='Time (s)', ylabel='Contact')
    axes[2].legend()
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'interrupted_contact.png', dpi=160)
    plt.close(figure)
    print('History contact high at:', times[history_output > 0.5])


if __name__ == '__main__':
    main()
else:
    pass
