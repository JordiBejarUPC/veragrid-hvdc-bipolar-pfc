# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

import VeraGridEngine.api as vg
from VeraGridEngine.Compilers.Gslv.activation import GSLV_AVAILABLE
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Simulations.EMT.emt_driver import EmtSimulationDriver
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver, PowerFlowOptions
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.small_signal_stability_emt_driver import (
    SmallSignalStabilityEmtDriver,
)
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.small_signal_stability_emt_options import (
    SmallSignalStabilityEmtOptions,
)
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.small_signal_stability_emt_results import (
    SmallSignalStabilityEmtResults,
)
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import SmallSignalStabilityRmsDriver
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions


DATA_DIR: Path = Path(__file__).resolve().parents[1] / "data" / "grids"


@pytest.mark.skipif(not GSLV_AVAILABLE, reason="GSLV is not available")
@pytest.mark.parametrize("case_name", ["kundur", "ieee14", "ieee39", "npcc140", "wecc179"])
def test_gslv_rms_trajectory_parity(case_name: str) -> None:
    """Verify GSLV RMS simulation matches VeraGrid trajectories on dynamics benchmark grids."""
    grid_path: Path = DATA_DIR / f"{case_name}.veragrid"
    assert grid_path.exists(), f"Missing benchmark grid: {grid_path}"

    grid = vg.open_file(str(grid_path))
    if len(grid.rms_events_groups) == 0:
        grid.rms_events_groups = [RmsEventsGroup(name="Default", active=True)]
    else:
        pass

    pf = PowerFlowDriver(grid, PowerFlowOptions())
    pf.run()
    assert pf.results.converged

    opts = RmsOptions(time_step=0.005, simulation_time=2.0)
    drv_vg = RmsSimulationDriver(grid, opts, pf.results, engine=vg.EngineType.VeraGrid)
    drv_vg.run()
    drv_gs = RmsSimulationDriver(grid, opts, pf.results, engine=vg.EngineType.GSLV)
    drv_gs.run()

    assert bool(np.all(drv_vg.results.converged))
    assert bool(np.all(drv_gs.results.converged))
    assert bool(np.all(drv_gs.results.well_initialized))
    assert isinstance(drv_gs.results.time_array, pd.DatetimeIndex)
    assert len(drv_gs.results.time_array) == len(drv_vg.results.time_array)

    common_uids = set(drv_vg.results.uid2idx.keys()) & set(drv_gs.results.uid2idx.keys())
    assert len(common_uids) > 0

    max_diff: float = 0.0
    for uid in common_uids:
        i_vg: int = drv_vg.results.uid2idx[uid]
        i_gs: int = drv_gs.results.uid2idx[uid]
        diff: float = float(np.max(np.abs(drv_vg.results.values[:, i_vg, 0] - drv_gs.results.values[:, i_gs, 0])))
        if diff > max_diff:
            max_diff = diff
        else:
            pass
    assert max_diff < 1e-9


@pytest.mark.skipif(not GSLV_AVAILABLE, reason="GSLV is not available")
@pytest.mark.parametrize("case_name", ["kundur", "ieee14", "ieee39", "npcc140", "wecc179"])
def test_gslv_small_signal_rms_parity(case_name: str) -> None:
    """Verify GSLV small-signal RMS eigenvalues match VeraGrid on dynamics benchmark grids."""
    grid_path: Path = DATA_DIR / f"{case_name}.veragrid"
    assert grid_path.exists(), f"Missing benchmark grid: {grid_path}"

    grid = vg.open_file(str(grid_path))
    if len(grid.rms_events_groups) == 0:
        grid.rms_events_groups = [RmsEventsGroup(name="Default", active=True)]
    else:
        pass

    pf = PowerFlowDriver(grid, PowerFlowOptions())
    pf.run()
    assert pf.results.converged

    rms_opts = RmsOptions(time_step=0.005, simulation_time=2.0)
    sss_opts = RmsSmallSignalStabilityOptions(ss_assessment_time=0.0)

    drv_vg = SmallSignalStabilityRmsDriver(
        grid, rms_options=rms_opts, sss_options=sss_opts, pf_results=pf.results, engine=vg.EngineType.VeraGrid
    )
    drv_vg.run()

    drv_gs = SmallSignalStabilityRmsDriver(
        grid, rms_options=rms_opts, sss_options=sss_opts, pf_results=pf.results, engine=vg.EngineType.GSLV
    )
    drv_gs.run()
    assert drv_gs.problem is None

    ev_vg: np.ndarray = np.sort_complex(drv_vg.results.eigenvalues)
    ev_gs: np.ndarray = np.sort_complex(drv_gs.results.eigenvalues)
    assert len(ev_gs) == len(ev_vg)
    assert drv_gs.results.state_matrix.shape == drv_vg.results.state_matrix.shape
    np.testing.assert_allclose(ev_gs, ev_vg, atol=1e-7, rtol=1e-7)


@pytest.mark.skipif(not GSLV_AVAILABLE, reason="GSLV is not available")
def test_gslv_emt_and_small_signal_emt_dispatch() -> None:
    """Verify GSLV EMT and SmallSignalStabilityEmt dispatch and results contracts."""
    grid = vg.MultiCircuit()
    b1 = vg.Bus("B1", Vnom=10.0, is_slack=True)
    b2 = vg.Bus("B2", Vnom=10.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_generator(b1, vg.Generator("G1", P=3.0))
    grid.add_line(vg.Line(bus_from=b1, bus_to=b2, r=0.01, x=0.05, r0=0.01, x0=0.05, r2=0.01, x2=0.05, rate=100.0))
    grid.add_load(b2, vg.Load("L1", P=3.0, Q=0.6))

    emt_opts = EmtOptions(time_step=0.0005, simulation_time=0.02)
    emt_drv = EmtSimulationDriver(grid, emt_opts, engine=vg.EngineType.GSLV)
    emt_drv.run()

    assert emt_drv.results is not None
    assert bool(np.all(emt_drv.results.converged))
    assert bool(np.all(emt_drv.results.well_initialized))
    assert isinstance(emt_drv.results.time_array, pd.DatetimeIndex)
    assert emt_drv.results.values.shape == (41, 6, 1)
    assert bool(np.all(np.isfinite(emt_drv.results.values)))

    sss_opts = SmallSignalStabilityEmtOptions()
    ss_drv = SmallSignalStabilityEmtDriver(grid, emt_opts, sss_opts, pf_results=None, engine=vg.EngineType.GSLV)
    ss_drv.run()
    assert ss_drv.problem is None
    assert isinstance(ss_drv.results, SmallSignalStabilityEmtResults)
