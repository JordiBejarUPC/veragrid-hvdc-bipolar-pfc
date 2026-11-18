"""Compare complete imported load trajectories with effective native fault references."""
from enum import Enum
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from trunk.power_factory_validation.dgs_contract_variants.compare_elmlod import run


class NativeLoadCase(Enum):
    """Native operating contracts exercised by an identical terminal fault."""

    ConstantPower = 'constant_power'
    DelayedNonlinear = 'nonlinear_delay'
    Regulated = 'regulated'


@pytest.mark.parametrize('case', tuple(NativeLoadCase))
def test_native_load_fault_trajectory(case: NativeLoadCase) -> None:
    """Require finite completion and bounded physical channel errors.

    :param case: Independently exported native load contract.
    :return: None.
    """
    directory: Path = Path(__file__).resolve().parents[4] / 'trunk/power_factory_validation/native_contract_validation_20261113/elmlod_native'
    native: np.ndarray = np.genfromtxt(directory / ('load_' + case.value + '.csv'), delimiter=',', names=True)
    trace: dict[str, np.ndarray]
    evidence: dict[str, Any]
    # Production parsing, load flow, initialization, event execution and integration
    # are all repeated; the test does not simply trust archived pass flags.
    trace, evidence = run(directory / ('load_' + case.value + '.dgs'), .001)
    assert evidence['initialized'] and evidence['converged']
    assert trace['time_s'][-1] >= .4 - 1e-9
    assert np.ptp(native['voltage_pu']) > .1
    times: np.ndarray = trace['time_s']
    # Compare away from discontinuities, where the two solvers can retain
    # different pre-event/post-event samples at the same timestamp.
    selected: np.ndarray = (times > .003) & (np.abs(times - .1) > .005) & (np.abs(times - .2) > .005)
    channel: str
    tolerance: float
    for channel, tolerance in (('load_p_mw', .012), ('load_q_mvar', .008), ('voltage_pu', 1e-5)):
        reference: np.ndarray = np.interp(times[selected], native['time_s'], native[channel])
        assert np.isfinite(trace[channel]).all()
        assert np.max(np.abs(trace[channel][selected] - reference)) < tolerance
