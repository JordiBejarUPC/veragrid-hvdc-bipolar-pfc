# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import the DFIG RMS v5, apply the audited model adjustments and initialize it
with the engine's pseudo-transient method.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``.

The model adjustments are exactly those of ``run_dfig_rms.prepare_model``:

1. The 34 algebraic signals (47 ``init_eqs`` entries) listed as ``| algebraica |``
   in ``DFIG_RMS_v5_initialization_audit.md`` take the right-hand side of their
   equation.
2. The 16 LPF states start at their input, and the 8 ``dpos``/``qpos`` outputs
   are seeded with that input.
3. States with a constant ``inc()`` keep their value.

The RMS problem is then built with ``RmsInitializationMethod.PseudoTransient``:
model-wise pseudo-transient continuation followed by the global consistent
Newton check. Only the initialization is tried; nothing is simulated.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms import prepare_model


def get_bus_voltage(problem: RmsProblemDae, grid: MultiCircuit, x: np.ndarray, bus_name: str) -> Tuple[float, float]:
    """
    Return the RMS voltage magnitude and angle of one bus.

    :param problem: Initialized RMS problem.
    :param grid: Circuit that owns the bus.
    :param x: State and algebraic vector.
    :param bus_name: Bus name.
    :return: Magnitude and angle, NaN when the bus has no solver variables.
    """
    magnitude: float = float("nan")
    angle: float = float("nan")
    for bus in grid.buses:
        if bus.name == bus_name:
            for block in bus.rms_model.get_all_blocks():
                variable: Var
                for variable in block.algebraic_vars:
                    index: int | None = problem.uid2idx_vars.get(variable.uid, None)
                    if index is not None and variable.name == "Vm":
                        magnitude = float(x[index])
                    elif index is not None and variable.name == "Va":
                        angle = float(x[index])
                    else:
                        pass
        else:
            pass
    return magnitude, angle


def get_named_values(problem: RmsProblemDae, x: np.ndarray, names: Tuple[str, ...]) -> Dict[str, List[float]]:
    """
    Return the values of every algebraic variable whose name is in ``names``.

    :param problem: Initialized RMS problem.
    :param x: State and algebraic vector.
    :param names: Variable names to report.
    :return: Values per name, in solver order.
    """
    values: Dict[str, List[float]] = dict()
    variable: Var
    for variable in problem._algebraic_vars:
        index: int | None = problem.uid2idx_vars.get(variable.uid, None)
        if variable.name in names and index is not None:
            entries: List[float] | None = values.get(variable.name, None)
            if entries is None:
                values[variable.name] = list((float(x[index]),))
            else:
                entries.append(float(x[index]))
        else:
            pass
    return values


def get_largest_state_rates(problem: RmsProblemDae, x: np.ndarray, count: int) -> List[Dict[str, float | str]]:
    """
    Return the states with the largest steady-state rate.

    :param problem: Initialized RMS problem.
    :param x: State and algebraic vector.
    :param count: Number of states to return.
    :return: Name, value and rate of each state.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    rates: np.ndarray = problem.rhs_state(x, dx)
    order: np.ndarray = np.argsort(np.abs(rates))[::-1][:count]
    largest: List[Dict[str, float | str]] = list()
    row: int
    for row in order:
        variable: Var = problem._state_vars[row]
        largest.append(dict(name=variable.name, value=float(x[problem.uid2idx_vars[variable.uid]]),
                            rate=float(rates[row])))
    return largest


def main(output_directory: Path | None = None) -> None:
    """
    Import the DFIG, adjust its model and try the pseudo-transient initialization.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None. The initialization report is printed and saved as ``initialization.json``.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    output: Path = (Path(__file__).resolve().parent / "DFIG_RMS_v5_pseudo_transient"
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)
    reference: Path = repository / "trunk/dynamics/DFIG_RMS_v5_powerfactory_reference"

    # Import with the current parser, exactly as run_dfig_rms.py.
    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(reference / "DFIG_RMS_v5_Export_complete.dgs"),
                                        use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)

    # Steps 1-3: audited algebraic inits, LPF seeds; constant inc() states untouched.
    prepare_model(grid, repository / "trunk/dynamics/DFIG_RMS_v5_initialization_audit.md", output)

    # The power flow supplies the network point and the device references.
    pf: gce.PowerFlowResults = gce.power_flow(grid)
    bus2: int = next(index for index, bus in enumerate(grid.buses) if bus.name == "BUS2")
    print(f"POWER FLOW converged={bool(pf.converged)}, BUS2={pf.voltage[bus2]}", flush=True)
    assert pf.converged and abs(abs(pf.voltage[bus2]) - 1.0) < 1e-6

    # The problem constructor runs the initialization: model-wise pseudo-transient
    # continuation, then the global consistent Newton over the assembled network.
    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=1e-6,
                                     use_block_string_cache=False,
                                     initialization_method=RmsInitializationMethod.PseudoTransient,
                                     verbose=1)
    problem: RmsProblemDae | None = None
    error_message: str = ""
    try:
        problem = RmsProblemDae(grid, options, pf, logger=logger)
    except RuntimeError as error:
        # A failed initialization stops construction; report it instead of the point.
        error_message = str(error)

    report: Dict[str, object] = dict(initialization_method=str(RmsInitializationMethod.PseudoTransient))
    if problem is None:
        report["initialized"] = False
        report["error"] = error_message
        print(f"PSEUDO-TRANSIENT FAILED: {error_message}", flush=True)
    else:
        problem.set_events_group(RmsEventsGroup(name="DFIG without events"))
        x0: np.ndarray = problem.get_x0()
        dx0: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
        algebraic_residual: float = float(np.max(np.abs(problem.rhs_algebraic(x0, dx0))))
        stator: Tuple[float, float] = get_bus_voltage(problem, grid, x0, "DFIG_Stator__Bus")
        gsc: Tuple[float, float] = get_bus_voltage(problem, grid, x0, "DFIG_GSC_Bus")
        report["initialized"] = True
        report["algebraic_residual"] = algebraic_residual
        report["max_state_rate"] = float(np.max(np.abs(problem.rhs_state(x0, dx0))))
        report["stator_bus"] = dict(Vm=stator[0], Va=stator[1])
        report["gsc_bus"] = dict(Vm=gsc[0], Va=gsc[1])
        report["shared_signals"] = get_named_values(problem, x0, ("Es_dg0", "Es_qg0", "sinwt", "coswt"))
        report["powers"] = get_named_values(problem, x0, ("Pr0", "Pl0"))
        report["largest_state_rates"] = get_largest_state_rates(problem, x0, count=10)
        print(f"PSEUDO-TRANSIENT initialized: |g|={algebraic_residual:.3e}, "
              f"max |dx/dt|={report['max_state_rate']:.3e}", flush=True)

    (output / "initialization.json").write_text(json.dumps(report, indent=2))
    logger.to_csv(output / "diagnostics.csv")
    print(f"RESULT {json.dumps(report)}", flush=True)


if __name__ == "__main__":
    main()
