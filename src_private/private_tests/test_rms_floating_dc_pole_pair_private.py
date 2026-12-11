# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Check that an unearthed bipolar DC link imported from PowerFactory gives a well-posed RMS problem."""

from pathlib import Path
from typing import Dict

import numpy as np
import scipy.sparse as sp

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_open import FileOpen, FileOpenOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.problems.rms_problem_template import evaluate_balance_at
from VeraGridEngine.Utils.Symbolic.symbolic import Expr
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode, FileType

T4_DGS: Path = (Path(__file__).resolve().parents[2] / "trunk" / "dynamics"
                / "T4_RMS_CSC_Simple_powerfactory_reference" / "T4_RMS_CSC_Simple_mdlWIP_complete.dgs")


def open_t4_grid() -> MultiCircuit:
    """Import the T4 PowerFactory export with its dynamic models and an empty event group.

    :return: The grid, ready for a power flow and an RMS simulation.
    """
    options: FileOpenOptions = FileOpenOptions(
        file_type=FileType.DGS,
        dgs_use_dynamic_information=True,
        dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
    )
    grid: MultiCircuit = FileOpen(file_name=str(T4_DGS), options=options).open()
    grid.add_rms_events_group(RmsEventsGroup(name="no events"))
    return grid


def test_unearthed_bipolar_dc_link_has_no_free_pole_voltage() -> None:
    """
    The T4 converter grid has a DC link whose equipment is all connected pole to pole.

    PowerFactory takes the converter as the reference of each pole. Without an equivalent reference the RMS
    algebraic Jacobian is singular, because nothing sets the average of the two pole voltages. The problem must
    detect the pair, keep the poles where the power flow placed them, and be solvable.
    """
    # Import the PowerFactory export with its dynamic models, as a user opening the file for RMS would.
    grid: MultiCircuit = open_t4_grid()
    events: RmsEventsGroup = grid.rms_events_groups[0]
    power_flow: PowerFlowResults = gce.power_flow(grid)
    assert power_flow.converged

    # The blocked chopper branch is de-energised in the snapshot; leave it out so only the pole pair is tested.
    rms_options: gce.RmsOptions = gce.RmsOptions(exclude_ac_deenergised_buses=True, use_block_string_cache=False)
    problem: RmsProblemDae = RmsProblemDae(grid, rms_options, power_flow, logger=Logger())
    problem.set_events_group(events)

    # The negative pole is the one whose balance is replaced, and it refers to the positive pole.
    pairs: Dict[Bus, Bus] = problem.get_floating_dc_pole_pairs()
    assert [(negative.name, positive.name) for negative, positive in pairs.items()] == [("DC-", "DC+")]

    # With the reference in place every algebraic unknown is determined at the starting point.
    x0: np.ndarray = problem.get_x0().copy()
    dx0: np.ndarray = np.zeros(problem.get_diff_var_number())
    problem.reset_boundary_update_state(0.0)
    problem.update_variable_params(t=0.0, x_snapshot=x0, scheduled_t=0.0)
    problem.update_with_current_parameters(0.0, x0)
    jacobian: np.ndarray = sp.csc_matrix(problem.get_j22(x0, dx0, 1.0)).toarray()
    singular_values: np.ndarray = np.linalg.svd(jacobian, compute_uv=False)
    assert singular_values[-1] > 1.0e-12 * singular_values[0]

    # The poles stay symmetric around zero, as PowerFactory and the power flow report them.
    variable_index: Dict[int, int] = problem.uid2idx_vars
    pole_voltage: Dict[str, float] = dict()
    for bus in grid.buses:
        if bus.name in ("DC+", "DC-"):
            pole_voltage[bus.name] = float(x0[variable_index[bus.rms_model.E(gce.VarPowerFlowReferenceType.Vdc).uid]])
        else:
            pass
    assert abs(pole_voltage["DC+"] + pole_voltage["DC-"]) < 1.0e-9
    assert pole_voltage["DC+"] > 0.5

    # The negative pole's power balance is no longer solved: the symmetry row took its place on the claim that the
    # pair's two balances repeat each other. At the power-flow operating point it must therefore still hold.
    replaced: Dict[Bus, Expr] = problem.get_replaced_pole_balances()
    assert [bus.name for bus in replaced] == ["DC-"]
    values_by_uid: Dict[int, float] = dict()
    uid: int
    position: int
    for uid, position in variable_index.items():
        values_by_uid[uid] = float(x0[position])
    for bus in replaced:
        assert abs(evaluate_balance_at(replaced[bus], values_by_uid)) < 1.0e-6
