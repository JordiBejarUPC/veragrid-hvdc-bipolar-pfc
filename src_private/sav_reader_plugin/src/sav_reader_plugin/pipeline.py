"""Unified SAV + DYR import pipeline for the SAV Reader plugin."""

from pathlib import Path
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseImportReport
from VeraGridEngine.IO.raw.versioned.base.dyr import RawDyr
from sav_reader_plugin.dyr_models.dyr_parser import read_dyr_plugin
from sav_reader_plugin.dyr_models.dyr_to_veragrid import apply_plugin_dyr
from sav_reader_plugin.extract_sav import sav_to_raw_circuit
from sav_reader_plugin.sav_mapping import SavCircuit, sav_to_veragrid


def sav_and_dyr_to_veragrid(
        sav_path: Path,
        dyr_path: Path | None = None,
        logger: Logger | None = None,
        dyr_version: int = 35,
) -> tuple[SavCircuit, MultiCircuit]:
    """Read a PSS/E SAV file and optional DYR file into a VeraGrid MultiCircuit.

    :param sav_path: Path to the binary ``.sav`` file.
    :param dyr_path: Optional path to the ``.dyr`` dynamic data file.
    :param logger: Optional diagnostic logger.
    :param dyr_version: PSS/E major version for DYR parsing (33-36).
    :return: Tuple of ``(SavCircuit, MultiCircuit)``.
    """
    active_logger: Logger = logger if logger is not None else Logger()
    circuit: SavCircuit = sav_to_raw_circuit(sav_path, active_logger)
    grid: MultiCircuit = sav_to_veragrid(circuit, active_logger)
    if dyr_path is not None:
        dyr_doc: RawDyr = read_dyr_plugin(dyr_path, version=dyr_version)
        active_logger += dyr_doc.logger
        report: PsseImportReport = apply_plugin_dyr(circuit, grid, [dyr_doc], active_logger)
        circuit.conversion_report = report
    else:
        pass
    return circuit, grid
