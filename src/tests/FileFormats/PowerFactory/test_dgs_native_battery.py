"""Retain native battery source data and its physical DC network equivalent."""
from pathlib import Path

import pytest

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Branches.dc_line import DcLine
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import ElmBattery
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode


@pytest.mark.parametrize('out_of_service', (False, True))
def test_native_battery_roundtrip_and_service_state(tmp_path: Path, out_of_service: bool) -> None:
    """Round-trip real source data and retain its switchable voltage/R/L circuit.

    :param tmp_path: Isolated DGS round-trip directory.
    :param out_of_service: Native battery service selector.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[4]
    source: DgsCircuit = DgsCircuit()
    source.parse_dgs(str(root / 'trunk/power_factory_validation/bess_vsc_support_20261113/native_complete/bess_coupled_complete.dgs'))
    battery: ElmBattery = next(element for element in source.elmbatteries if element.loc_name == 'Battery')
    battery.outserv = int(out_of_service)
    path: Path = tmp_path / 'battery.dgs'
    source.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    repeated: ElmBattery = next(element for element in restored.elmbatteries if element.ID == battery.ID)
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
