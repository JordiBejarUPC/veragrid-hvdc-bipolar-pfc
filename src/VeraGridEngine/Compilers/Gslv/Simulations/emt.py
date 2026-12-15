# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import math
from pathlib import Path
import tempfile
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from VeraGridEngine.Compilers.Gslv.activation import pg
from VeraGridEngine.Compilers.Gslv.conversion import to_gslv
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.emt_results import EmtResults
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_results_3ph import PowerFlowResults3Ph
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.basic_structures import Logger, StrVec
from VeraGridEngine.enumerations import DynamicIntegrationMethod


def get_gslv_emt_options(options: EmtOptions) -> "pg.EmtOptions":
    """
    Translate VeraGrid EmtOptions into pygslv EmtOptions.

    :param options: VeraGrid EMT simulation options.
    :return: Equivalent pygslv EmtOptions instance.
    """
    pg_opts = pg.EmtOptions()
    pg_opts.step = float(options.time_step)
    pg_opts.end_time = float(options.simulation_time)
    pg_opts.tolerance = float(options.tolerance)
    pg_opts.max_iterations = int(options.init_newton_max_iter)
    if options.integration_method == DynamicIntegrationMethod.DaeTrapezoidal:
        pg_opts.integration_method = pg.EmtIntegrationMethod.Trapezoidal
    else:
        pg_opts.integration_method = pg.EmtIntegrationMethod.BackwardEuler
    cache_dir: Path = Path(tempfile.gettempdir()) / "veragrid_gslv_emt_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    pg_opts.cache_path = str(cache_dir / "emt_cache.sqlite")
    return pg_opts


def prepare_gslv_emt_problem(
        circuit: MultiCircuit,
        pf_results_3ph: PowerFlowResults3Ph | None = None,
        pf_results: PowerFlowResults | None = None,
        t_idx: int | None = None,
        scn_idx: int = 0,
        logger: Logger | None = None,
) -> Tuple["pg.MultiCircuit", "pg.DaeBlock", Dict[int, float]]:
    """
    Convert a VeraGrid MultiCircuit and assemble + seed the pygslv EMT DAE.

    :param circuit: Source VeraGrid MultiCircuit.
    :param pf_results_3ph: Optional 3-phase power-flow results (unused when GSLV solves 3-phase PF).
    :param pf_results: Optional single-phase power-flow results.
    :param t_idx: Time step index or ``None`` for snapshot.
    :param scn_idx: Scenario index.
    :param logger: Optional diagnostic logger.
    :return: Tuple ``(gslv_grid, emt_system, bindings)``.
    """
    _ = (pf_results_3ph, pf_results, t_idx, scn_idx, logger)
    pg_logger = pg.Logger()
    gslv_grid, _ = to_gslv(
        circuit=circuit,
        use_time_series=False,
        scn_idx=scn_idx,
        add_three_phase_data=True,
    )
    nc = pg.compile(gslv_grid, pg_logger)
    pg_pf = pg.multi_island_pf_nc_3ph(nc)
    system = pg.assemble_emt_circuit(gslv_grid, pg_logger)
    omega: float = 2.0 * math.pi * float(circuit.fBase)
    seeded = pg.seed_emt_devices(gslv_grid, pg_pf, omega, 0.0)
    bindings = pg.initialize_emt_steady_state(system, seeded)
    return gslv_grid, system, bindings


def gslv_emt(
        circuit: MultiCircuit,
        options: EmtOptions,
        pf_results_3ph: PowerFlowResults3Ph | None = None,
        pf_results: PowerFlowResults | None = None,
        t_idx: int | None = None,
        scn_idx: int = 0,
        logger: Logger | None = None,
) -> EmtResults:
    """
    Execute EMT time-domain simulation via pygslv and route results into VeraGrid EmtResults.

    :param circuit: VeraGrid MultiCircuit.
    :param options: EMT simulation options.
    :param pf_results_3ph: Optional 3-phase power-flow results.
    :param pf_results: Optional single-phase power-flow results.
    :param t_idx: Time step index or ``None`` for snapshot.
    :param scn_idx: Scenario index.
    :param logger: Optional diagnostic logger.
    :return: Populated VeraGrid EmtResults instance.
    """
    _, system, bindings = prepare_gslv_emt_problem(
        circuit=circuit,
        pf_results_3ph=pf_results_3ph,
        pf_results=pf_results,
        t_idx=t_idx,
        scn_idx=scn_idx,
        logger=logger,
    )
    pg_opts = get_gslv_emt_options(options)

    events_groups = circuit.emt_events_groups
    if events_groups is None or len(events_groups) == 0:
        events_groups = [EmtEventsGroup(name="default", active=True)]
    else:
        pass

    group_names: StrVec = np.array([g.name for g in events_groups], dtype=str)
    group_idtags: StrVec = np.array([str(g.idtag) for g in events_groups], dtype=str)
    has_event_group_results: np.ndarray = np.array([bool(g.active) for g in events_groups], dtype=bool)

    first_res = pg.run_emt(system, bindings, pg_opts, list())
    if not first_res.converged and logger is not None:
        logger.add_error("GSLV EMT failed", first_res.error)
    else:
        pass

    time_array_sec = np.asarray(first_res.time, dtype=float)
    time_array = pd.DatetimeIndex(pd.to_datetime(time_array_sec * 1e9))

    variables: List[Var] = list()
    uid2idx_vars: Dict[int, int] = dict()
    vars_glob_name2uid: Dict[str, int] = dict()
    for col_idx, pg_uid in enumerate(first_res.variable_uids):
        vg_var = Var(f"emt_var_{col_idx}")
        variables.append(vg_var)
        uid2idx_vars[vg_var.uid] = col_idx
        vars_glob_name2uid[f"emt_var_{int(pg_uid)}_{col_idx}"] = vg_var.uid

    results = EmtResults(
        time_array=time_array,
        emt_events_group_names=group_names,
        emt_events_group_idtags=group_idtags,
        variables=variables,
        diff_variables=list(),
        uid2idx_vars=uid2idx_vars,
        uid2idx_diff=dict(),
        vars_glob_name2uid=vars_glob_name2uid,
        devices_vars_info=dict(),
        initial_parameter_value_maps=[dict() for _ in range(len(events_groups))],
        parameter_value_maps=[dict() for _ in range(len(events_groups))],
        has_event_group_results=has_event_group_results,
    )

    if len(time_array) > 0 and len(variables) > 0:
        results.values[:, :, 0] = np.asarray(first_res.values, dtype=float)
    else:
        pass
    results.well_initialized[0] = bool(first_res.converged)
    results.converged[0] = bool(first_res.converged)

    for g_idx in range(1, len(events_groups)):
        g_res = pg.run_emt(system, bindings, pg_opts, list())
        if g_res.converged and results.values.shape[0] == g_res.values.shape[0]:
            results.values[:, :, g_idx] = np.asarray(g_res.values, dtype=float)
        else:
            pass
        results.well_initialized[g_idx] = bool(g_res.converged)
        results.converged[g_idx] = bool(g_res.converged)
        if not g_res.converged and logger is not None:
            logger.add_error("GSLV EMT event group failed", g_res.error)
        else:
            pass

    return results
