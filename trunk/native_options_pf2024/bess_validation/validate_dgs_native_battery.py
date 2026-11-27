"""Retain native battery source data and its physical DC network equivalent."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from pathlib import Path

import pytest

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Branches.dc_line import DcLine

import VeraGridEngine.IO.dgs.devices as dgs_dev
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode


@pytest.mark.parametrize(('name', 'has_line', 'has_inductance'), (
    ('battery_ideal', False, False),
    ('battery_pure_inductance', True, True),
    ('battery_resistive', True, False),
    ('battery_rl', True, True),
))
def test_native_battery_impedance_variants_preserve_source_data(
        name: str, has_line: bool, has_inductance: bool) -> None:
    """Import actual native R/L selections and retain their electrical values.

    :param name: Native PowerFactory DGS case.
    :param has_line: Whether the source has a physical series element.
    :param has_inductance: Whether RMS needs a current state.
    :return: None.
    """
    directory: Path = Path(__file__).resolve().parents[3] / 'trunk/dynamics/dgs/native_elmbattery_pf2024_20261120'
    logger: Logger = Logger()
    source: DgsCircuit = DgsCircuit()
    source.parse_dgs(str(directory / (name + '.dgs')))
    battery: dgs_dev.ElmBattery = next(element for element in source.elmbatteries if element.loc_name == 'Battery')
    grid: MultiCircuit = dgs_to_circuit(
        str(directory / (name + '.dgs')),
        use_dynamic_information=True,
        dynamic_simulation_mode=DynamicSimulationMode.RMS,
        logger_=logger,
    )
    assert not logger.has_errors(), logger.to_df().to_string()
    boundary: Generator = next(device for device in grid.generators if device.idtag == battery.ID)
    assert boundary.active
    impedance: DcLine | None = next((device for device in grid.dc_lines
                                     if device.idtag == battery.ID + ':impedance'), None)
    assert (impedance is not None) is has_line
    if impedance is not None:
        assert impedance.R * boundary.bus.Vnom ** 2 / grid.Sbase == pytest.approx(battery.Ri)
        inductances: list[float] = list(
            float(expression.value)
            for block in impedance.rms_model.get_all_blocks()
            for variable, expression in block.event_dict.items()
            if variable.name == 'l_dc'
        )
        if has_inductance:
            assert inductances == pytest.approx((battery.Li * 1e-3 * grid.Sbase / boundary.bus.Vnom ** 2,))
        else:
            assert inductances == list()
    else:
        pass


@pytest.mark.parametrize('out_of_service', (False, True))
def test_native_battery_roundtrip_and_service_state(tmp_path: Path, out_of_service: bool) -> None:
    """Round-trip real source data and retain its switchable voltage/R/L circuit.

    :param tmp_path: Isolated DGS round-trip directory.
    :param out_of_service: Native battery service selector.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    source: DgsCircuit = DgsCircuit()
    source.parse_dgs(str(root / 'trunk/power_factory_validation/bess_vsc_support_20261113/native_complete/bess_coupled_complete.dgs'))
    battery: dgs_dev.ElmBattery = next(element for element in source.elmbatteries if element.loc_name == 'Battery')
    battery.outserv = int(out_of_service)
    path: Path = tmp_path / 'battery.dgs'
    source.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    repeated: dgs_dev.ElmBattery = next(element for element in restored.elmbatteries if element.ID == battery.ID)
    assert (repeated.Unom, repeated.uset, repeated.Ri, repeated.Li) == (battery.Unom, battery.uset, battery.Ri, battery.Li)
    grid: MultiCircuit = dgs_to_circuit(str(path), use_dynamic_information=True,
        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=Logger())
    boundary: Generator = next(device for device in grid.generators if device.idtag == battery.ID)
    impedance: DcLine = next(device for device in grid.dc_lines if device.idtag == battery.ID + ':impedance')
    assert boundary.active is not out_of_service
    assert impedance.active is not out_of_service
    assert boundary.bus.is_dc and impedance.bus_to.is_dc
    assert boundary.bus is impedance.bus_from
    assert impedance.R * boundary.bus.Vnom ** 2 / grid.Sbase == pytest.approx(battery.Ri)
    # The inductance parameter uses seconds on the system DC impedance base,
    # not mH or a second copy of the battery's series resistance.
    inductances: list[float] = list(float(expression.value) for block in impedance.rms_model.get_all_blocks()
        for variable, expression in block.event_dict.items() if variable.name == 'l_dc')
    assert inductances == pytest.approx((battery.Li * 1e-3 * grid.Sbase / boundary.bus.Vnom ** 2,))
