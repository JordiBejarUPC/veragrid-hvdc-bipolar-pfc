"""Exercise the shared PSS/E multi-terminal DC records."""

from pathlib import Path
import pytest
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.multi_terminal_dc_to_veragrid import map_multi_terminal_networks
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.raw_parser_writer import parse_multi_terminal_dc_group, read_raw, write_raw
from VeraGridEngine.IO.raw.rawx_parser_writer import parse_rawx, write_rawx
from VeraGridEngine.IO.raw.versioned.base.multi_terminal_dc import RawMultiTerminalDC


def test_group_rejects_incomplete_records() -> None:
    """A truncated converter must not leave a partial network behind.

    :return: None.
    """
    circuit: PsseCircuit = PsseCircuit()
    logger: Logger = Logger()
    parse_multi_terminal_dc_group([["dc", 1, 0, 0, 1, 100, 1.0], [100]], circuit, logger)
    assert logger.error_count() == 1
    assert len(circuit.multi_terminal_dc_networks) == 0


def test_raw_writer_preserves_file_on_incomplete_group(tmp_path: Path) -> None:
    """Reject a count mismatch before opening an existing RAW file.

    :param tmp_path: Temporary directory.
    :return: None.
    """
    circuit: PsseCircuit = PsseCircuit()
    network: RawMultiTerminalDC = RawMultiTerminalDC()
    network.NAME = "dc"
    network.NCONV = 1
    circuit.multi_terminal_dc_networks.append(network)
    target: Path = tmp_path / "network.raw"
    target.write_text("original", encoding="utf-8")
    logger: Logger = write_raw(str(target), circuit, version=35)
    assert logger.error_count() > 0
    assert target.read_text(encoding="utf-8") == "original"


def test_psse_sample_roundtrip_and_conversion(tmp_path: Path) -> None:
    """Round-trip the supplied PSS/E network through RAW and RAWX.

    :param tmp_path: Temporary directory.
    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE/sample.raw"
    if not source.is_file():
        pytest.skip("PSS/E reference example is not available")
    else:
        circuit: PsseCircuit = read_raw(source, logger=Logger())
    assert (len(circuit.multi_terminal_dc_networks), len(circuit.multi_terminal_dc_converters),
            len(circuit.multi_terminal_dc_buses), len(circuit.multi_terminal_dc_links)) == (1, 4, 5, 4)
    circuit.multi_terminal_dc_converters[0].CNVCOD = 0
    raw_path: Path = tmp_path / "network.raw"
    rawx_path: Path = tmp_path / "network.rawx"
    assert write_raw(str(raw_path), circuit, version=35).error_count() == 0
    assert write_rawx(str(rawx_path), circuit, logger=Logger()).error_count() == 0
    for restored in (read_raw(raw_path, logger=Logger()), parse_rawx(str(rawx_path), logger=Logger())):
        assert (len(restored.multi_terminal_dc_networks), len(restored.multi_terminal_dc_converters),
                len(restored.multi_terminal_dc_buses), len(restored.multi_terminal_dc_links)) == (1, 4, 5, 4)
        assert restored.multi_terminal_dc_converters[0].CNVCOD == 0
        grid: MultiCircuit = MultiCircuit(Sbase=restored.SBASE)
        buses: dict[str, Bus] = {str(bus.I): Bus(name=bus.NAME, Vnom=bus.BASKV) for bus in restored.buses}
        map_multi_terminal_networks(restored, grid, buses, dict(), Logger())
        assert len(grid.vsc_devices) == 4
        assert all(converter.active for converter in grid.vsc_devices)
