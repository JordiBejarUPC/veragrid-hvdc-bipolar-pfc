# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""An active bus left without connected power is handled alike by the scalar and full vectorized problems."""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pytest

from VeraGridEngine.api import power_flow
from VeraGridEngine.basic_structures import Logger, LogSeverity
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.Rms.problems.rms_problem_template import RmsProblemTemplate
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions, RmsProblemTypes
from VeraGridEngine.Simulations.Rms.rms_problem_factory import build_rms_problem
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import build_isolated_bus_voltage_boundaries, initialize_bus_rms
from tests.RMS.test_rms_terminal_power_assembly import build_supported_vectorized_ac_load_case

PROBLEM_TYPES: Tuple[RmsProblemTypes, ...] = (RmsProblemTypes.PowerBalance, RmsProblemTypes.PowerBalanceFullVectorized)


def _build(problem_type: RmsProblemTypes) -> Tuple[RmsProblemTemplate, Logger, Bus]:
    """Two-bus AC case plus one in-service bus with nothing connected, as a de-energized PF island.

    :param problem_type: RMS formulation selected through the factory.
    :return: The problem at t = 0, its logger and the isolated bus.
    """
    grid, _ = build_supported_vectorized_ac_load_case()
    isolated: Bus = grid.add_bus(Bus(name="isolated", Vnom=10.0))
    initialize_bus_rms(bus=isolated, vf=grid.var_factory)
    pf: PowerFlowResults = power_flow(grid, scn_idx=0)
    assert pf.converged
    logger: Logger = Logger()
    problem: RmsProblemTemplate = build_rms_problem(grid, RmsOptions(problem_type=problem_type), pf, logger=logger)
    problem.set_events_group(RmsEventsGroup())
    problem.reset_boundary_update_state(0.0)
    return problem, logger, isolated


def _isolated_bus_logs(logger: Logger) -> List[Tuple[str, LogSeverity]]:
    return [(entry.msg, entry.severity) for entry in logger.entries if entry.device == "isolated"]


def test_active_isolated_bus_is_square_and_matches_between_problems() -> None:
    residual_inf: Dict[RmsProblemTypes, float] = dict()
    sizes: Dict[RmsProblemTypes, Tuple[int, int]] = dict()
    fixed_voltage: Dict[RmsProblemTypes, Tuple[float, float]] = dict()
    for problem_type in PROBLEM_TYPES:
        problem, logger, isolated = _build(problem_type)
        x0: np.ndarray = problem.get_x0()
        residual: np.ndarray = np.asarray(problem.rhs_algebraic(x0, np.zeros(problem.get_diff_var_number())))
        n_states: int = problem.get_states_number()

        # Square: every algebraic variable, the isolated bus voltages included, has one residual.
        assert len(residual) == len(x0) - n_states
        assert _isolated_bus_logs(logger) == [("Isolated active bus", LogSeverity.Warning)]
        residual_inf[problem_type] = float(np.max(np.abs(residual)))
        sizes[problem_type] = (len(x0), n_states)
        index_by_uid: Dict[int, int] = dict((var.uid, k) for k, var in enumerate(problem.state_and_algebraic_vars))
        fixed_voltage[problem_type] = tuple(
            float(x0[index_by_uid[isolated.rms_model.E(reference).uid]])
            for reference in (VarPowerFlowReferenceType.Vm, VarPowerFlowReferenceType.Va))

    assert sizes[RmsProblemTypes.PowerBalance] == sizes[RmsProblemTypes.PowerBalanceFullVectorized]
    # Both seed the fixed voltage alike; a zero power-flow placeholder is not an operating point.
    assert fixed_voltage[RmsProblemTypes.PowerBalance] == fixed_voltage[RmsProblemTypes.PowerBalanceFullVectorized]
    assert fixed_voltage[RmsProblemTypes.PowerBalance][0] > 0.5
    for problem_type in PROBLEM_TYPES:
        assert residual_inf[problem_type] == pytest.approx(0.0, abs=1.0e-6)


def test_isolated_bus_without_voltage_variables_gets_no_boundary() -> None:
    """A bus whose RMS model has no voltage variables yet gets no boundary instead of an exception.

    Grids without dynamic models (lynn5node in the small-signal driver) reach the isolated-bus
    branch with an empty bus model; the problem then logs the invalid model as before.
    """
    bus: Bus = Bus(name="no voltage variables", Vnom=10.0)
    assert len(bus.rms_model.external_mapping) == 0
    assert build_isolated_bus_voltage_boundaries(bus, dict()) == list()
