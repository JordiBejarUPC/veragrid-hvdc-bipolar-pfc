"""End-to-end tests for unified SAV + DYR import and RMS simulation in the plugin."""

from pathlib import Path
import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Templates.Rms.buses.shunt_template import get_shunt_template
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_load_rms_template
from VeraGridEngine.Templates.Rms.transformers.transformer_rms_template import get_transformer2w_rms
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import RmsInitializationMethod, RmsProblemTypes
from sav_reader_plugin.pipeline import sav_and_dyr_to_veragrid


@pytest.mark.parametrize(
    "version,sav_rel,dyr_rel",
    (
        (33, "PSSE33/EXAMPLE/savnw.sav", "PSSE33/EXAMPLE/savnw.dyr"),
        (35, "PSSE35/35.5/EXAMPLE/savnw.sav", "PSSE35/35.5/EXAMPLE/savnw.dyr"),
    ),
)
def test_savnw_sav_and_dyr_simulate_rms(version: int, sav_rel: str, dyr_rel: str) -> None:
    """Import savnw.sav + savnw.dyr, solve power flow, and run an RMS simulation.

    :param version: PSS/E major version.
    :param sav_rel: Relative path to the SAV file under CompatPSSe.
    :param dyr_rel: Relative path to the DYR file under CompatPSSe.
    :return: None.
    """
    base: Path = Path.home() / "Descargas/CompatPSSe"
    sav_path: Path = base / sav_rel
    dyr_path: Path = base / dyr_rel
    if not sav_path.is_file() or not dyr_path.is_file():
        pytest.skip("Reference SAV/DYR example not available")
    else:
        pass
    logger: Logger = Logger()
    circuit, grid = sav_and_dyr_to_veragrid(sav_path, dyr_path, logger=logger, dyr_version=version)
    assert logger.error_count() == 0, str(logger)
    assert len(grid.buses) == 23
    assert len(grid.generators) == 6
    assert all(not gen.rms_model.empty() for gen in grid.generators)
    assert circuit.conversion_report is not None
    pf_res = gce.power_flow(grid, gce.PowerFlowOptions(), scn_idx=0)
    assert pf_res.converged
    for bus in grid.buses:
        if bus.rms_model.empty():
            initialize_bus_rms(bus, vf=grid.var_factory)
        else:
            pass
    for line in grid.lines:
        if line.rms_model.empty():
            set_rms_model(line, get_line_rms_template(grid.var_factory).block, grid.var_factory)
        else:
            pass
    for tx in grid.transformers2w:
        if tx.rms_model.empty():
            set_rms_model(tx, get_transformer2w_rms(grid.var_factory).block, grid.var_factory)
        else:
            pass
    for load in grid.loads:
        if load.rms_model.empty():
            set_rms_model(load, get_load_rms_template(grid.var_factory).block, grid.var_factory)
        else:
            pass
    for shunt in grid.shunts:
        if shunt.rms_model.empty():
            shunt.rms_template = get_shunt_template(grid.var_factory, phasor=False)
        else:
            pass
    group: gce.RmsEventsGroup = gce.RmsEventsGroup(name="steady state")
    grid.add_rms_events_group(group)
    driver: RmsSimulationDriver = RmsSimulationDriver(
        grid,
        gce.RmsOptions(
            time_step=0.005,
            simulation_time=0.05,
            initialization_method=RmsInitializationMethod.Explicit,
            problem_type=RmsProblemTypes.PowerBalanceVectorized,
            verbose=0,
        ),
        pf_results=pf_res,
    )
    driver.run()
    assert driver.logger.error_count() == 0, str(driver.logger)
    assert driver.results.well_initialized[0] and driver.results.converged[0]


def test_sample_sav_populates_sequence_and_devices() -> None:
    """Verify sample.sav decodes devices and applies sequence impedances.

    :return: None.
    """
    sav_path: Path = Path.home() / "Descargas/CompatPSSe/PSSE35/35.5/EXAMPLE/sample.sav"
    if not sav_path.is_file():
        pytest.skip("Reference sample.sav not available")
    else:
        pass
    logger: Logger = Logger()
    circuit, grid = sav_and_dyr_to_veragrid(sav_path, None, logger=logger)
    assert len(grid.buses) == 57
    assert len(grid.lines) > 0
    assert any(line.B0 != 0.0 for line in grid.lines)
    assert any(gen.X1 != 0.0 for gen in grid.generators)
    assert len(circuit.facts) == 2
    assert len(circuit.two_terminal_dc_lines) == 2
    assert len(circuit.vsc_dc_lines) == 2
    assert len(circuit.multi_terminal_dc_networks) == 1
